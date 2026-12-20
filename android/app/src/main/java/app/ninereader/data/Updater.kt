package app.ninereader.data

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import app.ninereader.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.Request
import java.io.File

/**
 * Mise à jour de l'app depuis le serveur NineReader (version « sideload » uniquement).
 * La version Play Store est mise à jour par le Store : ce code y est inactif.
 */
object Updater {
    suspend fun check(base: String): AppVersion? = runCatching {
        Http.api(base).latestApp().takeIf { BuildConfig.SELF_UPDATE && it.versionCode > BuildConfig.VERSION_CODE }
    }.getOrNull()

    suspend fun downloadAndInstall(context: Context, base: String, onProgress: (Float) -> Unit) = withContext(Dispatchers.IO) {
        val dir = File(context.cacheDir, "updates").apply { mkdirs() }
        val apk = File(dir, "ninereader.apk")
        Http.downloads.newCall(Request.Builder().url("${base.trimEnd('/')}/api/v1/app/apk").build()).execute().use { r ->
            if (!r.isSuccessful) throw IllegalStateException("HTTP ${r.code}")
            val total = r.body.contentLength()
            apk.outputStream().use { out ->
                val input = r.body.byteStream(); val buf = ByteArray(128 * 1024); var n: Int; var fait = 0L
                while (input.read(buf).also { n = it } >= 0) { out.write(buf, 0, n); fait += n; if (total > 0) onProgress(fait.toFloat() / total) }
            }
        }
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", apk)
        withContext(Dispatchers.Main) {
            context.startActivity(Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            })
        }
    }
}
