package app.ninereader.reader

import androidx.compose.ui.platform.LocalResources
import app.ninereader.R
import androidx.compose.ui.res.stringResource
import android.app.Activity
import android.content.pm.ActivityInfo
import android.content.res.Configuration
import android.view.KeyEvent
import android.view.WindowManager
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.animateScrollBy
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Crop
import androidx.compose.material.icons.rounded.CropFree
import androidx.compose.material.icons.rounded.SkipNext
import androidx.compose.material.icons.rounded.Tune
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.asAndroidColorFilter
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.ninereader.KeyBus
import app.ninereader.NineApp
import app.ninereader.data.BookRow
import app.ninereader.data.FitMode
import app.ninereader.data.PageBackground
import app.ninereader.data.ReaderSettings
import app.ninereader.data.ReadingMode
import app.ninereader.data.SeriesPrefsEntity
import app.ninereader.data.TapLayout
import app.ninereader.data.json
import app.ninereader.ui.LocalNav
import app.ninereader.ui.ReaderKey
import app.ninereader.ui.components.Cover
import app.ninereader.ui.screens.trie
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import app.ninereader.ui.theme.Panel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.launch
import me.saket.telephoto.zoomable.DoubleClickToZoomListener
import me.saket.telephoto.zoomable.ZoomSpec
import me.saket.telephoto.zoomable.ZoomableContentLocation
import me.saket.telephoto.zoomable.rememberZoomableState
import me.saket.telephoto.zoomable.zoomable
import java.io.File

/** Une « vue » du lecteur paginé : une page, deux pages côte à côte, ou une moitié de double page. */
data class Slot(val pages: List<Int>, val half: Int = 0)   // half : 0 entière, 1 moitié gauche, 2 moitié droite

fun buildSlots(count: Int, dims: List<Pair<Int, Int>?>?, spreads: Boolean, offset: Boolean, split: Boolean, rtl: Boolean): List<Slot> {
    fun large(i: Int) = dims?.getOrNull(i)?.let { it.first > it.second * 1.15f } ?: false
    val out = ArrayList<Slot>()
    when {
        split -> for (i in 0 until count) {
            if (large(i)) { out += Slot(listOf(i), if (rtl) 2 else 1); out += Slot(listOf(i), if (rtl) 1 else 2) } else out += Slot(listOf(i))
        }
        spreads -> {
            var i = 0
            if (count > 0) { out += Slot(listOf(0)); i = 1 }          // couverture seule
            if (offset && i < count) { out += Slot(listOf(i)); i++ }
            while (i < count) {
                if (large(i)) { out += Slot(listOf(i)); i++ }
                else if (i + 1 < count && !large(i + 1)) { out += Slot(listOf(i, i + 1)); i += 2 }
                else { out += Slot(listOf(i)); i++ }
            }
        }
        else -> for (i in 0 until count) out += Slot(listOf(i))
    }
    return out
}

private sealed interface Ouverture {
    data object Chargement : Ouverture
    data class Pret(val loader: PageLoader) : Ouverture
    data class Erreur(val message: String) : Ouverture
}

