package app.ninereader.data

import android.content.Context
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.Transaction
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "series")
data class SeriesEntity(
    @PrimaryKey val uuid: String,
    val name: String,
    val summary: String?,
    val rev: Long,
)

@Entity(tableName = "books", indices = [Index("seriesUuid")])
data class BookEntity(
    @PrimaryKey val uuid: String,
    val seriesUuid: String,
    val kind: String,
    val number: Double?,
    val numberEnd: Double?,
    val title: String?,
    val label: String,
    val year: Int?,
    val publisher: String?,
    val writer: String?,
    val penciller: String?,
    val colorist: String?,
    val genre: String?,
    val summary: String?,
    val web: String?,
    val lang: String?,
    val manga: Boolean,
    val pages: Int,
    val size: Long,
    val added: Double,
    val color: String?,
    val coverRev: Int,
    val rev: Long,
    val filename: String,
)

@Entity(tableName = "progress")
data class ProgressEntity(
    @PrimaryKey val uuid: String,
    val page: Int,
    val pages: Int,
    val finished: Boolean,
    val updated: Double,      // secondes epoch, horodatage de la lecture
    val dirty: Boolean,       // à envoyer au serveur
)

enum class DlState { QUEUED, RUNNING, DONE, FAILED, PAUSED }

@Entity(tableName = "downloads")
data class DownloadEntity(
    @PrimaryKey val uuid: String,
    val state: DlState,
    val bytes: Long = 0,
    val total: Long = 0,
    val pinned: Boolean = false,       // jamais supprimé automatiquement
    val auto: Boolean = false,         // téléchargé par une règle (pas à la main)
    val queuedAt: Long = System.currentTimeMillis(),
    val doneAt: Long = 0,
    val error: String? = null,
)

/** « Arrêter de lire » : la série sort de « Reprendre la lecture » tant qu'aucune lecture n'est plus récente que [at]. */
@Entity(tableName = "series_stop")
data class SeriesStopEntity(
    @PrimaryKey val seriesUuid: String,
    val at: Double,           // secondes epoch
    val dirty: Boolean,       // à envoyer au serveur (arrêt décidé hors ligne)
)

@Entity(tableName = "series_prefs")
data class SeriesPrefsEntity(@PrimaryKey val seriesUuid: String, val readerJson: String)

/** Vue « album + série + progression + téléchargement » pour l'interface. */
data class BookRow(
    val uuid: String,
    val seriesUuid: String,
    val seriesName: String,
    val kind: String,
    val number: Double?,
    val numberEnd: Double?,
    val title: String?,
    val label: String,
    val year: Int?,
    val writer: String?,
    val penciller: String?,
    val colorist: String?,
    val publisher: String?,
    val genre: String?,
    val summary: String?,
    val lang: String?,
    val manga: Boolean,
    val pages: Int,
    val size: Long,
    val added: Double,
    val color: String?,
    val coverRev: Int,
    val filename: String,
    val page: Int?,
    val finished: Boolean?,
    val progressUpdated: Double?,
    val dlState: DlState?,
    val dlBytes: Long?,
    val dlTotal: Long?,
    val pinned: Boolean?,
    val doneAt: Long?,
) {
    /** Titre propre (null si vide ou identique au nom de la série). */
    val cleanTitle get() = title?.takeIf { it.isNotBlank() && it != seriesName }
    val isRead get() = finished == true || (page != null && pages > 0 && page >= pages - 1)
    val progressFraction get() = if (page == null || pages == 0) 0f else ((page + 1f) / pages).coerceIn(0f, 1f)
    val downloaded get() = dlState == DlState.DONE
    val displayName get() = if (kind == "oneshot") (title?.takeIf { it.isNotBlank() } ?: seriesName) else label.ifBlank { title ?: filename }
    val sortKey get() = Triple(KIND_ORDER[kind] ?: 9, number ?: 1e9, filename.lowercase())
}

val KIND_ORDER = mapOf("integrale" to 0, "tome" to 1, "oneshot" to 2, "hs" to 3)

data class SeriesRow(
    val uuid: String,
    val name: String,
    val summary: String?,
    val count: Int,
    val coverUuid: String,
    val coverRev: Int,
    val color: String?,
    val yearMin: Int?,
    val yearMax: Int?,
    val added: Double,
    val readCount: Int,
    val downloadedCount: Int,
    val downloadedBytes: Long,
    val genres: String?,
)

