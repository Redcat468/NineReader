package app.ninereader.ui.screens

import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.stringResource
import androidx.compose.foundation.layout.width
import app.ninereader.R
import androidx.compose.ui.res.painterResource
import androidx.compose.foundation.Image
import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Dns
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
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
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import app.ninereader.NineApp
import app.ninereader.data.FoundServer
import app.ninereader.data.Http
import app.ninereader.data.PairRequest
import app.ninereader.data.discoverServers
import app.ninereader.data.scanSubnet
import app.ninereader.ui.theme.Bad
import app.ninereader.ui.theme.Display
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import kotlinx.coroutines.launch

private const val LOCAL_NETWORK = "android.permission.ACCESS_LOCAL_NETWORK"

/** Premier lancement : trouver le serveur sur le réseau local, saisir le code d'appairage, puis choisir son profil. */
@Composable
fun ConnectScreen() {
    val ctx = LocalContext.current
    val res = LocalResources.current
    val scope = rememberCoroutineScope()
    var permis by remember {
        mutableStateOf(Build.VERSION.SDK_INT < 37 || ContextCompat.checkSelfPermission(ctx, LOCAL_NETWORK) == PackageManager.PERMISSION_GRANTED)
    }
    val demande = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { r ->
        permis = r[LOCAL_NETWORK] ?: permis || Build.VERSION.SDK_INT < 37
    }
    LaunchedEffect(Unit) {
        val perms = buildList {
            if (Build.VERSION.SDK_INT >= 37 && !permis) add(LOCAL_NETWORK)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }
        if (perms.isNotEmpty()) demande.launch(perms.toTypedArray()) else permis = true
    }
    val mdns by remember(permis) { if (permis) discoverServers(ctx) else kotlinx.coroutines.flow.flowOf(emptyList()) }.collectAsState(emptyList())
    var balayage by remember { mutableStateOf(emptyList<FoundServer>()) }
    LaunchedEffect(permis) {
        if (!permis) return@LaunchedEffect
        kotlinx.coroutines.delay(1500)          // laisse une chance au mDNS, puis balaie le sous-réseau
        while (true) {
            if (mdns.isEmpty()) balayage = runCatching { scanSubnet(ctx) }.getOrDefault(emptyList())
            kotlinx.coroutines.delay(8000)
        }
    }
    val trouves = remember(mdns, balayage) { (mdns + balayage).distinctBy { it.url } }

    var cible by remember { mutableStateOf<FoundServer?>(null) }
    var manuel by remember { mutableStateOf(false) }
    var adresse by remember { mutableStateOf("") }
    var erreur by remember { mutableStateOf<String?>(null) }
    var occupe by remember { mutableStateOf(false) }

    fun verifier(url: String) = scope.launch {
        occupe = true; erreur = null
        val u = (if (url.startsWith("http")) url else "http://$url").let { if (Regex(":\\d+").containsMatchIn(it.substringAfter("://"))) it else "$it:8420" }
        runCatching { Http.api(u).info("${u.trimEnd('/')}/api/v1/info") }
            .onSuccess { cible = FoundServer(it.name, u) }
            .onFailure { erreur = res.getString(R.string.connect_no_server) }
        occupe = false
    }

    Box(
        Modifier.fillMaxSize().background(Ink)
            .background(Brush.radialGradient(listOf(Gold.copy(alpha = 0.12f), Color.Transparent), radius = 1400f))
            .safeDrawingPadding().imePadding(),
        contentAlignment = Alignment.Center,
    ) {
        Column(Modifier.widthIn(max = 460.dp).padding(28.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Image(painterResource(R.drawable.logo_mark), contentDescription = null, modifier = Modifier.size(104.dp))
            Spacer(Modifier.height(18.dp))
            Text(androidx.compose.ui.text.buildAnnotatedString {
                append("Nine")
                pushStyle(androidx.compose.ui.text.SpanStyle(color = Gold)); append("Reader"); pop()
            }, style = MaterialTheme.typography.displaySmall, fontWeight = FontWeight.ExtraBold)
            Spacer(Modifier.height(6.dp))
            Text(stringResource(R.string.connect_tagline), color = Muted, textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(40.dp))

            val appaire by NineApp.graph.pairing.collectAsState()
            if (appaire != null) {
                ProfileStep(appaire!!)
                return@Column
            }
            AnimatedContent(cible, transitionSpec = { (fadeIn() + slideInVertically { it / 8 }) togetherWith fadeOut() }, label = "etape") { c ->
                if (c == null) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                        if (!manuel) {
                            Text(stringResource(R.string.connect_servers_on_network).uppercase(), style = Eyebrow)
                            Spacer(Modifier.height(14.dp))
                            if (trouves.isEmpty()) Recherche()
                            trouves.forEach { s ->
                                Row(
                                    Modifier.fillMaxWidth().padding(vertical = 5.dp).clip(RoundedCornerShape(18.dp))
                                        .background(Color.White.copy(alpha = 0.05f)).border(1.dp, Color.White.copy(alpha = 0.08f), RoundedCornerShape(18.dp))
                                        .clickable { cible = s }.padding(18.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    Icon(Icons.Rounded.Dns, null, tint = Gold)
                                    Spacer(Modifier.width(14.dp))
                                    Column(Modifier.weight(1f)) {
                                        Text(s.name, style = MaterialTheme.typography.titleMedium)
                                        Text(s.url.removePrefix("http://"), style = MaterialTheme.typography.bodySmall, color = Muted)
                                    }
                                }
                            }
                            Spacer(Modifier.height(18.dp))
                            TextButton(onClick = { manuel = true }) { Icon(Icons.Rounded.Edit, null, Modifier.size(16.dp)); Spacer(Modifier.width(8.dp)); Text(stringResource(R.string.connect_enter_address)) }
                        } else {
                            OutlinedTextField(
                                adresse, { adresse = it; erreur = null }, label = { Text(stringResource(R.string.connect_server_address)) },
                                placeholder = { Text("192.168.1.20:8420") }, singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                                modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp),
                            )
                            Spacer(Modifier.height(16.dp))
                            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                TextButton(onClick = { manuel = false }) { Text(stringResource(R.string.action_back)) }
                                Button(onClick = { verifier(adresse.trim()) }, enabled = adresse.isNotBlank() && !occupe) {
                                    if (occupe) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text(stringResource(R.string.action_next))
                                }
                            }
                        }
                        if (!permis) Text(stringResource(R.string.connect_allow_local_network), color = Muted, style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 12.dp))
                        erreur?.let { Text(it, color = Bad, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 12.dp)) }
                    }
                } else {
                    Appairage(c, onBack = { cible = null })
                }
            }
        }
    }
}