@Composable
fun ReaderScreen(uuid: String) {
    val res = LocalResources.current
    val g = NineApp.graph
    val lib = g.library
    val nav = LocalNav.current
    val scope = rememberCoroutineScope()
    val conn by g.connection.collectAsStateWithLifecycle()
    val livre by lib.dao.bookFlow(uuid).collectAsState(null)
    val global by g.settings.reader.collectAsState(null)
    val config = LocalConfiguration.current
    val landscape = config.orientation == Configuration.ORIENTATION_LANDSCAPE
    val density = LocalDensity.current
    val maxSide = with(density) { maxOf(config.screenWidthDp, config.screenHeightDp).dp.roundToPx() }

    // réglages : globaux, ou mémorisés pour la série
    var seriePrefs by remember { mutableStateOf<ReaderSettings?>(null) }
    var prefsChargees by remember { mutableStateOf(false) }
    LaunchedEffect(livre?.seriesUuid) {
        val su = livre?.seriesUuid ?: return@LaunchedEffect
        seriePrefs = lib.dao.seriesPrefs(su)?.let { runCatching { json.decodeFromString<ReaderSettings>(it.readerJson) }.getOrNull() }
        prefsChargees = true
    }
    val s = seriePrefs ?: global

    var reloadKey by remember { mutableIntStateOf(0) }
    val ouverture by produceState<Ouverture>(Ouverture.Chargement, uuid, reloadKey, livre != null) {
        val b = livre ?: return@produceState
        val f: File = lib.bookFile(uuid)
        value = Ouverture.Chargement
        value = runCatching {
            val src = if (f.exists() && b.downloaded) PageSource.Local(f)
            else {
                val c = conn ?: throw IllegalStateException(res.getString(R.string.reader_error_no_server))
                if (b.pages <= 0) throw IllegalStateException(res.getString(R.string.reader_error_page_count))
                PageSource.Remote(c.url, c.token, uuid, b.pages)
            }
            if (src.count == 0) throw IllegalStateException(res.getString(R.string.reader_error_no_images))
            val loader = PageLoader(src, maxSide)
            val p0 = (if (b.isRead) 0 else (b.page ?: 0)).coerceIn(0, src.count - 1)
            loader.load(p0, seriePrefs?.cropBorders ?: global?.cropBorders ?: true)   // vérifie l'accès à l'album
            Ouverture.Pret(loader)
        }.getOrElse { Ouverture.Erreur(it.message ?: res.getString(R.string.reader_error_generic)) }
    }
    // ferme l'album quand on le quitte ou qu'il est rouvert. On capture la valeur : relire `ouverture`
    // dans onDispose donnerait déjà le NOUVEL état (et fermerait l'album qu'on vient d'ouvrir).
    val ouvertureCourante = ouverture
    DisposableEffect(ouvertureCourante) { onDispose { (ouvertureCourante as? Ouverture.Pret)?.loader?.close() } }

    Box(Modifier.fillMaxSize().background(Color.Black)) {
        val b = livre
        val o = ouverture
        when {
            b == null || s == null || !prefsChargees -> {}
            o is Ouverture.Chargement -> CircularProgressIndicator(Modifier.align(Alignment.Center), color = Gold)
            o is Ouverture.Erreur -> Column(Modifier.align(Alignment.Center).padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                Text(stringResource(R.string.reader_error_title), style = MaterialTheme.typography.titleLarge, color = Color.White)
                Spacer(Modifier.height(8.dp))
                Text(o.message + if (!b.downloaded) "\n" + stringResource(R.string.reader_error_download_hint) else "", color = Muted)
                Spacer(Modifier.height(20.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    TextButton(onClick = { nav.back() }) { Text(stringResource(R.string.action_back)) }
                    Button(onClick = { reloadKey++ }, colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Ink)) { Text(stringResource(R.string.action_retry)) }
                }
            }
            o is Ouverture.Pret -> Lecteur(
                b, o.loader, s, landscape, seriePrefs != null,
                onSettings = { ns, pourSerie ->
                    scope.launch {
                        if (pourSerie) {
                            lib.dao.upsertSeriesPrefs(SeriesPrefsEntity(b.seriesUuid, json.encodeToString(ReaderSettings.serializer(), ns)))
                            seriePrefs = ns
                        } else {
                            if (seriePrefs != null) { lib.dao.deleteSeriesPrefs(b.seriesUuid); seriePrefs = null }
                            g.settings.saveReader(ns)
                        }
                    }
                },
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Lecteur(
    b: BookRow, loader: PageLoader, s: ReaderSettings, landscape: Boolean, pourSerie: Boolean,
    onSettings: (ReaderSettings, Boolean) -> Unit,
) {
    val lib = NineApp.graph.library
    val nav = LocalNav.current
    val scope = rememberCoroutineScope()
    val view = LocalView.current
    val activity = LocalContext.current as Activity
    val count = loader.count
    val rtl = s.mode == ReadingMode.PAGED_RTL
    val paged = s.mode == ReadingMode.PAGED_LTR || rtl

    var ui by remember { mutableStateOf(false) }
    var panneau by remember { mutableStateOf(false) }
    val depart = remember { (if (b.isRead) 0 else (b.page ?: 0)).coerceIn(0, count - 1) }
    var page by remember { mutableIntStateOf(depart) }
    var fin by remember { mutableStateOf(false) }

    // ----- suite de la série
    val serie by remember(b.seriesUuid) { lib.dao.booksOfSeries(b.seriesUuid) }.collectAsState(emptyList())
    val suivant = remember(serie) { serie.trie().let { l -> l.getOrNull(l.indexOfFirst { it.uuid == b.uuid } + 1) } }

    // ----- fenêtre : plein écran, écran allumé, luminosité, orientation
    val controller = remember { WindowCompat.getInsetsController(activity.window, view) }
    LaunchedEffect(ui, s.fullscreen) {
        controller.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        if (s.fullscreen && !ui) controller.hide(WindowInsetsCompat.Type.systemBars()) else controller.show(WindowInsetsCompat.Type.systemBars())
    }
    DisposableEffect(s.keepScreenOn) { view.keepScreenOn = s.keepScreenOn; onDispose { view.keepScreenOn = false } }
    DisposableEffect(s.brightness) {
        val w = activity.window
        w.attributes = w.attributes.apply { screenBrightness = if (s.brightness < 0) WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE else s.brightness }
        onDispose { w.attributes = w.attributes.apply { screenBrightness = WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE } }
    }
    DisposableEffect(s.lockOrientation) {
        activity.requestedOrientation = when (s.lockOrientation) {
            1 -> ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT
            2 -> ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
            else -> ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        }
        onDispose { activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED }
    }
    DisposableEffect(Unit) { onDispose { controller.show(WindowInsetsCompat.Type.systemBars()) } }

    // ----- progression : enregistrée localement (hors ligne), envoyée au serveur en quittant
    LaunchedEffect(page, fin) {
        delay(700)
        lib.saveProgress(b.uuid, if (fin) count - 1 else page, count, fin || page >= count - 1)
    }
    DisposableEffect(Unit) {
        onDispose {
            NineApp.graph.scope.launch {
                delay(800)   // laisse le dernier enregistrement se terminer
                lib.pushProgressSoon()
                runCatching { lib.applyRules() }
            }
        }
    }

    // ----- dimensions des pages (appariement des doubles pages)
    val dims by produceState<List<Pair<Int, Int>?>?>(null, loader) { value = runCatching { loader.allBounds() }.getOrNull() }

    val fond = when (s.background) {
        PageBackground.BLACK -> Color.Black
        PageBackground.GRAY -> Color(0xFF26262B)
        PageBackground.WHITE -> Color(0xFFF4F4F2)
        PageBackground.AUTO -> loader.cached(page, s.cropBorders)?.bitmap?.let { bm -> runCatching { Color(bm.getPixel(1, 1)) }.getOrNull() } ?: Color.Black
    }
    val filtre = remember(s.grayscale) { if (s.grayscale) ColorFilter.colorMatrix(ColorMatrix().apply { setToSaturation(0f) }) else null }

    // ----- navigation commune aux deux modes
    var allerA by remember { mutableStateOf<((Int) -> Unit)?>(null) }
    var pas by remember { mutableStateOf<((Int) -> Unit)?>(null) }

    DisposableEffect(s.volumeKeys, pas) {
        val p = pas
        KeyBus.handler = if (s.volumeKeys && p != null) { code: Int -> p(if (code == KeyEvent.KEYCODE_VOLUME_DOWN) 1 else -1); true } else null
        onDispose { KeyBus.handler = null }
    }
    // « retour » quitte toujours le lecteur (vers la fiche de l'album, voir Nav) : en plein écran, il faut
    // afficher les barres pour atteindre le bouton, il ne doit donc pas servir à les masquer.

    val tap: (Float, Float, Float, Float) -> Unit = { x, y, w, h ->
        val fx = x / w; val fy = y / h
        val zone = when (s.tapLayout) {
            TapLayout.OFF -> 0
            TapLayout.SIDES -> if (fx < 0.3f) -1 else if (fx > 0.7f) 1 else 0
            TapLayout.EDGES -> if (fx < 0.18f) -1 else if (fx > 0.82f) 1 else 0
            TapLayout.L_SHAPE -> if (fy < 0.33f || (fx < 0.33f && fy < 0.66f)) -1 else if (fy > 0.66f || fx > 0.66f) 1 else 0
        }
        if (zone == 0) ui = !ui
        else {
            var dir = if (s.invertTaps) -zone else zone
            if (rtl && s.tapLayout != TapLayout.L_SHAPE) dir = -dir
            ui = false
            pas?.invoke(dir)
        }
    }

    Box(Modifier.fillMaxSize().background(fond)) {
        if (paged) {
            val slots = remember(count, dims, s.spreadsInLandscape, s.spreadOffset, s.splitSpreadsInPortrait, landscape, rtl) {
                buildSlots(count, dims, s.spreadsInLandscape && landscape, s.spreadOffset, s.splitSpreadsInPortrait && !landscape, rtl)
            }
            val slotDe = { p: Int -> slots.indexOfFirst { p in it.pages }.coerceAtLeast(0) }
            val pager = rememberPagerState(initialPage = slotDe(page)) { slots.size + 1 }
            // conserve la page lors d'un changement de disposition (rotation, double page…)
            LaunchedEffect(slots) {
                val cible = if (fin) slots.size else slotDe(page)
                if (pager.currentPage != cible) pager.scrollToPage(cible)
            }
            LaunchedEffect(pager, slots) {
                snapshotFlow { pager.settledPage }.distinctUntilChanged().collect { i ->
                    if (i >= slots.size) fin = true else { fin = false; page = slots[i].pages.first() }
                }
            }
            LaunchedEffect(slots, s.pageAnimation) {
                allerA = { p -> scope.launch { val i = slotDe(p); if (s.pageAnimation) pager.animateScrollToPage(i) else pager.scrollToPage(i) } }
                pas = { d ->
                    scope.launch {
                        val i = (pager.currentPage + d).coerceIn(0, slots.size)
                        if (s.pageAnimation) pager.animateScrollToPage(i, animationSpec = tween(260)) else pager.scrollToPage(i)
                    }
                }
            }
            HorizontalPager(
                pager, Modifier.fillMaxSize(), reverseLayout = rtl, beyondViewportPageCount = 1,
                key = { if (it < slots.size) slots[it].let { sl -> "${sl.pages}-${sl.half}" } else "fin" },
            ) { i ->
                if (i < slots.size) SlotView(slots[i], loader, s, rtl, filtre, onTap = tap)
                else FinAlbum(b, suivant, onNext = { nav.replace(ReaderKey(it.uuid)) }, onBack = { nav.back() })
            }
        } else {
            VerticalReader(
                loader, s, depart, filtre,
                onPage = { p, f -> page = p; fin = f },
                onTap = tap,
                register = { go, step -> allerA = go; pas = step },
                footer = { FinAlbum(b, suivant, onNext = { nav.replace(ReaderKey(it.uuid)) }, onBack = { nav.back() }) },
            )
        }

        // filtre chaud (lecture du soir)
        if (s.warmth > 0f) Box(Modifier.fillMaxSize().graphicsLayer { alpha = s.warmth * 0.35f }.background(Color(0xFFFF8A00)))

        // numéro de page discret
        if (s.showPageNumber && !ui && !fin) {
            Text(
                "${page + 1} / $count", color = Color.White.copy(alpha = 0.55f), style = MaterialTheme.typography.labelMedium,
                modifier = Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = 6.dp)
                    .clip(CircleShape).background(Color.Black.copy(alpha = 0.35f)).padding(horizontal = 10.dp, vertical = 3.dp),
            )
        }

        // ----- interface (barre haute + curseur)
        AnimatedVisibility(ui, enter = fadeIn() + slideInVertically { -it / 3 }, exit = fadeOut() + slideOutVertically { -it / 3 }, modifier = Modifier.align(Alignment.TopCenter)) {
            Row(
                Modifier.fillMaxWidth().background(Brush.verticalGradient(0f to Color.Black.copy(alpha = 0.9f), 0.65f to Color.Black.copy(alpha = 0.6f), 1f to Color.Transparent))
                    .statusBarsPadding().padding(horizontal = 8.dp, vertical = 8.dp).padding(bottom = 24.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = { nav.back() }) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, stringResource(R.string.action_back), tint = Color.White) }
                Column(Modifier.weight(1f).padding(horizontal = 8.dp)) {
                    Text(b.seriesName, style = MaterialTheme.typography.titleMedium, color = Color.White, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(
                        listOfNotNull(b.displayName.takeIf { b.kind != "oneshot" }, b.title).filter { it.isNotBlank() && it != b.seriesName }.distinct().joinToString(" — "),
                        style = MaterialTheme.typography.bodySmall, color = Color.White.copy(alpha = 0.65f), maxLines = 1, overflow = TextOverflow.Ellipsis,
                    )
                }
                IconButton(onClick = { onSettings(s.copy(cropBorders = !s.cropBorders), pourSerie) }) {
                    Icon(if (s.cropBorders) Icons.Rounded.Crop else Icons.Rounded.CropFree, stringResource(R.string.reader_crop_margins), tint = if (s.cropBorders) Gold else Color.White)
                }
                IconButton(onClick = { panneau = true }) { Icon(Icons.Rounded.Tune, stringResource(R.string.reader_settings), tint = Color.White) }
            }
        }
        AnimatedVisibility(ui, enter = fadeIn() + slideInVertically { it / 3 }, exit = fadeOut() + slideOutVertically { it / 3 }, modifier = Modifier.align(Alignment.BottomCenter)) {
            BarreBas(loader, page, count, rtl, allerA)
        }
    }

    if (panneau) {
        ModalBottomSheet(onDismissRequest = { panneau = false }, containerColor = Panel) {
            ReaderSettingsPanel(s, landscape, header = {
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Gold.copy(alpha = 0.08f)).padding(horizontal = 16.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f)) {
                        Text(stringResource(R.string.reader_series_settings_title), style = MaterialTheme.typography.titleSmall)
                        Text(
                            if (pourSerie) stringResource(R.string.reader_series_settings_on, b.seriesName) else stringResource(R.string.reader_series_settings_off),
                            color = Muted, style = MaterialTheme.typography.bodySmall,
                        )
                    }
                    Switch(pourSerie, { onSettings(s, it) }, colors = SwitchDefaults.colors(checkedTrackColor = Gold, checkedThumbColor = Ink))
                }
            }) { ns -> onSettings(ns, pourSerie) }
        }
    }
}

