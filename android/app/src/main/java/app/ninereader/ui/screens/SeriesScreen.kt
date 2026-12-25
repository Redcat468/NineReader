package app.ninereader.ui.screens

import app.ninereader.R
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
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
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.CloudDownload
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.DoneAll
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.MoreVert
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.RemoveDone
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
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
import app.ninereader.NineApp
import app.ninereader.data.BookRow
import app.ninereader.ui.BookKey
import app.ninereader.ui.LocalNav
import app.ninereader.ui.ReaderKey
import app.ninereader.ui.components.BookCard
import app.ninereader.ui.components.Cover
import app.ninereader.ui.components.humanSize
import app.ninereader.ui.components.fullBleed
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import app.ninereader.ui.theme.NineTheme
import app.ninereader.ui.theme.parseHex
import kotlinx.coroutines.launch

fun List<BookRow>.trie() = sortedWith(compareBy({ it.sortKey.first }, { it.sortKey.second }, { it.sortKey.third }))

/** Album à ouvrir quand on appuie sur « Lire » : celui en cours, sinon le premier non lu. */
fun List<BookRow>.prochain(): BookRow? =
    filter { it.page != null && it.page > 0 && !it.isRead }.maxByOrNull { it.progressUpdated ?: 0.0 }
        ?: firstOrNull { !it.isRead } ?: firstOrNull()

