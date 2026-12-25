package app.ninereader.data

import kotlinx.serialization.Serializable

// --------------------------------------------------------------------- API (serveur NineReader)
@Serializable
data class ServerInfo(val name: String, val app: String = "", val version: String = "", val api: Int = 1)

@Serializable
data class PairRequest(val code: String, val device: String)

@Serializable
data class PairResponse(val token: String, val name: String)

@Serializable
data class UserProfile(val id: Int, val name: String, val color: String = "#e8b04b", val role: String = "reader")

@Serializable
data class LoginRequest(val user: Int, val pin: String)

@Serializable
data class LoginResponse(val session: String, val user: UserProfile)

/** Corps d'erreur du serveur (PIN faux : essais restants ; profil bloqué : secondes d'attente). */
@Serializable
data class ApiError(val error: String = "", val remaining: Int? = null, val retry: Int? = null, val detail: String? = null)

@Serializable
data class SyncSeries(val uuid: String, val name: String, val summary: String? = null, val stopped: Double? = null, val rev: Long = 0)

@Serializable
data class SyncBook(
    val uuid: String,
    val series_uuid: String,
    val kind: String = "tome",
    val number: Double? = null,
    val number_end: Double? = null,
    val title: String? = null,
    val label: String = "",
    val year: Int? = null,
    val publisher: String? = null,
    val writer: String? = null,
    val penciller: String? = null,
    val colorist: String? = null,
    val genre: String? = null,
    val summary: String? = null,
    val web: String? = null,
    val lang: String? = null,
    val manga: Int = 0,
    val pages: Int = 0,
    val size: Long = 0,
    val added: Double = 0.0,
    val color: String? = null,
    val cover_rev: Int = 0,
    val rev: Long = 0,
    val filename: String = "",
)

@Serializable
data class SyncDeleted(val uuid: String, val kind: String? = null)

@Serializable
data class SyncProgress(
    val uuid: String,
    val page: Int,
    val pages: Int? = null,
    val finished: Boolean = false,
    val updated: Double,
)

@Serializable
data class SyncResponse(
    val rev: Long,
    val since: Long = 0,
    val series: List<SyncSeries> = emptyList(),
    val books: List<SyncBook> = emptyList(),
    val deleted: List<SyncDeleted> = emptyList(),
    val progress: List<SyncProgress> = emptyList(),
)

@Serializable
data class ProgressPush(val uuid: String, val page: Int, val finished: Boolean, val updated: Double)

@Serializable
data class StopPush(val at: Double)

@Serializable
data class StopResponse(val stopped: Double? = null, val rev: Long = 0)

@Serializable
data class ProgressResponse(val progress: List<SyncProgress> = emptyList(), val rev: Long = 0)

@Serializable
data class AppVersion(val versionCode: Int = 0, val versionName: String = "", val notes: String = "")

// --------------------------------------------------------------------- lecteur
@Serializable
enum class ReadingMode { PAGED_LTR, PAGED_RTL, VERTICAL, WEBTOON }

@Serializable
enum class FitMode { SCREEN, WIDTH, HEIGHT }

@Serializable
enum class TapLayout { SIDES, EDGES, L_SHAPE, OFF }

@Serializable
enum class PageBackground { BLACK, GRAY, WHITE, AUTO }

/** Réglages du lecteur : globaux, surchargeables par série. */
@Serializable
data class ReaderSettings(
    val mode: ReadingMode = ReadingMode.PAGED_LTR,
    val fit: FitMode = FitMode.SCREEN,
    val cropBorders: Boolean = true,
    val spreadsInLandscape: Boolean = true,
    val spreadOffset: Boolean = false,
    val splitSpreadsInPortrait: Boolean = false,
    val tapLayout: TapLayout = TapLayout.SIDES,
    val invertTaps: Boolean = false,
    val volumeKeys: Boolean = true,
    val pageAnimation: Boolean = true,
    val background: PageBackground = PageBackground.BLACK,
    val keepScreenOn: Boolean = true,
    val fullscreen: Boolean = true,
    val showPageNumber: Boolean = true,
    val brightness: Float = -1f,      // -1 = luminosité système
    val warmth: Float = 0f,           // filtre chaud 0..1
    val grayscale: Boolean = false,
    val verticalGap: Int = 8,         // dp entre les pages en défilement vertical
    val doubleTapZoom: Float = 2.5f,
    val lockOrientation: Int = 0,     // 0 auto, 1 portrait, 2 paysage
)

/** Règles de gestion du stockage local. */
@Serializable
data class StorageRules(
    val wifiOnly: Boolean = true,
    val deleteAfterReadDays: Int = 0,   // 0 = jamais
    val keepAhead: Int = 2,             // tomes suivants téléchargés automatiquement dans une série en cours
    val autoDownloadNext: Boolean = true,
    val maxStorageGb: Int = 0,          // 0 = illimité
)