/** État de chargement d'une page : jamais bloqué — erreurs journalisées, nouvelles tentatives, puis bouton « Réessayer ». */
private class EtatPage(val image: PageImage?, val erreur: String?, val reessayer: () -> Unit)

@Composable
private fun rememberPage(loader: PageLoader, i: Int, crop: Boolean): EtatPage {
    val res = LocalResources.current
    var essai by remember(i, crop) { mutableIntStateOf(0) }
    var erreur by remember(i, crop) { mutableStateOf<String?>(null) }
    val image by produceState(loader.cached(i, crop), loader, i, crop, essai) {
        if (value != null) return@produceState
        erreur = null
        for (tentative in 0..2) {
            try {
                value = loader.load(i, crop); return@produceState
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Throwable) {
                android.util.Log.w("NineReader", "page ${i + 1} : échec du chargement (tentative ${tentative + 1})", e)
                if (tentative < 2) kotlinx.coroutines.delay(400L * (tentative + 1) * (tentative + 1))
                else erreur = if (e is PageIllisible) res.getString(R.string.reader_image_unreadable) else e.message ?: e.javaClass.simpleName
            }
        }
    }
    return EtatPage(image, erreur) { essai++ }
}

@Composable
private fun PageEnErreur(i: Int, message: String, onRetry: () -> Unit, modifier: Modifier = Modifier) {
    Column(modifier.padding(24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(stringResource(R.string.reader_page_unreadable, i + 1), color = Color.White, style = MaterialTheme.typography.titleSmall)
        Text(message, color = Muted, style = MaterialTheme.typography.bodySmall, textAlign = androidx.compose.ui.text.style.TextAlign.Center, maxLines = 3)
        Spacer(Modifier.height(10.dp))
        Button(onClick = onRetry, colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Ink)) { Text(stringResource(R.string.action_retry)) }
    }
}