@Composable
private fun Recherche() {
    val t = rememberInfiniteTransition(label = "radar")
    val s by t.animateFloat(0.6f, 1.4f, infiniteRepeatable(tween(1600), RepeatMode.Restart), label = "s")
    val a by t.animateFloat(0.5f, 0f, infiniteRepeatable(tween(1600), RepeatMode.Restart), label = "a")
    Box(Modifier.size(120.dp), contentAlignment = Alignment.Center) {
        Box(Modifier.size(90.dp).scale(s).alpha(a).clip(CircleShape).border(2.dp, Gold, CircleShape))
        Box(Modifier.size(14.dp).clip(CircleShape).background(Gold))
    }
    Text(stringResource(R.string.connect_searching), color = Muted, style = MaterialTheme.typography.bodySmall)
}

@Composable
private fun Appairage(s: FoundServer, onBack: () -> Unit) {
    val res = LocalResources.current
    val scope = rememberCoroutineScope()
    var code by remember { mutableStateOf("") }
    var erreur by remember { mutableStateOf<String?>(null) }
    var occupe by remember { mutableStateOf(false) }
    val focus = remember { FocusRequester() }
    LaunchedEffect(Unit) { focus.requestFocus() }

    fun valider() = scope.launch {
        occupe = true; erreur = null
        val nom = "${Build.MANUFACTURER.replaceFirstChar { it.uppercase() }} ${Build.MODEL}"
        runCatching { Http.api(s.url).pair("${s.url.trimEnd('/')}/api/v1/pair", PairRequest(code, nom)) }
            .onSuccess { r ->
                val g = NineApp.graph
                g.settings.saveConnection(s.url, r.token, s.name)   // étape suivante : choix du profil
            }
            .onFailure { erreur = res.getString(R.string.connect_invalid_code); code = "" }
        occupe = false
    }

    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, null) }
            Text(s.name, style = MaterialTheme.typography.titleMedium)
        }
        Spacer(Modifier.height(10.dp))
        Text(stringResource(R.string.connect_pair_instructions), color = Muted, textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyMedium)
        Spacer(Modifier.height(26.dp))
        BasicTextField(
            value = code,
            onValueChange = { v -> code = v.filter(Char::isDigit).take(6); erreur = null; if (code.length == 6) valider() },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            modifier = Modifier.focusRequester(focus),
            decorationBox = {
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    repeat(6) { i ->
                        val actif = i == code.length
                        Box(
                            Modifier.size(width = 50.dp, height = 64.dp).clip(RoundedCornerShape(14.dp))
                                .background(Color.White.copy(alpha = 0.06f))
                                .border(if (actif) 2.dp else 1.dp, if (actif) Gold else Color.White.copy(alpha = 0.1f), RoundedCornerShape(14.dp)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(code.getOrNull(i)?.toString() ?: "", fontFamily = Display, fontWeight = FontWeight.Bold, fontSize = 28.sp)
                        }
                        if (i == 2) Spacer(Modifier.width(6.dp))
                    }
                }
            },
        )
        Spacer(Modifier.height(22.dp))
        if (occupe) CircularProgressIndicator(color = Gold)
        erreur?.let { Text(it, color = Bad) }
        Spacer(Modifier.height(12.dp))
        Button(onClick = { valider() }, enabled = code.length == 6 && !occupe, colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Ink)) { Text(stringResource(R.string.connect_pair_button)) }
    }
}
