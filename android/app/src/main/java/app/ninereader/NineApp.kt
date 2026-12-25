package app.ninereader

import android.app.Application
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.disk.DiskCache
import coil3.disk.directory
import coil3.memory.MemoryCache
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import coil3.request.crossfade
import app.ninereader.data.Http
import app.ninereader.data.Library
import app.ninereader.data.NineDb
import app.ninereader.data.Settings
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor

/** Dépendances de l'app (injection manuelle : simple et sans magie). */
class Graph(app: Application) {
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    val settings = Settings(app)
    val db = NineDb.create(app)
    val library = Library(app, db, settings)
    val connection: StateFlow<app.ninereader.data.Connection?> =
        settings.connection.stateIn(scope, SharingStarted.Eagerly, runBlocking { settings.connectionNow() })
    val pairing: StateFlow<app.ninereader.data.Pairing?> =
        settings.pairing.stateIn(scope, SharingStarted.Eagerly, runBlocking { settings.pairingNow() })
}

class NineApp : Application(), SingletonImageLoader.Factory {
    companion object {
        lateinit var graph: Graph
            private set
    }

    override fun onCreate() {
        super.onCreate()
        graph = Graph(this)
        if (graph.connection.value != null) graph.library.schedulePeriodicSync()
    }

    /** Coil : ajoute le jeton de session aux requêtes vers le serveur NineReader. */
    override fun newImageLoader(context: PlatformContext): ImageLoader {
        val auth = Interceptor { chain ->
            val c = graph.connection.value
            val req = chain.request()
            if (c != null && req.url.toString().startsWith(c.url.trimEnd('/')))
                chain.proceed(req.newBuilder().header("Authorization", "Bearer ${c.token}").build())
            else chain.proceed(req)
        }
        val client = Http.client.newBuilder().addInterceptor(auth).build()
        return ImageLoader.Builder(context)
            .components { add(OkHttpNetworkFetcherFactory(callFactory = { client })) }
            .memoryCache { MemoryCache.Builder().maxSizePercent(context, 0.20).build() }
            .diskCache { DiskCache.Builder().directory(cacheDir.resolve("images")).maxSizeBytes(256L * 1024 * 1024).build() }
            .crossfade(true)
            .build()
    }
}