/** Affichage d'une vue paginée avec zoom (pincement, double-toucher). */
@Composable
private fun SlotView(slot: Slot, loader: PageLoader, s: ReaderSettings, rtl: Boolean, filtre: ColorFilter?, onTap: (Float, Float, Float, Float) -> Unit) {
    val etats = slot.pages.map { p -> rememberPage(loader, p, s.cropBorders) }
    val images = etats.map { it.image }
    // précharge les voisines
    LaunchedEffect(loader, slot, s.cropBorders) {
        val last = slot.pages.last(); val first = slot.pages.first()
        listOf(last + 1, last + 2, first - 1).filter { it in 0 until loader.count }.forEach {
            try { loader.load(it, s.cropBorders) } catch (e: kotlinx.coroutines.CancellationException) { throw e } catch (e: Throwable) { android.util.Log.w("NineReader", "préchargement page ${it + 1}", e) }
        }
    }
    var taille by remember { mutableStateOf(IntSize.Zero) }
    val zoom = rememberZoomableState(zoomSpec = ZoomSpec(maxZoomFactor = 6f))
    Box(
        Modifier.fillMaxSize().onSizeChanged { taille = it }
            .zoomable(
                zoom,
                onClick = { o -> onTap(o.x, o.y, taille.width.toFloat(), taille.height.toFloat()) },
                onDoubleClick = DoubleClickToZoomListener.cycle(s.doubleTapZoom),
            ),
    ) {
        if (images.any { it == null }) {
            val ko = etats.indexOfFirst { it.erreur != null }
            if (ko >= 0) PageEnErreur(slot.pages[ko], etats[ko].erreur!!, etats[ko].reessayer, Modifier.align(Alignment.Center))
            else CircularProgressIndicator(Modifier.align(Alignment.Center).size(28.dp), color = Gold.copy(alpha = 0.6f), strokeWidth = 2.dp)
            return@Box
        }
        val imgs = images.filterNotNull()
        // rectangles source (moitié de double page éventuelle), ramenés à la même hauteur
        val srcs = imgs.map { im ->
            val r = android.graphics.Rect(im.crop)
            when (slot.half) {
                1 -> r.right = r.left + r.width() / 2
                2 -> r.left = r.left + r.width() / 2
            }
            r
        }
        val ordre = if (rtl) imgs.indices.reversed() else imgs.indices
        val h = srcs.maxOf { it.height() }.toFloat()
        val largeurs = srcs.map { it.width() * h / it.height() }
        val w = largeurs.sum()
        // position de chaque image dans le contenu (mêmes arrondis que le dessin)
        val placements = remember(imgs, srcs, rtl) {
            var x = 0f
            val res = arrayOfNulls<android.graphics.RectF>(imgs.size)
            for (i in ordre) { res[i] = android.graphics.RectF(x.toInt().toFloat(), 0f, x.toInt() + largeurs[i].toInt() + 1f, h.toInt().toFloat()); x += largeurs[i] }
            res.map { it!! }
        }
        // détail haute résolution de la zone visible quand on zoome au-delà de la résolution du bitmap
        var details by remember(imgs, srcs) { mutableStateOf<List<Detail>>(emptyList()) }
        LaunchedEffect(imgs, srcs, taille) {
            snapshotFlow { zoom.transformedContentBounds }.distinctUntilChanged().collectLatest { b ->
                delay(160)   // attend que le geste se stabilise
                details = calculerDetails(loader, slot.pages, imgs, srcs, placements, b, taille, w)
            }
        }
        LaunchedEffect(w, h, s.fit) {
            zoom.contentScale = when (s.fit) {
                FitMode.SCREEN -> ContentScale.Fit
                FitMode.WIDTH -> ContentScale.FillWidth
                FitMode.HEIGHT -> ContentScale.FillHeight
            }
            zoom.contentAlignment = if (s.fit == FitMode.WIDTH) Alignment.TopCenter else Alignment.Center
            zoom.setContentLocation(ZoomableContentLocation.unscaledAndTopLeftAligned(Size(w, h)))
        }
        val d = LocalDensity.current
        Canvas(Modifier.wrapContentSize(Alignment.TopStart, unbounded = true).requiredSize(with(d) { w.toDp() }, with(d) { h.toDp() })) {
            var x = 0f
            for (i in ordre) {
                val r = srcs[i]; val lw = largeurs[i]
                drawImage(
                    imgs[i].bitmap.asImageBitmap(),
                    srcOffset = IntOffset(r.left, r.top), srcSize = IntSize(r.width(), r.height()),
                    dstOffset = IntOffset(x.toInt(), 0), dstSize = IntSize(lw.toInt() + 1, h.toInt()),
                    colorFilter = filtre, filterQuality = FilterQuality.High,
                )
                x += lw
            }
            if (details.isNotEmpty()) drawIntoCanvas { c ->
                val paint = android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG).apply { colorFilter = filtre?.asAndroidColorFilter() }
                details.forEach { d -> c.nativeCanvas.drawBitmap(d.bitmap, null, d.dst, paint) }
            }
        }
    }
}

