package app.ninereader.sync

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.ServiceInfo
import androidx.core.app.NotificationCompat
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.WorkerParameters
import app.ninereader.NineApp
import app.ninereader.R
import app.ninereader.data.DlState
import app.ninereader.data.DownloadEntity
import app.ninereader.data.Http
import app.ninereader.data.bearer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.Request
import java.io.File
import java.io.FileOutputStream
import java.util.zip.ZipFile

/** Synchronisation périodique (bibliothèque, progression) puis application des règles de stockage. */
class SyncWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result {
        val lib = NineApp.graph.library
        lib.sync()
        runCatching { lib.applyRules() }
        return Result.success()
    }
}

private const val CANAL = "downloads"
private const val NOTIF = 9

/**
 * Télécharge les albums en file d'attente, un par un, avec reprise (Range) après coupure.
 * Chaque fichier est vérifié (taille + archive lisible) avant d'être marqué comme disponible.
 */
class DownloadWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    private val lib = NineApp.graph.library

    override suspend fun getForegroundInfo(): ForegroundInfo = info(applicationContext.getString(R.string.notif_download_preparing), 0, 0)

    private fun info(texte: String, fait: Long, total: Long): ForegroundInfo {
        val nm = applicationContext.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CANAL, applicationContext.getString(R.string.notif_channel_downloads), NotificationManager.IMPORTANCE_LOW))
        val n = NotificationCompat.Builder(applicationContext, CANAL)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(applicationContext.getString(R.string.notif_download_title))
            .setContentText(texte)
            .setOngoing(true)
            .setSilent(true)
            .setProgress(if (total > 0) 1000 else 0, if (total > 0) (fait * 1000 / total).toInt() else 0, total <= 0)
            .build()
        return ForegroundInfo(NOTIF, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
    }

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val conn = lib.settings.connectionNow() ?: return@withContext Result.failure()
        runCatching { setForeground(getForegroundInfo()) }
        var echec = false
        while (true) {
            val d = lib.dao.pendingDownloads().firstOrNull() ?: break
            if (isStopped) break
            val ok = telecharger(d, conn.url, conn.token)
            if (!ok) echec = true
            if (!ok && isStopped) break
        }
        runCatching { lib.applyRules() }
        if (echec && runAttemptCount < 5) Result.retry() else Result.success()
    }

    private suspend fun telecharger(d: DownloadEntity, base: String, token: String): Boolean {
        val livre = lib.dao.book(d.uuid) ?: run { lib.dao.deleteDownload(d.uuid); return true }
        val part = File(lib.booksDir, "${d.uuid}.part")
        val dest = lib.bookFile(d.uuid)
        var deja = if (part.exists()) part.length() else 0L
        val total = livre.size
        lib.dao.updateDownload(d.uuid, DlState.RUNNING, deja, total)
        return try {
            val req = Request.Builder().url("${base.trimEnd('/')}/api/v1/books/${d.uuid}/file")
                .header("Authorization", bearer(token))
                .apply { if (deja > 0) header("Range", "bytes=$deja-") }
                .build()
            Http.downloads.newCall(req).execute().use { rep ->
                if (rep.code == 416) { deja = 0; part.delete(); throw IllegalStateException("reprise impossible") }
                if (!rep.isSuccessful) throw IllegalStateException("HTTP ${rep.code}")
                val reprise = rep.code == 206
                if (!reprise) { deja = 0 }
                FileOutputStream(part, reprise).use { out ->
                    val buf = ByteArray(256 * 1024)
                    val input = rep.body.byteStream()
                    var dernier = 0L
                    while (true) {
                        if (isStopped) throw InterruptedException("arrêté")
                        val n = input.read(buf)
                        if (n < 0) break
                        out.write(buf, 0, n)
                        deja += n
                        val t = System.currentTimeMillis()
                        if (t - dernier > 500) {
                            dernier = t
                            lib.dao.updateDownload(d.uuid, DlState.RUNNING, deja, total)
                            runCatching { setForeground(info(livre.seriesName + " — " + livre.displayName, deja, total)) }
                        }
                    }
                }
            }
            // vérification : taille attendue + archive lisible
            if (total > 0 && part.length() != total) throw IllegalStateException("taille incorrecte (${part.length()} / $total)")
            ZipFile(part).use { z -> if (z.size() == 0) throw IllegalStateException("archive vide") }
            dest.delete()
            if (!part.renameTo(dest)) throw IllegalStateException("impossible de finaliser le fichier")
            lib.dao.upsertDownload(d.copy(state = DlState.DONE, bytes = total, total = total, doneAt = System.currentTimeMillis(), error = null))
            true
        } catch (e: Exception) {
            if (e.message?.startsWith("taille") == true || e is java.util.zip.ZipException) part.delete()
            val etat = if (isStopped) DlState.QUEUED else DlState.FAILED
            lib.dao.updateDownload(d.uuid, etat, part.length(), total, e.message)
            false
        }
    }
}