private const val BOOK_ROW = """
    SELECT b.uuid, b.seriesUuid, s.name AS seriesName, b.kind, b.number, b.numberEnd, b.title, b.label, b.year,
           b.writer, b.penciller, b.colorist, b.publisher, b.genre, b.summary, b.lang, b.manga, b.pages, b.size,
           b.added, b.color, b.coverRev, b.filename,
           p.page AS page, p.finished AS finished, p.updated AS progressUpdated,
           d.state AS dlState, d.bytes AS dlBytes, d.total AS dlTotal, d.pinned AS pinned, d.doneAt AS doneAt
    FROM books b JOIN series s ON s.uuid = b.seriesUuid
    LEFT JOIN progress p ON p.uuid = b.uuid
    LEFT JOIN downloads d ON d.uuid = b.uuid
"""

@Dao
interface LibraryDao {
    // ---- séries
    @Query("""
        SELECT s.uuid, s.name, s.summary, COUNT(b.uuid) AS count,
               COALESCE((SELECT b2.uuid FROM books b2 WHERE b2.seriesUuid = s.uuid
                         ORDER BY CASE WHEN b2.kind = 'tome' AND b2.number = 1 THEN 0 ELSE 1 END,
                                  CASE b2.kind WHEN 'integrale' THEN 0 WHEN 'tome' THEN 1 ELSE 2 END, b2.number LIMIT 1), '') AS coverUuid,
               COALESCE((SELECT b2.coverRev FROM books b2 WHERE b2.seriesUuid = s.uuid
                         ORDER BY CASE WHEN b2.kind = 'tome' AND b2.number = 1 THEN 0 ELSE 1 END,
                                  CASE b2.kind WHEN 'integrale' THEN 0 WHEN 'tome' THEN 1 ELSE 2 END, b2.number LIMIT 1), 0) AS coverRev,
               (SELECT b2.color FROM books b2 WHERE b2.seriesUuid = s.uuid
                         ORDER BY CASE WHEN b2.kind = 'tome' AND b2.number = 1 THEN 0 ELSE 1 END,
                                  CASE b2.kind WHEN 'integrale' THEN 0 WHEN 'tome' THEN 1 ELSE 2 END, b2.number LIMIT 1) AS color,
               MIN(b.year) AS yearMin, MAX(b.year) AS yearMax, MAX(b.added) AS added,
               SUM(CASE WHEN p.finished = 1 OR (p.page IS NOT NULL AND p.page >= b.pages - 1) THEN 1 ELSE 0 END) AS readCount,
               SUM(CASE WHEN d.state = 'DONE' THEN 1 ELSE 0 END) AS downloadedCount,
               SUM(CASE WHEN d.state = 'DONE' THEN b.size ELSE 0 END) AS downloadedBytes,
               GROUP_CONCAT(b.genre, ',') AS genres
        FROM series s JOIN books b ON b.seriesUuid = s.uuid
        LEFT JOIN progress p ON p.uuid = b.uuid
        LEFT JOIN downloads d ON d.uuid = b.uuid
        GROUP BY s.uuid
    """)
    fun seriesFlow(): Flow<List<SeriesRow>>

    @Query("SELECT * FROM series WHERE uuid = :uuid")
    fun seriesEntity(uuid: String): Flow<SeriesEntity?>

    // ---- albums
    @Query("$BOOK_ROW WHERE b.seriesUuid = :seriesUuid")
    fun booksOfSeries(seriesUuid: String): Flow<List<BookRow>>

    @Query("$BOOK_ROW WHERE b.uuid = :uuid")
    fun bookFlow(uuid: String): Flow<BookRow?>

    @Query("$BOOK_ROW WHERE b.uuid = :uuid")
    suspend fun book(uuid: String): BookRow?

    @Query("$BOOK_ROW ORDER BY b.added DESC LIMIT :limit")
    fun recentFlow(limit: Int = 30): Flow<List<BookRow>>

    @Query("$BOOK_ROW LEFT JOIN series_stop st ON st.seriesUuid = b.seriesUuid WHERE p.page IS NOT NULL AND p.finished = 0 AND p.page < b.pages - 1 AND p.page > 0 AND (st.at IS NULL OR p.updated > st.at) ORDER BY p.updated DESC LIMIT 20")
    fun continueFlow(): Flow<List<BookRow>>

    @Query("$BOOK_ROW WHERE d.state IS NOT NULL ORDER BY s.name, b.number")
    fun downloadsFlow(): Flow<List<BookRow>>

    @Query("$BOOK_ROW WHERE d.state IS NOT NULL")
    suspend fun downloadsNow(): List<BookRow>

    @Query("$BOOK_ROW WHERE lower(b.title) LIKE :q OR lower(s.name) LIKE :q OR lower(b.writer) LIKE :q OR lower(b.penciller) LIKE :q LIMIT 40")
    fun searchFlow(q: String): Flow<List<BookRow>>

    @Query("$BOOK_ROW WHERE b.seriesUuid = :seriesUuid")
    suspend fun booksOfSeriesNow(seriesUuid: String): List<BookRow>