/** Zone d'une page relue à pleine résolution, avec sa position dans le contenu. */
private class Detail(val bitmap: android.graphics.Bitmap, val dst: android.graphics.RectF)

/**
 * Décode, pour chaque image de la vue, la partie visible à la résolution de l'écran (et pas du bitmap
 * réduit) : la page reste nette à tous les niveaux de zoom, sans charger l'image entière en mémoire.
 */
private suspend fun calculerDetails(
    loader: PageLoader, pages: List<Int>, imgs: List<PageImage>, srcs: List<android.graphics.Rect>,
    placements: List<android.graphics.RectF>, b: androidx.compose.ui.geometry.Rect, vue: IntSize, w: Float,
): List<Detail> {
    if (b.isEmpty || vue.width == 0 || w <= 0f) return emptyList()
    val ecranParUnite = b.width / w                     // pixels écran par unité de contenu
    // zone visible (+10 % de marge pour les petits déplacements), en unités de contenu
    val mx = vue.width * 0.1f; val my = vue.height * 0.1f
    val vx0 = ((-mx - b.left) / ecranParUnite); val vx1 = ((vue.width + mx - b.left) / ecranParUnite)
    val vy0 = ((-my - b.top) / ecranParUnite); val vy1 = ((vue.height + my - b.top) / ecranParUnite)
    val res = ArrayList<Detail>()
    for (i in imgs.indices) {
        val im = imgs[i]; val r = srcs[i]; val pl = placements[i]
        val k = im.fullWidth.toFloat() / im.bitmap.width   // facteur bitmap → image d'origine
        val ux = r.width() / pl.width(); val uy = r.height() / pl.height()   // pixels bitmap par unité
        // pixels écran par pixel de l'image d'origine : au-delà de ~1,15 le bitmap réduit floute
        val parPixelBitmap = ecranParUnite / ux
        val besoin = parPixelBitmap / k
        if (k <= 1.01f || parPixelBitmap <= 1.15f) continue
        val x0 = maxOf(vx0, pl.left); val x1 = minOf(vx1, pl.right)
        val y0 = maxOf(vy0, pl.top); val y1 = minOf(vy1, pl.bottom)
        if (x1 <= x0 || y1 <= y0) continue
        val zone = android.graphics.Rect(
            ((r.left + (x0 - pl.left) * ux) * k).toInt().coerceAtLeast(0),
            ((r.top + (y0 - pl.top) * uy) * k).toInt().coerceAtLeast(0),
            kotlin.math.ceil((r.left + (x1 - pl.left) * ux) * k).toInt().coerceAtMost(im.fullWidth),
            kotlin.math.ceil((r.top + (y1 - pl.top) * uy) * k).toInt().coerceAtMost(im.fullHeight),
        )
        if (zone.width() < 2 || zone.height() < 2) continue
        var sample = 1
        while (besoin * sample * 2 <= 1f) sample *= 2
        if (sample >= k) continue                          // pas plus net que le bitmap déjà chargé
        val bmp = loader.region(pages[i], zone, sample) ?: continue
        // position exacte de la zone décodée (après arrondis) dans le contenu
        val dst = android.graphics.RectF(
            pl.left + (zone.left / k - r.left) / ux, pl.top + (zone.top / k - r.top) / uy,
            pl.left + (zone.right / k - r.left) / ux, pl.top + (zone.bottom / k - r.top) / uy,
        )
        res += Detail(bmp, dst)
    }
    return res
}