@Composable
fun SeriesScreen(uuid: String) {
    val lib = NineApp.graph.library
    val nav = LocalNav.current
    val scope = rememberCoroutineScope()
    val serie by lib.dao.seriesEntity(uuid).collectAsState(null)
    val livresBruts by lib.dao.booksOfSeries(uuid).collectAsState(emptyList())
    val livres = remember(livresBruts) { livresBruts.trie() }
    val arret by lib.dao.stopFlow(uuid).collectAsState(null)
    // série dans « Reprendre la lecture » : un album entamé, lu après le dernier « arrêter de lire »
    val enCoursDeLecture = livres.any { (it.page ?: 0) > 0 && !it.isRead && (it.progressUpdated ?: 0.0) > (arret?.at ?: 0.0) }
    val tete = livres.firstOrNull { it.kind == "tome" && it.number == 1.0 } ?: livres.firstOrNull()
    val wide = LocalConfiguration.current.screenWidthDp >= 600
    var resumeOuvert by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }

    NineTheme(seed = parseHex(tete?.color)) {
        val cs = MaterialTheme.colorScheme
        LazyVerticalGrid(
            columns = GridCells.Adaptive(if (wide) 150.dp else 120.dp),
            modifier = Modifier.fillMaxSize().background(Ink),
            contentPadding = PaddingValues(start = 28.dp, end = 28.dp, bottom = 48.dp),
            horizontalArrangement = Arrangement.spacedBy(18.dp),
            verticalArrangement = Arrangement.spacedBy(24.dp),
        ) {
            item(span = { GridItemSpan(maxLineSpan) }, key = "head") {
                Box(Modifier.fullBleed(28.dp)) {
                    if (tete != null) {
                        Cover(tete.uuid, tete.coverRev, tete.color, Modifier.matchParentSize().blur(60.dp).graphicsLayer { alpha = 0.55f; scaleX = 1.3f; scaleY = 1.3f }, RoundedCornerShape(0.dp))
                    }
                    Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Ink.copy(alpha = 0.2f), 1f to Ink)))
                    Column(Modifier.statusBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            IconButton(onClick = { nav.back() }) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, stringResource(R.string.action_back)) }
                            Spacer(Modifier.weight(1f))
                            Box {
                                IconButton(onClick = { menu = true }) { Icon(Icons.Rounded.MoreVert, null) }
                                DropdownMenu(menu, { menu = false }) {
                                    if (enCoursDeLecture) DropdownMenuItem(text = { Text(stringResource(R.string.series_stop_reading)) }, leadingIcon = { Icon(Icons.Rounded.Close, null) }, onClick = {
                                        menu = false; scope.launch { lib.stopReading(uuid) }
                                    })
                                    DropdownMenuItem(text = { Text(stringResource(R.string.series_mark_all_read)) }, leadingIcon = { Icon(Icons.Rounded.DoneAll, null) }, onClick = {
                                        menu = false; scope.launch { livres.forEach { lib.saveProgress(it.uuid, (it.pages - 1).coerceAtLeast(0), it.pages, true) }; lib.pushProgressSoon() }
                                    })
                                    DropdownMenuItem(text = { Text(stringResource(R.string.series_mark_all_unread)) }, leadingIcon = { Icon(Icons.Rounded.RemoveDone, null) }, onClick = {
                                        menu = false; scope.launch { livres.forEach { lib.resetProgress(it.uuid, it.pages) }; lib.pushProgressSoon() }
                                    })
                                    if (livres.any { it.dlState != null }) DropdownMenuItem(text = { Text(stringResource(R.string.series_remove_from_device)) }, leadingIcon = { Icon(Icons.Rounded.DeleteOutline, null) }, onClick = {
                                        menu = false; scope.launch { lib.deleteLocal(livres.filter { it.pinned != true }.map { it.uuid }) }
                                    })
                                }
                            }
                        }
                        Row(Modifier.padding(start = 8.dp, end = 8.dp, top = 8.dp, bottom = 12.dp), verticalAlignment = Alignment.Bottom) {
                            if (tete != null) Cover(tete.uuid, tete.coverRev, tete.color, Modifier.width(if (wide) 200.dp else 120.dp).aspectRatio(2f / 3f).graphicsLayer { shadowElevation = 30f; shape = RoundedCornerShape(14.dp); clip = true }, RoundedCornerShape(14.dp))
                            Spacer(Modifier.width(24.dp))
                            Column(Modifier.weight(1f)) {
                                val annees = livres.mapNotNull { it.year }.let { if (it.isEmpty()) null else if (it.min() == it.max()) "${it.min()}" else "${it.min()} – ${it.max()}" }
                                Text(listOfNotNull(stringResource(R.string.series_eyebrow).uppercase(), annees).joinToString(" · "), style = Eyebrow.copy(color = cs.primary))
                                Spacer(Modifier.height(6.dp))
                                Text(serie?.name ?: tete?.seriesName ?: "", style = if (wide) MaterialTheme.typography.displayMedium else MaterialTheme.typography.headlineLarge, maxLines = 3, overflow = TextOverflow.Ellipsis)
                                val auteurs = livres.flatMap { listOfNotNull(it.writer, it.penciller) }.flatMap { it.split(",") }.map(String::trim).distinct().take(4)
                                if (auteurs.isNotEmpty()) Text(auteurs.joinToString(", "), color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(top = 6.dp))
                                val lus = livres.count { it.isRead }; val dl = livres.filter { it.downloaded }
                                Text(
                                    buildList {
                                        add(pluralStringResource(R.plurals.books_count, livres.size, livres.size))
                                        if (lus > 0) add(pluralStringResource(R.plurals.series_read_count, lus, lus))
                                        if (dl.isNotEmpty()) add(stringResource(R.string.series_on_device, dl.size, humanSize(dl.sumOf { it.size })))
                                    }.joinToString(" · "),
                                    color = Muted, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 6.dp),
                                )
                                Spacer(Modifier.height(16.dp))
                                FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                    val p = livres.prochain()
                                    if (p != null) Button(onClick = { nav.open(ReaderKey(p.uuid)) }, colors = ButtonDefaults.buttonColors(containerColor = cs.primary, contentColor = cs.onPrimary)) {
                                        Icon(Icons.Rounded.PlayArrow, null); Spacer(Modifier.width(6.dp))
                                        Text(if (p.page != null && p.page > 0 && !p.isRead) stringResource(R.string.action_continue_book, p.displayName) else if (livres.size > 1) stringResource(R.string.action_read_book, p.displayName) else stringResource(R.string.action_read), maxLines = 1)
                                    }
                                    val manquants = livres.filter { it.dlState == null }
                                    if (manquants.isNotEmpty()) FilledTonalButton(onClick = { scope.launch { lib.enqueue(manquants.map { it.uuid }) } }) {
                                        Icon(Icons.Rounded.CloudDownload, null, Modifier.size(18.dp)); Spacer(Modifier.width(8.dp))
                                        Text(if (manquants.size == livres.size) stringResource(R.string.download_all, humanSize(manquants.sumOf { it.size })) else stringResource(R.string.download_rest, manquants.size))
                                    }
                                }
                            }
                        }
                        val resume = serie?.summary?.takeIf { it.isNotBlank() } ?: tete?.summary
                        if (!resume.isNullOrBlank()) {
                            Text(
                                resume, color = Color.White.copy(alpha = 0.72f), style = MaterialTheme.typography.bodyMedium,
                                maxLines = if (resumeOuvert) Int.MAX_VALUE else 3, overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.padding(horizontal = 8.dp).animateContentSize().clip(RoundedCornerShape(8.dp)).clickable { resumeOuvert = !resumeOuvert },
                            )
                        }
                    }
                }
            }
            items(livres, key = { it.uuid }) { b ->
                BookCard(b, Modifier.padding(horizontal = 0.dp), onLongClick = { nav.open(BookKey(b.uuid)) }) { nav.open(BookKey(b.uuid)) }
            }
        }
    }
}
