package app.ninereader.reader

import app.ninereader.R
import androidx.compose.ui.res.stringResource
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
        Titre(stringResource(R.string.reader_section_mode).uppercase())
        Choix(
            listOf(
                Triple(ReadingMode.PAGED_LTR, stringResource(R.string.reader_mode_pages), Icons.AutoMirrored.Rounded.MenuBook),
                Triple(ReadingMode.PAGED_RTL, stringResource(R.string.reader_mode_manga), Icons.Rounded.AutoStories),
                Triple(ReadingMode.VERTICAL, stringResource(R.string.reader_mode_vertical), Icons.Rounded.ViewDay),
                Triple(ReadingMode.WEBTOON, stringResource(R.string.mode_webtoon), Icons.Rounded.ViewStream),
            ), s.mode,
        ) { onChange(s.copy(mode = it)) }

        Titre(stringResource(R.string.reader_section_fit).uppercase())
        Choix(
            listOf(
                Triple(FitMode.SCREEN, stringResource(R.string.reader_fit_screen), null),
                Triple(FitMode.WIDTH, stringResource(R.string.reader_fit_width), null),
                Triple(FitMode.HEIGHT, stringResource(R.string.reader_fit_height), null),
            ), s.fit,
        ) { onChange(s.copy(fit = it)) }
        Interrupteur(stringResource(R.string.reader_crop_title), stringResource(R.string.reader_crop_desc), s.cropBorders) { onChange(s.copy(cropBorders = it)) }
        if (paged) {
            Interrupteur(stringResource(R.string.reader_spreads_title), stringResource(R.string.reader_spreads_desc), s.spreadsInLandscape) { onChange(s.copy(spreadsInLandscape = it)) }
            if (s.spreadsInLandscape) Interrupteur(stringResource(R.string.reader_spread_offset_title), stringResource(R.string.reader_spread_offset_desc), s.spreadOffset) { onChange(s.copy(spreadOffset = it)) }
            Interrupteur(stringResource(R.string.reader_split_title), stringResource(R.string.reader_split_desc), s.splitSpreadsInPortrait) { onChange(s.copy(splitSpreadsInPortrait = it)) }
            Interrupteur(stringResource(R.string.reader_page_animation), null, s.pageAnimation) { onChange(s.copy(pageAnimation = it)) }
        } else {
            Curseur(stringResource(R.string.reader_vertical_gap), s.verticalGap.toFloat(), 0f..48f, "${s.verticalGap} dp") { onChange(s.copy(verticalGap = it.toInt())) }
        }

        Titre(stringResource(R.string.reader_section_navigation).uppercase())
        Choix(
            listOf(
                Triple(TapLayout.SIDES, stringResource(R.string.reader_tap_sides), null),
                Triple(TapLayout.EDGES, stringResource(R.string.reader_tap_edges), null),
                Triple(TapLayout.L_SHAPE, stringResource(R.string.reader_tap_l_shape), null),
                Triple(TapLayout.OFF, stringResource(R.string.reader_tap_off), null),
            ), s.tapLayout,
        ) { onChange(s.copy(tapLayout = it)) }
        if (s.tapLayout != TapLayout.OFF) Interrupteur(stringResource(R.string.reader_invert_taps), null, s.invertTaps) { onChange(s.copy(invertTaps = it)) }
        Interrupteur(stringResource(R.string.reader_volume_keys), null, s.volumeKeys) { onChange(s.copy(volumeKeys = it)) }
        Curseur(stringResource(R.string.reader_double_tap_zoom), s.doubleTapZoom, 1.5f..5f, "×${"%.1f".format(s.doubleTapZoom)}") { onChange(s.copy(doubleTapZoom = it)) }

        Titre(stringResource(R.string.reader_section_display).uppercase())
        Choix(
            listOf(
                Triple(PageBackground.BLACK, stringResource(R.string.reader_bg_black), null),
                Triple(PageBackground.GRAY, stringResource(R.string.reader_bg_gray), null),
                Triple(PageBackground.WHITE, stringResource(R.string.reader_bg_white), null),
                Triple(PageBackground.AUTO, stringResource(R.string.reader_bg_auto), null),
            ), s.background,
        ) { onChange(s.copy(background = it)) }
        Choix(
            listOf(Triple(0, stringResource(R.string.reader_orientation_auto), null), Triple(1, stringResource(R.string.reader_orientation_portrait), null), Triple(2, stringResource(R.string.reader_orientation_landscape), null)),
            s.lockOrientation,
        ) { onChange(s.copy(lockOrientation = it)) }
        Interrupteur(stringResource(R.string.reader_system_brightness), null, s.brightness < 0) { onChange(s.copy(brightness = if (it) -1f else 0.5f)) }
        if (s.brightness >= 0) Curseur(stringResource(R.string.reader_brightness), s.brightness, 0.01f..1f, stringResource(R.string.percent, (s.brightness * 100).toInt())) { onChange(s.copy(brightness = it)) }
        Curseur(stringResource(R.string.reader_warmth), s.warmth, 0f..1f, if (s.warmth == 0f) stringResource(R.string.reader_warmth_off) else stringResource(R.string.percent, (s.warmth * 100).toInt())) { onChange(s.copy(warmth = it)) }
        Interrupteur(stringResource(R.string.reader_grayscale), null, s.grayscale) { onChange(s.copy(grayscale = it)) }
        Interrupteur(stringResource(R.string.reader_fullscreen_title), stringResource(R.string.reader_fullscreen_desc), s.fullscreen) { onChange(s.copy(fullscreen = it)) }
        Interrupteur(stringResource(R.string.reader_keep_screen_on), null, s.keepScreenOn) { onChange(s.copy(keepScreenOn = it)) }
        Interrupteur(stringResource(R.string.reader_show_page_number), null, s.showPageNumber) { onChange(s.copy(showPageNumber = it)) }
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
