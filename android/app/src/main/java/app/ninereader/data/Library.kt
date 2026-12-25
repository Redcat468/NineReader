package app.ninereader.data

import android.content.Context
import android.os.StatFs
import android.util.Log
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import app.ninereader.sync.DownloadWorker
import app.ninereader.sync.SyncWorker
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import okhttp3.Request
import java.io.File
import java.util.concurrent.TimeUnit

private const val TAG = "NineLibrary"

enum class ServerState { UNKNOWN, ONLINE, OFFLINE, UNAUTHORIZED }

/**
 * Point central des données : synchronisation avec le serveur, progression, téléchargements,
 * couvertures hors ligne et règles de stockage. Tout est utilisable sans réseau.
 */
class Library(private val context: Context, val db: NineDb, val settings: Settings) {
    val dao = db.dao()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val syncMutex = Mutex()

    val booksDir = File(context.filesDir, "books").apply { mkdirs() }
    val coversDir = File(context.filesDir, "covers").apply { mkdirs() }

    private val _server = MutableStateFlow(ServerState.UNKNOWN)
    val server: StateFlow<ServerState> = _server
    private val _syncing = MutableStateFlow(false)
    val syncing: StateFlow<Boolean> = _syncing

    init {
        // réseau : bandeau hors ligne immédiat, et synchro (progression comprise) dès le retour du Wi-Fi
        val cm = context.getSystemService(android.net.ConnectivityManager::class.java)
        cm.registerDefaultNetworkCallback(object : android.net.ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: android.net.Network) { scope.launch { kotlinx.coroutines.delay(1500); sync() } }
            override fun onLost(network: android.net.Network) { _server.value = ServerState.OFFLINE }
        })
    }

    fun bookFile(uuid: String) = File(booksDir, "$uuid.cbz")
    fun coverFile(uuid: String, rev: Int) = File(coversDir, "${uuid}_$rev.webp")

    /** Modèle pour Coil : la couverture locale si elle existe, sinon le serveur. */
    fun coverModel(uuid: String, rev: Int, base: String?): Any? {
        val f = coverFile(uuid, rev)
        return if (f.exists()) f else base?.let { "${it.trimEnd('/')}/api/v1/covers/$uuid?rev=$rev" }
    }

    // ================================================================= synchronisation
    suspend fun sync(full: Boolean = false): Result<Unit> = syncMutex.withLock {
        val conn = settings.connectionNow() ?: return Result.failure(IllegalStateException("non connecté"))
        _syncing.value = true
        try {
            val api = Http.api(conn.url)
            val auth = bearer(conn.token)
            pushProgress(api, auth)
            pushStops(api, auth)
            var since = if (full) 0L else settings.rev()
            var r = api.sync(auth, since)
            if (r.rev < since) { since = 0; r = api.sync(auth, 0) }   // base serveur reconstruite
            val series = r.series.map { SeriesEntity(it.uuid, it.name, it.summary, it.rev) }
            val books = r.books.map { it.toEntity() }
            val deletedBooks = r.deleted.filter { it.kind != "series" }.map { it.uuid }
            val deletedSeries = r.deleted.filter { it.kind == "series" }.map { it.uuid }
            // fichier modifié sur le serveur (amélioration, métadonnées réécrites…) : on retélécharge
            val perimes = r.books.mapNotNull { b ->
                val d = dao.download(b.uuid)
                val f = bookFile(b.uuid)
                d?.takeIf { it.state == DlState.DONE && f.exists() && b.size > 0 && f.length() != b.size }
            }
            if (since == 0L) {
                // synchro complète : tout ce que le serveur n'a pas renvoyé n'existe plus
                val presents = books.map { it.uuid }.toSet()
                val locaux = dao.coverRevs().map { it.uuid }
                dao.applySync(series, books, locaux.filterNot { it in presents } + deletedBooks, deletedSeries)
            } else {
                dao.applySync(series, books, deletedBooks, deletedSeries)
            }
            (deletedBooks + if (since == 0L) emptyList() else emptyList()).forEach { removeLocalFiles(it) }
            cleanupOrphanFiles()
            if (perimes.isNotEmpty()) {
                // l'ancienne version reste lisible jusqu'à ce que la nouvelle la remplace
                perimes.forEach { d ->
                    File(booksDir, "${d.uuid}.part").delete()
                    dao.upsertDownload(d.copy(state = DlState.QUEUED, bytes = 0, total = 0, error = null, queuedAt = System.currentTimeMillis()))
                }
                startDownloads()
            }
            for (p in r.progress) mergeServerProgress(p)
            for (sr in r.series) sr.stopped?.let { mergeServerStop(sr.uuid, it) }
            settings.setRev(r.rev)
            _server.value = ServerState.ONLINE
            scope.launch { fetchCovers(conn) }
            Result.success(Unit)
        } catch (e: retrofit2.HttpException) {
            _server.value = if (e.code() == 401) ServerState.UNAUTHORIZED else ServerState.OFFLINE
            // session expirée ou appareil révoqué : retour au choix du profil (la progression locale est gardée)
            if (e.code() == 401) settings.clearSession()
            Result.failure(e)
        } catch (e: Exception) {
            Log.w(TAG, "synchro impossible : ${e.message}")
            _server.value = ServerState.OFFLINE
            Result.failure(e)
        } finally {
            _syncing.value = false
        }
    }

    private fun SyncBook.toEntity() = BookEntity(
        uuid, series_uuid, kind, number, number_end, title?.takeIf { it.isNotBlank() }, label, year, publisher, writer, penciller, colorist,
        genre, summary, web, lang, manga == 1, pages, size, added, color, cover_rev, rev, filename,
    )

    private suspend fun pushProgress(api: NineApi, auth: String) {
        val sales = dao.dirtyProgress()
        if (sales.isEmpty()) return
        val res = api.progress(auth, sales.map { ProgressPush(it.uuid, it.page, it.finished, it.updated) })
        sales.forEach { dao.markClean(it.uuid, it.updated) }
        res.progress.forEach { mergeServerProgress(it) }
    }

    private suspend fun pushStops(api: NineApi, auth: String) {
        for (st in dao.dirtyStops()) {
            val res = api.stopReading(auth, st.seriesUuid, StopPush(st.at))
            dao.markStopClean(st.seriesUuid, st.at)
            res.stopped?.let { mergeServerStop(st.seriesUuid, it) }
        }
    }

    private suspend fun mergeServerStop(seriesUuid: String, at: Double) {
        val local = dao.stop(seriesUuid)
        if (local == null || at > local.at) dao.upsertStop(SeriesStopEntity(seriesUuid, at, false))
    }

    /** « Arrêter de lire » : retire la série de « Reprendre la lecture » (la progression est gardée).
     *  Appliqué tout de suite sur la tablette, envoyé au serveur dès qu'il est joignable. */
    suspend fun stopReading(seriesUuid: String) {
        dao.upsertStop(SeriesStopEntity(seriesUuid, System.currentTimeMillis() / 1000.0, true))
        val conn = settings.connectionNow() ?: return
        runCatching { pushStops(Http.api(conn.url), bearer(conn.token)) }
            .onFailure { _server.value = ServerState.OFFLINE }
    }

    private suspend fun mergeServerProgress(p: SyncProgress) {
        val local = dao.progress(p.uuid)
        if (local == null || p.updated > local.updated) {
            dao.upsertProgress(ProgressEntity(p.uuid, p.page, p.pages ?: local?.pages ?: 0, p.finished, p.updated, false))
        }
    }

    private suspend fun fetchCovers(conn: Connection) = withContext(Dispatchers.IO) {
        val limite = Semaphore(4)
        val manquantes = dao.coverRevs().filterNot { coverFile(it.uuid, it.coverRev).exists() }
        manquantes.map { c ->
            async {
                limite.withPermit {
                    runCatching {
                        val req = Request.Builder().url("${conn.url.trimEnd('/')}/api/v1/covers/${c.uuid}")
                            .header("Authorization", bearer(conn.token)).build()
                        Http.client.newCall(req).execute().use { rep ->
                            if (rep.isSuccessful) {
                                val tmp = File(coversDir, "${c.uuid}.tmp")
                                rep.body.byteStream().use { input -> tmp.outputStream().use { input.copyTo(it) } }
                                coversDir.listFiles { f -> f.name.startsWith(c.uuid + "_") }?.forEach { it.delete() }
                                tmp.renameTo(coverFile(c.uuid, c.coverRev))
                            }
                        }
                    }
                }
            }
        }.awaitAll()
    }

    private fun removeLocalFiles(uuid: String) {
        bookFile(uuid).delete()
        File(booksDir, "$uuid.part").delete()
        coversDir.listFiles { f -> f.name.startsWith(uuid + "_") }?.forEach { it.delete() }
        scope.launch { dao.deleteDownload(uuid) }
    }

    /** Fichiers locaux qui ne correspondent plus à aucun album (supprimé sur le serveur). */
    private suspend fun cleanupOrphanFiles() {
        val connus = dao.coverRevs().map { it.uuid }.toSet()
        booksDir.listFiles()?.forEach { f ->
            val u = f.name.substringBefore('.')
            if (u !in connus) { f.delete(); dao.deleteDownload(u) }
        }
        dao.allDownloads().filter { it.uuid !in connus }.forEach { dao.deleteDownload(it.uuid) }
    }

    fun syncSoon() = scope.launch { sync() }

    // ================================================================= progression
    suspend fun saveProgress(uuid: String, page: Int, pages: Int, finished: Boolean = page >= pages - 1) {
        dao.upsertProgress(ProgressEntity(uuid, page, pages, finished, System.currentTimeMillis() / 1000.0, true))
    }

    suspend fun resetProgress(uuid: String, pages: Int) = saveProgress(uuid, 0, pages, false)

    fun pushProgressSoon() = scope.launch {
        val conn = settings.connectionNow() ?: return@launch
        runCatching { pushProgress(Http.api(conn.url), bearer(conn.token)) }
            .onFailure { _server.value = ServerState.OFFLINE }
    }

    // ================================================================= téléchargements
    suspend fun enqueue(uuids: List<String>, auto: Boolean = false) {
        for (u in uuids) {
            val d = dao.download(u)
            if (d?.state == DlState.DONE && bookFile(u).exists()) continue
            dao.upsertDownload(DownloadEntity(u, DlState.QUEUED, d?.bytes ?: 0, d?.total ?: 0, d?.pinned ?: false, auto && d == null))
        }
        startDownloads()
    }

    suspend fun startDownloads() {
        val rules = settings.rules.first()
        val req = OneTimeWorkRequestBuilder<DownloadWorker>()
            .setConstraints(Constraints.Builder()
                .setRequiredNetworkType(if (rules.wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED).build())
            .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork("downloads", ExistingWorkPolicy.KEEP, req)
    }

    suspend fun cancelDownload(uuid: String) {
        dao.deleteDownload(uuid)
        File(booksDir, "$uuid.part").delete()
        bookFile(uuid).delete()
    }

    suspend fun deleteLocal(uuids: List<String>) = uuids.forEach { cancelDownload(it) }

    suspend fun setPinned(uuid: String, pinned: Boolean) = dao.setPinned(uuid, pinned)

    data class StorageStats(val usedBytes: Long, val freeBytes: Long, val totalBytes: Long, val books: Int)

    fun storageStats(): StorageStats {
        val used = booksDir.listFiles()?.sumOf { it.length() } ?: 0L
        val st = StatFs(context.filesDir.path)
        return StorageStats(used, st.availableBytes, st.totalBytes, booksDir.listFiles { f -> f.name.endsWith(".cbz") }?.size ?: 0)
    }

    /**
     * Règles automatiques : suppression après lecture, plafond de stockage, tomes d'avance.
     * Les albums épinglés ne sont jamais supprimés automatiquement.
     */
    suspend fun applyRules() {
        val r = settings.rules.first()
        val rows = dao.downloadsNow()
        val now = System.currentTimeMillis() / 1000.0
        // 1. suppression après lecture
        if (r.deleteAfterReadDays > 0) {
            rows.filter { it.downloaded && it.pinned != true && it.isRead &&
                    (now - (it.progressUpdated ?: now)) > r.deleteAfterReadDays * 86400 }
                .forEach { cancelDownload(it.uuid) }
        }
        // 2. tomes d'avance dans les séries en cours
        if (r.autoDownloadNext && r.keepAhead > 0) {
            val enCours = dao.continueFlow().first()
            for (b in enCours.distinctBy { it.seriesUuid }) {
                val serie = dao.booksOfSeriesNow(b.seriesUuid).sortedWith(compareBy({ it.sortKey.first }, { it.sortKey.second }, { it.sortKey.third }))
                val i = serie.indexOfFirst { it.uuid == b.uuid }
                val suivants = serie.drop(i + 1).filter { !it.isRead }.take(r.keepAhead)
                val aTelecharger = (listOf(b) + suivants).filter { it.dlState == null }.map { it.uuid }
                if (aTelecharger.isNotEmpty()) enqueue(aTelecharger, auto = true)
            }
        }
        // 3. plafond de stockage : on libère d'abord les lus, puis les plus anciens (jamais les épinglés)
        if (r.maxStorageGb > 0) {
            val max = r.maxStorageGb * 1_000_000_000L
            var used = storageStats().usedBytes
            if (used > max) {
                val candidats = dao.downloadsNow().filter { it.downloaded && it.pinned != true }
                    .sortedWith(compareBy({ !it.isRead }, { it.progressUpdated ?: 0.0 }, { it.doneAt ?: 0L }))
                for (c in candidats) {
                    if (used <= max) break
                    used -= bookFile(c.uuid).length()
                    cancelDownload(c.uuid)
                }
            }
        }
    }

    // ================================================================= tâches de fond
    fun schedulePeriodicSync() {
        val req = PeriodicWorkRequestBuilder<SyncWorker>(15, TimeUnit.MINUTES)
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork("sync", ExistingPeriodicWorkPolicy.KEEP, req)
    }

    /**
     * Connexion d'un profil (PIN vérifié par le serveur). Si ce n'est pas le profil précédent de la tablette,
     * la progression locale de l'autre profil est effacée avant la synchro complète.
     */
    suspend fun signIn(pairing: Pairing, profile: UserProfile, pin: String) {
        val r = Http.api(pairing.url).login(bearer(pairing.deviceToken), LoginRequest(profile.id, pin))
        // Profil différent du précédent : on efface la progression locale de l'autre profil.
        // Premier login après la mise à jour (aucun profil précédent) : on la garde, elle part sur ce profil.
        val precedent = settings.lastUser()
        if (precedent != null && precedent != r.user.id.toLong()) {
            dao.clearProgress()
            dao.clearStops()
        }
        settings.saveSession(r.session, r.user)
        schedulePeriodicSync()
        sync(full = true)
    }

    /** Changer de profil : envoie d'abord ce qui n'est pas synchronisé, puis ferme la session. */
    suspend fun signOutProfile() {
        val conn = settings.connectionNow()
        if (conn != null) runCatching {
            val api = Http.api(conn.url)
            pushProgress(api, bearer(conn.token))
            pushStops(api, bearer(conn.token))
            api.logout(bearer(conn.token))
        }
        settings.clearSession()
    }

    suspend fun disconnect() {
        settings.forget()
        WorkManager.getInstance(context).cancelAllWork()
        _server.value = ServerState.UNKNOWN
    }
}
