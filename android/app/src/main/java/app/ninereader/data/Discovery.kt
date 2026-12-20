package app.ninereader.data

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Build
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import java.util.concurrent.Executors

data class FoundServer(val name: String, val url: String)

/** Recherche des serveurs NineReader annoncés sur le réseau local (mDNS « _ninereader._tcp »). */
fun discoverServers(context: Context): Flow<List<FoundServer>> = callbackFlow {
    val nsd = context.getSystemService(NsdManager::class.java)
    val trouves = linkedMapOf<String, FoundServer>()
    val exec = Executors.newSingleThreadExecutor()

    fun ajouter(info: NsdServiceInfo) {
        val hote = if (Build.VERSION.SDK_INT >= 34) info.hostAddresses.firstOrNull { it is java.net.Inet4Address }?.hostAddress
        else @Suppress("DEPRECATION") info.host?.hostAddress
        if (hote != null) {
            val nom = info.attributes["name"]?.decodeToString() ?: info.serviceName
            trouves[info.serviceName] = FoundServer(nom, "http://$hote:${info.port}")
            trySend(trouves.values.toList())
        }
    }

    val ecouteur = object : NsdManager.DiscoveryListener {
        override fun onStartDiscoveryFailed(serviceType: String?, errorCode: Int) {}
        override fun onStopDiscoveryFailed(serviceType: String?, errorCode: Int) {}
        override fun onDiscoveryStarted(serviceType: String?) {}
        override fun onDiscoveryStopped(serviceType: String?) {}
        override fun onServiceLost(info: NsdServiceInfo) {
            trouves.remove(info.serviceName); trySend(trouves.values.toList())
        }
        override fun onServiceFound(info: NsdServiceInfo) {
            if (Build.VERSION.SDK_INT >= 34) {
                nsd.registerServiceInfoCallback(info, exec, object : NsdManager.ServiceInfoCallback {
                    override fun onServiceInfoCallbackRegistrationFailed(errorCode: Int) {}
                    override fun onServiceUpdated(si: NsdServiceInfo) = ajouter(si)
                    override fun onServiceLost() {}
                    override fun onServiceInfoCallbackUnregistered() {}
                })
            } else {
                @Suppress("DEPRECATION")
                nsd.resolveService(info, object : NsdManager.ResolveListener {
                    override fun onResolveFailed(si: NsdServiceInfo?, errorCode: Int) {}
                    override fun onServiceResolved(si: NsdServiceInfo) = ajouter(si)
                })
            }
        }
    }
    trySend(emptyList())
    nsd.discoverServices("_ninereader._tcp", NsdManager.PROTOCOL_DNS_SD, ecouteur)
    awaitClose {
        runCatching { nsd.stopServiceDiscovery(ecouteur) }
        exec.shutdown()
    }
}

/**
 * Recherche de secours quand le multicast ne passe pas (box qui ne relaie pas le mDNS entre Wi-Fi et Ethernet) :
 * interroge chaque adresse du sous-réseau local sur le port du serveur.
 */
suspend fun scanSubnet(context: Context, port: Int = 8420): List<FoundServer> = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
    val cm = context.getSystemService(android.net.ConnectivityManager::class.java)
    val lp = cm.getLinkProperties(cm.activeNetwork) ?: return@withContext emptyList()
    val la = lp.linkAddresses.firstOrNull { it.address is java.net.Inet4Address && it.prefixLength in 16..30 } ?: return@withContext emptyList()
    val moi = la.address.address
    val base = "${moi[0].toInt() and 0xFF}.${moi[1].toInt() and 0xFF}.${moi[2].toInt() and 0xFF}."
    val client = Http.client.newBuilder()
        .connectTimeout(700, java.util.concurrent.TimeUnit.MILLISECONDS)
        .readTimeout(1, java.util.concurrent.TimeUnit.SECONDS).build()
    val limite = kotlinx.coroutines.sync.Semaphore(64)
    kotlinx.coroutines.coroutineScope {
        (1..254).filter { it != (moi[3].toInt() and 0xFF) }.map { n ->
            async {
                limite.withPermit {
                    val url = "http://$base$n:$port"
                    runCatching {
                        client.newCall(okhttp3.Request.Builder().url("$url/api/v1/info").build()).execute().use { r ->
                            if (!r.isSuccessful) return@use null
                            val info = json.decodeFromString<ServerInfo>(r.body.string())
                            if (info.app == "NineReader") FoundServer(info.name, url) else null
                        }
                    }.getOrNull()
                }
            }
        }.awaitAll().filterNotNull()
    }
}