/** Défilement vertical continu (BD verticale, webtoon) avec zoom au pincement. */
@Composable
private fun VerticalReader(
    loader: PageLoader, s: ReaderSettings, depart: Int, filtre: ColorFilter?,
    onPage: (Int, Boolean) -> Unit,
    onTap: (Float, Float, Float, Float) -> Unit,
    register: ((Int) -> Unit, (Int) -> Unit) -> Unit,
    footer: @Composable () -> Unit,
) {
    val scope = rememberCoroutineScope()
    val list = rememberLazyListState(initialFirstVisibleItemIndex = depart)
    val scale = remember { Animatable(1f) }
    var tx by remember { mutableFloatStateOf(0f) }
    var taille by remember { mutableStateOf(IntSize.Zero) }
    val gap = if (s.mode == ReadingMode.WEBTOON) 0.dp else s.verticalGap.dp
    val landscape = LocalConfiguration.current.orientation == Configuration.ORIENTATION_LANDSCAPE
    val density = LocalDensity.current
    val dims by produceState<List<Pair<Int, Int>?>?>(null, loader) { value = runCatching { loader.allBounds() }.getOrNull() }

    LaunchedEffect(list) {
        snapshotFlow { list.firstVisibleItemIndex to (list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0) }
            .distinctUntilChanged().collect { (first, last) ->
                onPage(first.coerceIn(0, loader.count - 1), last >= loader.count && first >= loader.count - 1)
            }
    }
    LaunchedEffect(list, taille) {
        register(
            { p -> scope.launch { list.scrollToItem(p) } },
            { dir -> scope.launch { list.animateScrollBy(dir * taille.height * 0.8f / scale.value, tween(280)) } },
        )
    }
    fun clampTx(v: Float, sc: Float) = v.coerceIn(-(sc - 1) * taille.width / 2f, (sc - 1) * taille.width / 2f)

    LazyColumn(
        state = list,
        modifier = Modifier.fillMaxSize().onSizeChanged { taille = it }
            .pointerInput(Unit) {
                // pincement : zoom + déplacement ; le défilement vertical à un doigt reste natif
                awaitEachGesture {
                    awaitFirstDown(requireUnconsumed = false)
                    do {
                        val ev = awaitPointerEvent()
                        if (ev.changes.size >= 2) {
                            val z = ev.calculateZoom(); val pan = ev.calculatePan()
                            val ns = (scale.value * z).coerceIn(1f, 4f)
                            scope.launch { scale.snapTo(ns) }
                            tx = clampTx(tx + pan.x, ns)
                            list.dispatchRawDelta(-pan.y / ns)
                            ev.changes.forEach { if (it.positionChanged()) it.consume() }
                        }
                    } while (ev.changes.any { it.pressed })
                }
            }
            .pointerInput(Unit) {
                detectHorizontalDragGestures { ch, dx -> if (scale.value > 1.01f) { tx = clampTx(tx + dx, scale.value); ch.consume() } }
            }
            .pointerInput(s.tapLayout, s.doubleTapZoom, s.invertTaps) {
                detectTapGestures(
                    onTap = { o -> onTap(o.x, o.y, size.width.toFloat(), size.height.toFloat()) },
                    onDoubleTap = { o ->
                        scope.launch {
                            if (scale.value > 1.05f) { tx = 0f; scale.animateTo(1f, tween(220)) }
                            else {
                                val ns = s.doubleTapZoom.coerceAtMost(4f)
                                tx = clampTx((size.width / 2f - o.x) * (ns - 1), ns)
                                scale.animateTo(ns, tween(220))
                            }
                        }
                    },
                )
            }
            .graphicsLayer { scaleX = scale.value; scaleY = scale.value; translationX = tx },
        verticalArrangement = Arrangement.spacedBy(gap),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        items(loader.count) { i ->
            val etat = rememberPage(loader, i, s.cropBorders)
            val img = etat.image
            val ratio = img?.aspect ?: dims?.getOrNull(i)?.let { it.first.toFloat() / it.second } ?: 0.68f
            val mod = when {
                s.fit == FitMode.HEIGHT -> Modifier.height(with(density) { taille.height.toDp() }).aspectRatio(ratio, matchHeightConstraintsFirst = true)
                s.fit == FitMode.SCREEN && landscape && s.mode != ReadingMode.WEBTOON -> Modifier.fillMaxWidth(0.62f).aspectRatio(ratio)
                else -> Modifier.fillMaxWidth().aspectRatio(ratio)
            }
            Box(mod, contentAlignment = Alignment.Center) {
                val im = img
                if (im == null && etat.erreur != null) PageEnErreur(i, etat.erreur, etat.reessayer)
                else if (im == null) CircularProgressIndicator(Modifier.size(24.dp), color = Gold.copy(alpha = 0.5f), strokeWidth = 2.dp)
                else Canvas(Modifier.fillMaxSize()) {
                    drawImage(
                        im.bitmap.asImageBitmap(),
                        srcOffset = IntOffset(im.crop.left, im.crop.top), srcSize = IntSize(im.crop.width(), im.crop.height()),
                        dstSize = IntSize(size.width.toInt(), size.height.toInt()),
                        colorFilter = filtre, filterQuality = FilterQuality.High,
                    )
                }
            }
            LaunchedEffect(loader, i, s.cropBorders) {
                (i + 1..i + 3).filter { it < loader.count }.forEach {
                    try { loader.load(it, s.cropBorders) } catch (e: kotlinx.coroutines.CancellationException) { throw e } catch (e: Throwable) { android.util.Log.w("NineReader", "préchargement page ${it + 1}", e) }
                }
            }
        }
        item { Box(Modifier.fillMaxWidth().height(with(density) { taille.height.toDp() })) { footer() } }
    }
}

