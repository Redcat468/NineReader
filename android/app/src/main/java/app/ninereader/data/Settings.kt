package app.ninereader.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.serialization.json.Json

private val Context.store by preferencesDataStore("ninereader")

val json = Json { ignoreUnknownKeys = true; encodeDefaults = true; explicitNulls = false }

data class Connection(val url: String, val token: String, val name: String)

class Settings(private val context: Context) {
    private object K {
        val url = stringPreferencesKey("server_url")
        val token = stringPreferencesKey("token")
        val name = stringPreferencesKey("server_name")
        val rev = longPreferencesKey("last_rev")
        val lastSync = longPreferencesKey("last_sync")
        val reader = stringPreferencesKey("reader")
        val rules = stringPreferencesKey("storage_rules")
    }

    val connection: Flow<Connection?> = context.store.data.map { p ->
        val url = p[K.url]; val token = p[K.token]
        if (url.isNullOrBlank() || token.isNullOrBlank()) null else Connection(url, token, p[K.name] ?: "NineReader")
    }
    val lastSync: Flow<Long> = context.store.data.map { it[K.lastSync] ?: 0L }
    val reader: Flow<ReaderSettings> = context.store.data.map { p ->
        p[K.reader]?.let { runCatching { json.decodeFromString<ReaderSettings>(it) }.getOrNull() } ?: ReaderSettings()
    }
    val rules: Flow<StorageRules> = context.store.data.map { p ->
        p[K.rules]?.let { runCatching { json.decodeFromString<StorageRules>(it) }.getOrNull() } ?: StorageRules()
    }

    suspend fun connectionNow() = connection.first()
    suspend fun rev() = context.store.data.first()[K.rev] ?: 0L
    suspend fun setRev(rev: Long) = context.store.edit { it[K.rev] = rev; it[K.lastSync] = System.currentTimeMillis() }

    suspend fun saveConnection(url: String, token: String, name: String) = context.store.edit {
        it[K.url] = url; it[K.token] = token; it[K.name] = name; it[K.rev] = 0L
    }

    suspend fun forget() = context.store.edit { it.remove(K.token); it.remove(K.url); it[K.rev] = 0L }
    suspend fun saveReader(s: ReaderSettings) = context.store.edit { it[K.reader] = json.encodeToString(ReaderSettings.serializer(), s) }
    suspend fun saveRules(r: StorageRules) = context.store.edit { it[K.rules] = json.encodeToString(StorageRules.serializer(), r) }
}
