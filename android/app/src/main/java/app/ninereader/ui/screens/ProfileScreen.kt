package app.ninereader.ui.screens

import androidx.compose.ui.platform.LocalResources
import app.ninereader.R
import androidx.compose.ui.res.stringResource
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.automirrored.rounded.Backspace
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.ninereader.NineApp
import app.ninereader.data.Http
import app.ninereader.data.Pairing
import app.ninereader.data.UserProfile
import app.ninereader.data.apiError
import app.ninereader.data.bearer
import app.ninereader.ui.theme.Bad
import app.ninereader.ui.theme.Display
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

fun couleurProfil(hex: String): Color = runCatching { Color(android.graphics.Color.parseColor(hex)) }.getOrDefault(Gold)

/** Après l'appairage : « Qui lit ? », puis le PIN du profil choisi. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ProfileStep(pairing: Pairing) {
    val g = NineApp.graph
    val res = LocalResources.current
    val scope = rememberCoroutineScope()
    var profils by remember { mutableStateOf<List<UserProfile>?>(null) }
    var erreurReseau by remember { mutableStateOf<String?>(null) }
    var choisi by remember { mutableStateOf<UserProfile?>(null) }

    suspend fun charger() {
        erreurReseau = null
        runCatching { Http.api(pairing.url).users(bearer(pairing.deviceToken)) }
            .onSuccess { liste ->
                profils = liste
                val dernier = g.settings.lastUser()
                if (choisi == null) choisi = liste.singleOrNull() ?: liste.firstOrNull { it.id.toLong() == dernier }
            }
            .onFailure { e ->
                if (e is retrofit2.HttpException && e.code() == 401) g.library.disconnect()   // appareil révoqué : nouvel appairage
                else erreurReseau = res.getString(R.string.profile_server_unreachable)
            }
    }
    LaunchedEffect(pairing) { charger() }

    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
        AnimatedContent(choisi, transitionSpec = { (fadeIn() + slideInVertically { it / 10 }) togetherWith fadeOut() }, label = "profil") { p ->
            if (p == null) {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                    Text(stringResource(R.string.profile_who_is_reading).uppercase(), style = Eyebrow)
                    Spacer(Modifier.height(20.dp))
                    when {
                        erreurReseau != null -> {
                            Text(erreurReseau!!, color = Bad, textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyMedium)
                            TextButton(onClick = { scope.launch { charger() } }) { Text(stringResource(R.string.action_retry)) }
                        }
                        profils == null -> CircularProgressIndicator(color = Gold)
                        else -> FlowRow(horizontalArrangement = Arrangement.spacedBy(22.dp, Alignment.CenterHorizontally), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                            profils!!.forEach { u ->
                                Column(
                                    Modifier.width(96.dp).clip(RoundedCornerShape(16.dp)).clickable { choisi = u }.padding(vertical = 6.dp),
                                    horizontalAlignment = Alignment.CenterHorizontally,
                                ) {
                                    Pastille(u, 76)
                                    Spacer(Modifier.height(10.dp))
                                    Text(u.name, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis, color = Muted)
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(26.dp))
                    TextButton(onClick = { scope.launch { g.library.disconnect() } }) { Text(stringResource(R.string.profile_use_other_server), color = Muted) }
                }
            } else {
                PavePin(p, onBack = if ((profils?.size ?: 0) > 1) ({ choisi = null }) else null) { pin ->
                    g.library.signIn(pairing, p, pin)
                }
            }
        }
    }
}

@Composable
private fun Pastille(u: UserProfile, taille: Int) {
    Box(Modifier.size(taille.dp).clip(RoundedCornerShape((taille * 0.3f).dp)).background(couleurProfil(u.color)), contentAlignment = Alignment.Center) {
        Text(u.name.trim().take(1).uppercase(), color = Ink, fontFamily = Display, fontWeight = FontWeight.ExtraBold, fontSize = (taille * 0.42f).sp)
    }
}

/** Pavé numérique : le PIN est vérifié par le serveur ; message clair si faux ou profil bloqué. */
@Composable
private fun PavePin(u: UserProfile, onBack: (() -> Unit)?, connecter: suspend (String) -> Unit) {
    val res = LocalResources.current
    val scope = rememberCoroutineScope()
    var pin by remember { mutableStateOf("") }
    var erreur by remember { mutableStateOf<String?>(null) }
    var occupe by remember { mutableStateOf(false) }
    val secousse = remember { Animatable(0f) }

    fun valider() {
        if (pin.length < 4 || occupe) return
        occupe = true; erreur = null
        scope.launch {
            try {
                connecter(pin)
            } catch (e: retrofit2.HttpException) {
                val d = e.apiError()
                erreur = when (e.code()) {
                    429 -> res.getString(R.string.pin_too_many_attempts, d.retry ?: 60)
                    403 -> if ((d.remaining ?: 0) > 0) res.getQuantityString(R.plurals.pin_wrong_remaining, d.remaining!!, d.remaining) else res.getString(R.string.pin_wrong)
                    else -> d.error.ifBlank { res.getString(R.string.pin_sign_in_failed) }
                }
                pin = ""
                for (x in listOf(-14f, 14f, -9f, 9f, -4f, 0f)) secousse.animateTo(x, androidx.compose.animation.core.tween(45))
            } catch (e: Exception) {
                erreur = res.getString(R.string.server_unreachable)
            } finally {
                occupe = false
            }
        }
    }

    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Pastille(u, 48)
            Spacer(Modifier.width(14.dp))
            Column {
                Text(u.name, style = MaterialTheme.typography.titleMedium)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.Lock, null, tint = Muted, modifier = Modifier.size(13.dp))
                    Spacer(Modifier.width(5.dp))
                    Text(stringResource(R.string.pin_enter), color = Muted, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        Spacer(Modifier.height(24.dp))
        Row(Modifier.offset { IntOffset(secousse.value.roundToInt(), 0) }, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            repeat(maxOf(4, pin.length)) { i ->
                Box(Modifier.size(14.dp).clip(CircleShape).background(if (i < pin.length) Gold else Color.White.copy(alpha = 0.15f)))
            }
        }
        Box(Modifier.height(30.dp), contentAlignment = Alignment.Center) {
            erreur?.let { Text(it, color = Bad, style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center) }
        }
        val touches = listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", "<", "0", "OK")
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            touches.chunked(3).forEach { ligne ->
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    ligne.forEach { t ->
                        val ok = t == "OK"
                        Box(
                            Modifier.size(width = 84.dp, height = 64.dp).clip(RoundedCornerShape(18.dp))
                                .background(if (ok) Gold.copy(alpha = if (pin.length >= 4) 1f else 0.35f) else Color.White.copy(alpha = 0.06f))
                                .clickable(enabled = !occupe) {
                                    when (t) {
                                        "<" -> pin = pin.dropLast(1)
                                        "OK" -> valider()
                                        else -> if (pin.length < 8) { pin += t; erreur = null }
                                    }
                                },
                            contentAlignment = Alignment.Center,
                        ) {
                            when {
                                t == "<" -> Icon(Icons.AutoMirrored.Rounded.Backspace, stringResource(R.string.action_delete), tint = Muted)
                                ok && occupe -> CircularProgressIndicator(Modifier.size(22.dp), color = Ink, strokeWidth = 2.dp)
                                else -> Text(t, fontFamily = Display, fontWeight = FontWeight.Bold, fontSize = if (ok) 18.sp else 26.sp, color = if (ok) Ink else Color.White)
                            }
                        }
                    }
                }
            }
        }
        if (onBack != null) {
            Spacer(Modifier.height(18.dp))
            TextButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Rounded.ArrowBack, null, Modifier.size(16.dp)); Spacer(Modifier.width(6.dp)); Text(stringResource(R.string.profile_switch), color = Muted)
            }
        }
    }
}