/** Curseur de pages avec aperçu de la page visée. */
@Composable
private fun BarreBas(loader: PageLoader, page: Int, count: Int, rtl: Boolean, allerA: ((Int) -> Unit)?) {
    var glisse by remember { mutableStateOf<Float?>(null) }
    val cible = glisse?.let { (if (rtl) count - 1 - it.toInt() else it.toInt()).coerceIn(0, count - 1) }
    Column(
        Modifier.fillMaxWidth().background(Brush.verticalGradient(0f to Color.Transparent, 0.35f to Color.Black.copy(alpha = 0.6f), 1f to Color.Black.copy(alpha = 0.92f)))
            .navigationBarsPadding().padding(start = 24.dp, end = 24.dp, top = 40.dp, bottom = 12.dp),
    ) {
        if (cible != null) {
            BoxWithConstraints(Modifier.fillMaxWidth().height(190.dp)) {
                val frac = if (count > 1) (glisse!! / (count - 1)) else 0f
                val thumb by produceState<android.graphics.Bitmap?>(null, loader, cible) { value = runCatching { loader.thumb(cible) }.getOrNull() }
                val course = maxWidth - 130.dp
                Column(Modifier.offset(x = course * frac).width(130.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.width(120.dp).height(160.dp).clip(RoundedCornerShape(10.dp)).background(Panel), contentAlignment = Alignment.Center) {
                        thumb?.let { Image(it.asImageBitmap(), null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize()) }
                    }
                    Spacer(Modifier.height(6.dp))
                    Text("${cible + 1}", color = Color.White, style = MaterialTheme.typography.titleSmall)
                }
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("${page + 1}", color = Color.White, style = MaterialTheme.typography.labelLarge, modifier = Modifier.widthIn(min = 32.dp))
            val pos = if (rtl) (count - 1 - page).toFloat() else page.toFloat()
            Slider(
                value = glisse ?: pos,
                onValueChange = { glisse = it },
                onValueChangeFinished = { cible?.let { allerA?.invoke(it) }; glisse = null },
                valueRange = 0f..(count - 1).coerceAtLeast(1).toFloat(),
                modifier = Modifier.weight(1f).padding(horizontal = 12.dp),
                colors = SliderDefaults.colors(thumbColor = Gold, activeTrackColor = Gold, inactiveTrackColor = Color.White.copy(alpha = 0.2f)),
            )
            Text("$count", color = Color.White.copy(alpha = 0.6f), style = MaterialTheme.typography.labelLarge)
        }
    }
}

/** Carte de fin d'album : la suite de la série, ou retour. */
@Composable
private fun FinAlbum(b: BookRow, suivant: BookRow?, onNext: (BookRow) -> Unit, onBack: () -> Unit) {
    Box(Modifier.fillMaxSize().background(Ink), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.padding(32.dp)) {
            Text(stringResource(R.string.reader_end_of_book).uppercase(), style = Eyebrow)
            Spacer(Modifier.height(8.dp))
            Text(b.seriesName + if (b.kind != "oneshot") " — ${b.displayName}" else "", style = MaterialTheme.typography.headlineSmall, color = Color.White)
            Spacer(Modifier.height(32.dp))
            if (suivant != null) {
                Text(stringResource(R.string.reader_up_next), color = Muted, style = MaterialTheme.typography.labelLarge)
                Spacer(Modifier.height(12.dp))
                Cover(suivant.uuid, suivant.coverRev, suivant.color, Modifier.width(150.dp).aspectRatio(2f / 3f), RoundedCornerShape(12.dp))
                Spacer(Modifier.height(12.dp))
                Text(listOfNotNull(suivant.displayName, suivant.cleanTitle?.takeIf { suivant.kind != "oneshot" }).joinToString(" — "), color = Color.White, style = MaterialTheme.typography.titleMedium)
                if (!suivant.downloaded) Text(stringResource(R.string.reader_streaming), color = Muted, style = MaterialTheme.typography.bodySmall)
                Spacer(Modifier.height(18.dp))
                Button(onClick = { onNext(suivant) }, colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Ink), contentPadding = PaddingValues(horizontal = 26.dp, vertical = 14.dp)) {
                    Icon(Icons.Rounded.SkipNext, null); Spacer(Modifier.width(8.dp)); Text(stringResource(R.string.reader_read_next))
                }
                Spacer(Modifier.height(8.dp))
            }
            TextButton(onClick = onBack) { Text(stringResource(R.string.action_back), color = Color.White.copy(alpha = 0.8f)) }
        }
    }
}