    @Query("SELECT uuid, coverRev FROM books")
    suspend fun coverRevs(): List<CoverRev>

    // ---- écriture synchro
    @Upsert suspend fun upsertSeries(s: List<SeriesEntity>)
    @Upsert suspend fun upsertBooks(b: List<BookEntity>)
    @Query("DELETE FROM books WHERE uuid IN (:uuids)") suspend fun deleteBooks(uuids: List<String>)
    @Query("DELETE FROM series WHERE uuid IN (:uuids)") suspend fun deleteSeries(uuids: List<String>)
    @Query("DELETE FROM series WHERE uuid NOT IN (SELECT DISTINCT seriesUuid FROM books)") suspend fun deleteEmptySeries()
    @Query("DELETE FROM books") suspend fun clearBooks()
    @Query("DELETE FROM series") suspend fun clearSeries()

    // ---- progression
    @Query("SELECT * FROM progress WHERE uuid = :uuid") suspend fun progress(uuid: String): ProgressEntity?
    @Upsert suspend fun upsertProgress(p: ProgressEntity)
    @Query("SELECT * FROM progress WHERE dirty = 1") suspend fun dirtyProgress(): List<ProgressEntity>
    @Query("DELETE FROM progress") suspend fun clearProgress()
    @Query("DELETE FROM series_stop") suspend fun clearStops()
    @Query("UPDATE progress SET dirty = 0 WHERE uuid = :uuid AND updated <= :updated") suspend fun markClean(uuid: String, updated: Double)

    // ---- téléchargements
    @Query("SELECT * FROM downloads WHERE uuid = :uuid") suspend fun download(uuid: String): DownloadEntity?
    @Query("SELECT * FROM downloads WHERE state IN ('QUEUED', 'RUNNING') ORDER BY queuedAt") suspend fun pendingDownloads(): List<DownloadEntity>
    @Query("SELECT * FROM downloads") suspend fun allDownloads(): List<DownloadEntity>
    @Upsert suspend fun upsertDownload(d: DownloadEntity)
    @Query("UPDATE downloads SET state = :state, bytes = :bytes, total = :total, error = :error WHERE uuid = :uuid")
    suspend fun updateDownload(uuid: String, state: DlState, bytes: Long, total: Long, error: String? = null)
    @Query("DELETE FROM downloads WHERE uuid = :uuid") suspend fun deleteDownload(uuid: String)
    @Query("UPDATE downloads SET pinned = :pinned WHERE uuid = :uuid") suspend fun setPinned(uuid: String, pinned: Boolean)

    // ---- préférences par série
    @Query("SELECT * FROM series_prefs WHERE seriesUuid = :uuid") suspend fun seriesPrefs(uuid: String): SeriesPrefsEntity?
    @Upsert suspend fun upsertStop(s: SeriesStopEntity)
    @Query("SELECT * FROM series_stop WHERE seriesUuid = :uuid") suspend fun stop(uuid: String): SeriesStopEntity?
    @Query("SELECT * FROM series_stop WHERE seriesUuid = :uuid") fun stopFlow(uuid: String): Flow<SeriesStopEntity?>
    @Query("SELECT * FROM series_stop WHERE dirty = 1") suspend fun dirtyStops(): List<SeriesStopEntity>
    @Query("UPDATE series_stop SET dirty = 0 WHERE seriesUuid = :uuid AND at = :at") suspend fun markStopClean(uuid: String, at: Double)

    @Upsert suspend fun upsertSeriesPrefs(p: SeriesPrefsEntity)
    @Query("DELETE FROM series_prefs WHERE seriesUuid = :uuid") suspend fun deleteSeriesPrefs(uuid: String)

    @Transaction
    suspend fun applySync(series: List<SeriesEntity>, books: List<BookEntity>, deletedBooks: List<String>, deletedSeries: List<String>) {
        if (series.isNotEmpty()) upsertSeries(series)
        if (books.isNotEmpty()) upsertBooks(books)
        if (deletedBooks.isNotEmpty()) deleteBooks(deletedBooks)
        if (deletedSeries.isNotEmpty()) deleteSeries(deletedSeries)
        deleteEmptySeries()
    }
}

data class CoverRev(val uuid: String, val coverRev: Int)

@Database(
    entities = [SeriesEntity::class, BookEntity::class, ProgressEntity::class, DownloadEntity::class, SeriesPrefsEntity::class, SeriesStopEntity::class],
    version = 2,
    exportSchema = true,
    autoMigrations = [androidx.room.AutoMigration(from = 1, to = 2)],   // 2 : table series_stop
)
abstract class NineDb : RoomDatabase() {
    abstract fun dao(): LibraryDao

    companion object {
        fun create(context: Context): NineDb =
            Room.databaseBuilder(context, NineDb::class.java, "ninereader.db").build()
    }
}
