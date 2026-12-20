package app.ninereader.reader

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.MenuBook
import androidx.compose.material.icons.rounded.AutoStories
import androidx.compose.material.icons.rounded.ViewDay
import androidx.compose.material.icons.rounded.ViewStream
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import app.ninereader.data.FitMode
import app.ninereader.data.PageBackground
import app.ninereader.data.ReaderSettings
import app.ninereader.data.ReadingMode
import app.ninereader.data.TapLayout
import app.ninereader.ui.screens.Interrupteur
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted

@Composable
fun ReaderSettingsPanel(
    s: ReaderSettings,
    landscape: Boolean,
    header: (@Composable () -> Unit)? = null,
    onChange: (ReaderSettings) -> Unit,
) {
    val paged = s.mode == ReadingMode.PAGED_LTR || s.mode == ReadingMode.PAGED_RTL
    Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 28.dp).padding(bottom = 32.dp).navigationBarsPadding()) {
        header?.invoke()
        Titre("MODE DE LECTURE")
        Choix(
            listOf(
                Triple(ReadingMode.PAGED_LTR, "Pages", Icons.AutoMirrored.Rounded.MenuBook),
                Triple(ReadingMode.PAGED_RTL, "Manga", Icons.Rounded.AutoStories),
                Triple(ReadingMode.VERTICAL, "Vertical", Icons.Rounded.ViewDay),
                Triple(ReadingMode.WEBTOON, "Webtoon", Icons.Rounded.ViewStream),
            ), s.mode,
        ) { onChange(s.copy(mode = it)) }

        Titre("AJUSTEMENT")
        Choix(
            listOf(
                Triple(FitMode.SCREEN, "Écran", null),
                Triple(FitMode.WIDTH, "Largeur", null),
                Triple(FitMode.HEIGHT, "Hauteur", null),
            ), s.fit,
        ) { onChange(s.copy(fit = it)) }
        Interrupteur("Rogner les marges automatiquement", "Supprime les bords blancs ou noirs autour des planches.", s.cropBorders) { onChange(s.copy(cropBorders = it)) }
        if (paged) {
            Interrupteur("Double page en paysage", "Affiche deux pages côte à côte, comme un album ouvert.", s.spreadsInLandscape) { onChange(s.copy(spreadsInLandscape = it)) }
            if (s.spreadsInLandscape) Interrupteur("Décaler d'une page", "Corrige l'appariement si les doubles pages sont décalées.", s.spreadOffset) { onChange(s.copy(spreadOffset = it)) }
            Interrupteur("Couper les doubles pages en portrait", "Une planche panoramique est affichée en deux moitiés.", s.splitSpreadsInPortrait) { onChange(s.copy(splitSpreadsInPortrait = it)) }
            Interrupteur("Animation de page", null, s.pageAnimation) { onChange(s.copy(pageAnimation = it)) }
        } else {
            Curseur("Espace entre les pages", s.verticalGap.toFloat(), 0f..48f, "${s.verticalGap} dp") { onChange(s.copy(verticalGap = it.toInt())) }
        }

        Titre("NAVIGATION")
        Choix(
            listOf(
                Triple(TapLayout.SIDES, "Côtés", null),
                Triple(TapLayout.EDGES, "Bords", null),
                Triple(TapLayout.L_SHAPE, "En L", null),
                Triple(TapLayout.OFF, "Aucune", null),
            ), s.tapLayout,
        ) { onChange(s.copy(tapLayout = it)) }
        if (s.tapLayout != TapLayout.OFF) Interrupteur("Inverser les zones de toucher", null, s.invertTaps) { onChange(s.copy(invertTaps = it)) }
        Interrupteur("Tourner les pages avec le volume", null, s.volumeKeys) { onChange(s.copy(volumeKeys = it)) }
        Curseur("Zoom du double-toucher", s.doubleTapZoom, 1.5f..5f, "×${"%.1f".format(s.doubleTapZoom)}") { onChange(s.copy(doubleTapZoom = it)) }

        Titre("AFFICHAGE")
        Choix(
            listOf(
                Triple(PageBackground.BLACK, "Noir", null),
                Triple(PageBackground.GRAY, "Gris", null),
                Triple(PageBackground.WHITE, "Blanc", null),
                Triple(PageBackground.AUTO, "Auto", null),
            ), s.background,
        ) { onChange(s.copy(background = it)) }
        Choix(
            listOf(Triple(0, "Rotation auto", null), Triple(1, "Portrait", null), Triple(2, "Paysage", null)),
            s.lockOrientation,
        ) { onChange(s.copy(lockOrientation = it)) }
        Interrupteur("Luminosité du système", null, s.brightness < 0) { onChange(s.copy(brightness = if (it) -1f else 0.5f)) }
        if (s.brightness >= 0) Curseur("Luminosité", s.brightness, 0.01f..1f, "${(s.brightness * 100).toInt()} %") { onChange(s.copy(brightness = it)) }
        Curseur("Filtre chaud (lecture du soir)", s.warmth, 0f..1f, if (s.warmth == 0f) "désactivé" else "${(s.warmth * 100).toInt()} %") { onChange(s.copy(warmth = it)) }
        Interrupteur("Niveaux de gris", null, s.grayscale) { onChange(s.copy(grayscale = it)) }
        Interrupteur("Plein écran", "Masque les barres système pendant la lecture.", s.fullscreen) { onChange(s.copy(fullscreen = it)) }
        Interrupteur("Garder l'écran allumé", null, s.keepScreenOn) { onChange(s.copy(keepScreenOn = it)) }
        Interrupteur("Afficher le numéro de page", null, s.showPageNumber) { onChange(s.copy(showPageNumber = it)) }
    }
}

@Composable
private fun Titre(t: String) {
    Text(t, style = Eyebrow, modifier = Modifier.padding(top = 22.dp, bottom = 10.dp))
}

@Composable
private fun <T> Choix(options: List<Triple<T, String, ImageVector?>>, actuel: T, onSelect: (T) -> Unit) {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.05f)).padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        options.forEach { (v, label, icon) ->
            val sel = v == actuel
            val bg by animateColorAsState(if (sel) Gold else Color.Transparent, label = "c")
            val fg by animateColorAsState(if (sel) Ink else Color.White.copy(alpha = 0.75f), label = "f")
            Column(
                Modifier.weight(1f).clip(RoundedCornerShape(12.dp)).background(bg).clickable { onSelect(v) }.padding(vertical = if (icon != null) 10.dp else 11.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                if (icon != null) { Icon(icon, null, tint = fg, modifier = Modifier.size(20.dp)); Spacer(Modifier.height(4.dp)) }
                Text(label, color = fg, style = MaterialTheme.typography.labelLarge, textAlign = TextAlign.Center, maxLines = 1)
            }
        }
    }
    Spacer(Modifier.height(6.dp))
}

@Composable
private fun Curseur(titre: String, valeur: Float, plage: ClosedFloatingPointRange<Float>, affichage: String, onChange: (Float) -> Unit) {
    var local by remember(valeur) { mutableFloatStateOf(valeur) }
    Column(Modifier.padding(vertical = 6.dp)) {
        Row {
            Text(titre, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
            Text(affichage, color = Muted, style = MaterialTheme.typography.bodyMedium)
        }
        Slider(local, { local = it }, valueRange = plage, onValueChangeFinished = { onChange(local) })
    }
}
