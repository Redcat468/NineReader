package app.ninereader.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.ChevronRight
import androidx.compose.material.icons.rounded.Dns
import androidx.compose.material.icons.rounded.SystemUpdate
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.ninereader.BuildConfig
import app.ninereader.NineApp
import app.ninereader.data.AppVersion
import app.ninereader.data.ReaderSettings
import app.ninereader.data.ServerState
import app.ninereader.data.StorageRules
import app.ninereader.data.Updater
import app.ninereader.reader.ReaderSettingsPanel
import app.ninereader.ui.components.relativeTime
import app.ninereader.ui.theme.Bad
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import app.ninereader.ui.theme.Ok
import app.ninereader.ui.theme.Panel
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen() {
    val g = NineApp.graph
    val lib = g.library
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val conn by g.connection.collectAsStateWithLifecycle()
    val server by lib.server.collectAsStateWithLifecycle()
    val syncing by lib.syncing.collectAsStateWithLifecycle()
    val last by g.settings.lastSync.collectAsState(0L)
    val reader by g.settings.reader.collectAsState(ReaderSettings())
    val rules by g.settings.rules.collectAsState(StorageRules())
    var panneauLecteur by remember { mutableStateOf(false) }
    var panneauStockage by remember { mutableStateOf(false) }
    var deconnexion by remember { mutableStateOf(false) }
    var maj by remember { mutableStateOf<AppVersion?>(null) }
    var majProgres by remember { mutableStateOf<Float?>(null) }

    LaunchedEffect(conn?.url) { conn?.url?.let { maj = Updater.check(it) } }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).statusBarsPadding().padding(horizontal = 28.dp).padding(top = 24.dp, bottom = 60.dp)) {
        Text("Réglages", style = MaterialTheme.typography.displaySmall)
        Spacer(Modifier.height(24.dp))
        Column(Modifier.widthIn(max = 720.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Carte {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.Dns, null, tint = Gold)
                    Spacer(Modifier.width(14.dp))
                    Column(Modifier.weight(1f)) {
                        Text(conn?.name ?: "Serveur", style = MaterialTheme.typography.titleMedium)
                        Text(conn?.url?.removePrefix("http://") ?: "", color = Muted, style = MaterialTheme.typography.bodySmall)
                    }
                    val (c, t) = when (server) {
                        ServerState.ONLINE -> Ok to "Connecté"
                        ServerState.OFFLINE -> Bad to "Injoignable"
                        ServerState.UNAUTHORIZED -> Bad to "Session expirée"
                        ServerState.UNKNOWN -> Muted to "…"
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        androidx.compose.foundation.layout.Box(Modifier.size(8.dp).clip(CircleShape).background(c))
                        Spacer(Modifier.width(8.dp)); Text(t, color = c, style = MaterialTheme.typography.labelLarge)
                    }
                }
                Spacer(Modifier.height(14.dp))
                Text(if (last > 0) "Dernière synchronisation ${relativeTime(last / 1000.0)}" else "Jamais synchronisé", color = Muted, style = MaterialTheme.typography.bodySmall)
                Spacer(Modifier.height(12.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    FilledTonalButton(onClick = { scope.launch { lib.sync() } }, enabled = !syncing) { Text(if (syncing) "Synchronisation…" else "Synchroniser maintenant") }
                    TextButton(onClick = { deconnexion = true }) { Text("Changer de serveur", color = Bad) }
                }
                if (server == ServerState.UNAUTHORIZED) Text("La session a expiré ou l'appareil a été révoqué : choisis à nouveau ton profil.", color = Bad, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 10.dp))
            }
            conn?.profile?.let { u ->
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Color.White.copy(alpha = 0.04f)).padding(20.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    androidx.compose.foundation.layout.Box(Modifier.size(44.dp).clip(RoundedCornerShape(14.dp)).background(couleurProfil(u.color)), contentAlignment = Alignment.Center) {
                        Text(u.name.take(1).uppercase(), color = Ink, fontWeight = androidx.compose.ui.text.font.FontWeight.ExtraBold, style = MaterialTheme.typography.titleLarge)
                    }
                    Spacer(Modifier.width(14.dp))
                    Column(Modifier.weight(1f)) {
                        Text(u.name, style = MaterialTheme.typography.titleMedium)
                        Text(if (u.role == "admin") "Administrateur" else "Lecteur", color = Muted, style = MaterialTheme.typography.bodySmall)
                    }
                    FilledTonalButton(onClick = { scope.launch { lib.signOutProfile() } }) { Text("Changer de profil") }
                }
            }
            Ligne("Lecteur", "${modeLabel(reader)} · ${if (reader.cropBorders) "rognage auto" else "sans rognage"}") { panneauLecteur = true }
            Ligne("Stockage et téléchargements", if (rules.wifiOnly) "Wi-Fi uniquement" else "Tout réseau") { panneauStockage = true }
            if (BuildConfig.SELF_UPDATE) {
                Carte {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.SystemUpdate, null, tint = if (maj != null) Gold else Muted)
                        Spacer(Modifier.width(14.dp))
                        Column(Modifier.weight(1f)) {
                            Text(if (maj != null) "Mise à jour disponible : ${maj!!.versionName}" else "NineReader est à jour", style = MaterialTheme.typography.titleMedium)
                            Text("Version ${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})", color = Muted, style = MaterialTheme.typography.bodySmall)
                            maj?.notes?.takeIf { it.isNotBlank() }?.let { Text(it, color = Muted, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 6.dp)) }
                        }
                        if (maj != null && majProgres == null) Button(onClick = {
                            val u = conn?.url ?: return@Button
                            majProgres = 0f
                            scope.launch { runCatching { Updater.downloadAndInstall(ctx, u) { majProgres = it } }; majProgres = null }
                        }, colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Ink)) { Text("Installer") }
                    }
                    majProgres?.let { LinearProgressIndicator(progress = { it }, modifier = Modifier.fillMaxWidth().padding(top = 12.dp), color = Gold) }
                }
            } else {
                Text("Version ${BuildConfig.VERSION_NAME}", color = Muted, style = MaterialTheme.typography.bodySmall)
            }
            Text("NineReader — le 9ᵉ art, chez toi.", color = Muted.copy(alpha = 0.6f), style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 20.dp))
        }
    }

    if (panneauLecteur) ModalBottomSheet(onDismissRequest = { panneauLecteur = false }, containerColor = Panel) {
        Text("LECTEUR — RÉGLAGES PAR DÉFAUT", style = Eyebrow, modifier = Modifier.padding(horizontal = 28.dp))
        ReaderSettingsPanel(reader, landscape = false) { s -> scope.launch { g.settings.saveReader(s) } }
    }
    if (panneauStockage) ModalBottomSheet(onDismissRequest = { panneauStockage = false }, containerColor = Panel) {
        ReglesStockage(rules) { r -> scope.launch { g.settings.saveRules(r); lib.applyRules() } }
    }
    if (deconnexion) AlertDialog(
        onDismissRequest = { deconnexion = false },
        title = { Text("Changer de serveur ?") },
        text = { Text("Les albums téléchargés restent sur la tablette ; la progression non synchronisée est conservée et sera envoyée au prochain serveur appairé.") },
        confirmButton = { TextButton(onClick = { deconnexion = false; scope.launch { lib.disconnect() } }) { Text("Continuer", color = Bad) } },
        dismissButton = { TextButton(onClick = { deconnexion = false }) { Text("Annuler") } },
    )
}

fun modeLabel(s: ReaderSettings) = when (s.mode) {
    app.ninereader.data.ReadingMode.PAGED_LTR -> "Pages, gauche → droite"
    app.ninereader.data.ReadingMode.PAGED_RTL -> "Pages, droite → gauche (manga)"
    app.ninereader.data.ReadingMode.VERTICAL -> "Défilement vertical continu"
    app.ninereader.data.ReadingMode.WEBTOON -> "Webtoon"
}

@Composable
private fun Carte(content: @Composable () -> Unit) {
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Color.White.copy(alpha = 0.04f)).padding(20.dp)) { content() }
}

@Composable
private fun Ligne(titre: String, sous: String, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Color.White.copy(alpha = 0.04f)).clickable(onClick = onClick).padding(20.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(titre, style = MaterialTheme.typography.titleMedium)
            Text(sous, color = Muted, style = MaterialTheme.typography.bodySmall)
        }
        Icon(Icons.Rounded.ChevronRight, null, tint = Muted)
    }
}
