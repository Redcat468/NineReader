package app.ninereader.ui.screens

import app.ninereader.R
import androidx.compose.ui.res.stringResource
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material.icons.rounded.Close
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.runtime.mutableStateOf
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Sync
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.ninereader.NineApp
import app.ninereader.data.BookRow
import app.ninereader.ui.BookKey
import app.ninereader.ui.LibraryKey
import app.ninereader.ui.LocalNav
import app.ninereader.ui.ReaderKey
import app.ninereader.ui.SeriesKey
import app.ninereader.ui.components.BookCard
import app.ninereader.ui.components.Cover
import app.ninereader.ui.components.ProgressLine
import app.ninereader.ui.components.SectionTitle
import app.ninereader.ui.components.SeriesCard
import app.ninereader.ui.components.relativeTime
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.absoluteValue

@Composable
fun HomeScreen() {
    val lib = NineApp.graph.library
    val nav = LocalNav.current
    val scope = rememberCoroutineScope()
    val enCours by lib.dao.continueFlow().collectAsState(emptyList())
    val recents by lib.dao.recentFlow(24).collectAsState(emptyList())
    val series by lib.dao.seriesFlow().collectAsState(null)
    val syncing by lib.syncing.collectAsStateWithLifecycle()
    val wide = LocalConfiguration.current.screenWidthDp >= 600
    val cardW = if (wide) 150.dp else 118.dp

    val vedettes = remember(enCours, recents) { (enCours.take(3) + recents).distinctBy { it.seriesUuid }.take(6) }

    PullToRefreshBox(isRefreshing = syncing, onRefresh = { scope.launch { lib.sync() } }) {
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 40.dp)) {
            item(key = "hero") {
                if (vedettes.isNotEmpty()) Hero(vedettes, wide)
                else if (series?.isEmpty() == true) Vide(syncing)
                else Spacer(Modifier.statusBarsPadding().height(80.dp))
            }
            if (enCours.isNotEmpty()) {
                item(key = "t-encours") { SectionTitle(stringResource(R.string.home_continue_reading), Modifier.padding(start = 28.dp, end = 28.dp, top = 28.dp, bottom = 14.dp)) }
                item(key = "encours") {
                    LazyRow(contentPadding = PaddingValues(horizontal = 28.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                        items(enCours, key = { it.uuid }) { b -> ResumeCard(b, if (wide) 300.dp else 250.dp, onStop = { scope.launch { lib.stopReading(b.seriesUuid) } }) { nav.open(ReaderKey(b.uuid)) } }
                    }
                }
            }
            if (recents.isNotEmpty()) {
                item(key = "t-recents") { SectionTitle(stringResource(R.string.home_recently_added), Modifier.padding(start = 28.dp, end = 28.dp, top = 32.dp, bottom = 14.dp)) }
                item(key = "recents") {
                    LazyRow(contentPadding = PaddingValues(horizontal = 28.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                        items(recents, key = { it.uuid }) { b -> BookCard(b, Modifier.width(cardW), showSeries = true) { nav.open(BookKey(b.uuid)) } }
                    }
                }
            }
            val ser = series.orEmpty()
            if (ser.isNotEmpty()) {
                item(key = "t-series") {
                    SectionTitle(stringResource(R.string.home_series), Modifier.padding(start = 28.dp, end = 20.dp, top = 32.dp, bottom = 14.dp)) {
                        IconButton(onClick = { nav.root(LibraryKey(search = true)) }) { Icon(Icons.Rounded.Search, stringResource(R.string.action_search), tint = Muted) }
                    }
                }
                item(key = "series") {
                    LazyRow(contentPadding = PaddingValues(horizontal = 28.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                        items(ser.sortedByDescending { it.added }, key = { it.uuid }) { s -> SeriesCard(s, Modifier.width(cardW)) { nav.open(SeriesKey(s.uuid)) } }
                    }
                }
                val horsLigne = ser.filter { it.downloadedCount > 0 }
                if (horsLigne.isNotEmpty()) {
                    item(key = "t-offline") { SectionTitle(stringResource(R.string.home_available_offline), Modifier.padding(start = 28.dp, end = 28.dp, top = 32.dp, bottom = 14.dp)) }
                    item(key = "offline") {
                        LazyRow(contentPadding = PaddingValues(horizontal = 28.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                            items(horsLigne, key = { "o" + it.uuid }) { s -> SeriesCard(s, Modifier.width(cardW)) { nav.open(SeriesKey(s.uuid)) } }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Hero(items: List<BookRow>, wide: Boolean) {
    val nav = LocalNav.current
    val pager = rememberPagerState { items.size }
    LaunchedEffect(pager, items.size) {
        while (items.size > 1) { delay(7000); pager.animateScrollToPage((pager.currentPage + 1) % items.size) }
    }
    val h = if (wide) 460.dp else 520.dp
    Box(Modifier.fillMaxWidth().height(h)) {
        HorizontalPager(pager, Modifier.fillMaxSize(), key = { items[it].uuid }) { i ->
            val b = items[i]
            val off = ((pager.currentPage - i) + pager.currentPageOffsetFraction).absoluteValue
            Box(Modifier.fillMaxSize().graphicsLayer { alpha = 1f - off.coerceIn(0f, 1f) * 0.6f }) {
                Cover(b.uuid, b.coverRev, b.color, Modifier.fillMaxSize().blur(46.dp).graphicsLayer { alpha = 0.75f; scaleX = 1.2f; scaleY = 1.2f }, RoundedCornerShape(0.dp))
                Box(Modifier.fillMaxSize().background(Brush.verticalGradient(0f to Ink.copy(alpha = 0.25f), 0.6f to Ink.copy(alpha = 0.55f), 1f to Ink)))
                Box(Modifier.fillMaxSize().background(Brush.horizontalGradient(0f to Ink.copy(alpha = 0.85f), 0.6f to Color.Transparent)))
                Row(
                    Modifier.fillMaxSize().statusBarsPadding().padding(start = 28.dp, end = 28.dp, top = 24.dp, bottom = 28.dp),
                    verticalAlignment = Alignment.Bottom,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Column(Modifier.weight(1f).padding(end = 24.dp)) {
                        Text(stringResource(if (b.page != null && b.page > 0 && !b.isRead) R.string.home_hero_reading else R.string.home_hero_discover).uppercase(), style = Eyebrow)
                        Spacer(Modifier.height(8.dp))
                        Text(b.seriesName, style = if (wide) MaterialTheme.typography.displayMedium else MaterialTheme.typography.displaySmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        Spacer(Modifier.height(6.dp))
                        Text(listOfNotNull(b.displayName.takeIf { b.kind != "oneshot" }, b.cleanTitle?.takeIf { b.kind != "oneshot" }, b.year?.toString()).filter { it.isNotBlank() }.distinct().joinToString(" · "), color = Color.White.copy(alpha = 0.75f), style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (!b.summary.isNullOrBlank() && wide) {
                            Spacer(Modifier.height(12.dp))
                            Text(b.summary, color = Color.White.copy(alpha = 0.6f), style = MaterialTheme.typography.bodyMedium, maxLines = 3, overflow = TextOverflow.Ellipsis, modifier = Modifier.fillMaxWidth(0.8f))
                        }
                        Spacer(Modifier.height(20.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                            Button(onClick = { nav.open(ReaderKey(b.uuid)) }, colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Ink), contentPadding = PaddingValues(horizontal = 22.dp, vertical = 12.dp)) {
                                Icon(Icons.Rounded.PlayArrow, null); Spacer(Modifier.width(6.dp))
                                Text(if (b.page != null && b.page > 0 && !b.isRead) stringResource(R.string.action_continue_page, b.page + 1) else stringResource(R.string.action_read))
                            }
                            Button(onClick = { nav.open(SeriesKey(b.seriesUuid)) }, colors = ButtonDefaults.buttonColors(containerColor = Color.White.copy(alpha = 0.1f), contentColor = Color.White), contentPadding = PaddingValues(horizontal = 20.dp, vertical = 12.dp)) { Text(stringResource(R.string.home_the_series)) }
                        }
                    }
                    Cover(b.uuid, b.coverRev, b.color, Modifier.width(if (wide) 230.dp else 130.dp).aspectRatio(2f / 3f).graphicsLayer { shadowElevation = 40f; shape = RoundedCornerShape(14.dp); clip = true }, RoundedCornerShape(14.dp))
                }
            }
        }
        if (items.size > 1) Row(Modifier.align(Alignment.BottomCenter).padding(bottom = 8.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            repeat(items.size) { i ->
                val w by animateFloatAsState(if (i == pager.currentPage) 22f else 6f, label = "dot")
                Box(Modifier.height(6.dp).width(w.dp).clip(CircleShape).background(if (i == pager.currentPage) Gold else Color.White.copy(alpha = 0.3f)))
            }
        }
    }
}

@Composable
@OptIn(ExperimentalFoundationApi::class)
private fun ResumeCard(b: BookRow, width: androidx.compose.ui.unit.Dp, onStop: () -> Unit, onClick: () -> Unit) {
    // appui long : « Arrêter de lire » (la série quitte cette liste, la progression est gardée)
    var menu by remember { mutableStateOf(false) }
    val haptic = LocalHapticFeedback.current
    Box {
    Row(
        Modifier.width(width).clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.05f))
            .combinedClickable(onClick = onClick, onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu = true }).padding(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box {
            Cover(b.uuid, b.coverRev, b.color, Modifier.width(62.dp).aspectRatio(2f / 3f), RoundedCornerShape(8.dp))
            Box(Modifier.align(Alignment.Center).size(30.dp).clip(CircleShape).background(Ink.copy(alpha = 0.6f)), contentAlignment = Alignment.Center) {
                Icon(Icons.Rounded.PlayArrow, null, tint = Color.White, modifier = Modifier.size(18.dp))
            }
        }
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(b.seriesName, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(b.displayName, style = MaterialTheme.typography.bodySmall, color = Muted, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Spacer(Modifier.height(10.dp))
            ProgressLine(b.progressFraction, Modifier.fillMaxWidth())
            Spacer(Modifier.height(6.dp))
            Text(stringResource(R.string.page_of, (b.page ?: 0) + 1, b.pages) + " · " + relativeTime(b.progressUpdated), style = MaterialTheme.typography.labelSmall.copy(letterSpacing = MaterialTheme.typography.bodySmall.letterSpacing), color = Muted)
        }
    }
    DropdownMenu(menu, { menu = false }) {
        DropdownMenuItem(text = { Text(stringResource(R.string.home_stop_reading, b.seriesName)) }, leadingIcon = { Icon(Icons.Rounded.Close, null) }, onClick = { menu = false; onStop() })
    }
    }
}

@Composable
private fun Vide(syncing: Boolean) {
    Column(Modifier.fillMaxWidth().statusBarsPadding().padding(top = 120.dp, start = 32.dp, end = 32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        if (syncing) { CircularProgressIndicator(color = Gold); Spacer(Modifier.height(16.dp)); Text(stringResource(R.string.home_syncing_library), color = Muted) }
        else {
            Icon(Icons.Rounded.Sync, null, tint = Muted, modifier = Modifier.size(40.dp))
            Spacer(Modifier.height(12.dp))
            Text(stringResource(R.string.home_empty_title), style = MaterialTheme.typography.titleLarge)
            Text(stringResource(R.string.home_empty_body), color = Muted)
        }
    }
}
