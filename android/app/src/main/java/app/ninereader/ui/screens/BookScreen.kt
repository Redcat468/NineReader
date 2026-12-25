package app.ninereader.ui.screens

import app.ninereader.R
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudDownload
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.Done
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.PushPin
import androidx.compose.material.icons.rounded.Replay
import androidx.compose.material.icons.outlined.PushPin
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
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
import app.ninereader.NineApp
import app.ninereader.data.BookRow
import app.ninereader.data.DlState
import app.ninereader.ui.BookKey
import app.ninereader.ui.LocalNav
import app.ninereader.ui.ReaderKey
import app.ninereader.ui.SeriesKey
import app.ninereader.ui.components.BookCard
import app.ninereader.ui.components.Cover
import app.ninereader.ui.components.ProgressLine
import app.ninereader.ui.components.humanSize
import app.ninereader.ui.components.relativeTime
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import app.ninereader.ui.theme.NineTheme
import app.ninereader.ui.theme.parseHex
import kotlinx.coroutines.launch

@Composable
fun BookScreen(uuid: String) {
    val lib = NineApp.graph.library
    val nav = LocalNav.current
    val scope = rememberCoroutineScope()
    val b by lib.dao.bookFlow(uuid).collectAsState(null)
    val livre = b ?: return Box(Modifier.fillMaxSize().background(Ink))
    val freres by remember(livre.seriesUuid) { lib.dao.booksOfSeries(livre.seriesUuid) }.collectAsState(emptyList())
    val serie = remember(freres) { freres.trie() }
    val wide = LocalConfiguration.current.screenWidthDp >= 600

    NineTheme(seed = parseHex(livre.color)) {
        val cs = MaterialTheme.colorScheme
        Box(Modifier.fillMaxSize().background(Ink)) {
            Cover(livre.uuid, livre.coverRev, livre.color, Modifier.fillMaxWidth().height(520.dp).blur(70.dp).graphicsLayer { alpha = 0.5f; scaleX = 1.4f; scaleY = 1.4f }, RoundedCornerShape(0.dp))
            Box(Modifier.fillMaxWidth().height(520.dp).background(Brush.verticalGradient(0f to Ink.copy(alpha = 0.1f), 1f to Ink)))
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).statusBarsPadding().padding(bottom = 48.dp)) {
                IconButton(onClick = { nav.back() }, modifier = Modifier.padding(start = 12.dp, top = 4.dp)) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, stringResource(R.string.action_back)) }
                val contenu: @Composable () -> Unit = {
                    Column(Modifier.padding(horizontal = 28.dp)) {
                        Text(
                            livre.seriesName.uppercase(), style = Eyebrow.copy(color = cs.primary),
                            modifier = Modifier.clip(RoundedCornerShape(6.dp)).clickable { nav.open(SeriesKey(livre.seriesUuid)) }.padding(vertical = 2.dp),
                        )
                        Spacer(Modifier.height(6.dp))
                        Text(if (livre.kind == "oneshot") livre.displayName else listOfNotNull(livre.displayName, livre.cleanTitle).filter { it.isNotBlank() }.joinToString(" — "), style = if (wide) MaterialTheme.typography.displaySmall else MaterialTheme.typography.headlineMedium)
                        Spacer(Modifier.height(10.dp))
                        Text(
                            listOfNotNull(livre.year?.toString(), livre.publisher, pluralStringResource(R.plurals.pages_count, livre.pages, livre.pages), humanSize(livre.size), livre.lang?.uppercase()).joinToString(" · "),
                            color = Muted, style = MaterialTheme.typography.bodyMedium,
                        )
                        if (livre.page != null && livre.page > 0) {
                            Spacer(Modifier.height(14.dp))
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                ProgressLine(if (livre.isRead) 1f else livre.progressFraction, Modifier.width(180.dp), 4.dp)
                                Spacer(Modifier.width(12.dp))
                                Text(if (livre.isRead) stringResource(R.string.book_read_ago, relativeTime(livre.progressUpdated)) else stringResource(R.string.page_of, livre.page + 1, livre.pages) + " · " + relativeTime(livre.progressUpdated), color = Muted, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                        Spacer(Modifier.height(20.dp))
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            val enCours = livre.page != null && livre.page > 0 && !livre.isRead
                            Button(onClick = { nav.open(ReaderKey(livre.uuid)) }, colors = ButtonDefaults.buttonColors(containerColor = cs.primary, contentColor = cs.onPrimary), contentPadding = PaddingValues(horizontal = 24.dp, vertical = 12.dp)) {
                                Icon(Icons.Rounded.PlayArrow, null); Spacer(Modifier.width(6.dp)); Text(stringResource(if (enCours) R.string.action_continue else if (livre.isRead) R.string.action_read_again else R.string.action_read))
                            }
                            Telechargement(livre)
                            if (livre.isRead || (livre.page ?: 0) > 0) {
                                OutlinedButton(onClick = { scope.launch { lib.resetProgress(livre.uuid, livre.pages); lib.pushProgressSoon() } }) {
                                    Icon(Icons.Rounded.Replay, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text(stringResource(R.string.action_mark_unread))
                                }
                            }
                            if (!livre.isRead) OutlinedButton(onClick = { scope.launch { lib.saveProgress(livre.uuid, (livre.pages - 1).coerceAtLeast(0), livre.pages, true); lib.pushProgressSoon() } }) {
                                Icon(Icons.Rounded.Done, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text(stringResource(R.string.action_mark_read))
                            }
                        }
                        if (!livre.summary.isNullOrBlank()) {
                            Spacer(Modifier.height(24.dp))
                            Text(livre.summary, style = MaterialTheme.typography.bodyLarge, color = Color.White.copy(alpha = 0.8f))
                        }
                        Spacer(Modifier.height(20.dp))
                        Credits(livre)
                    }
                }
                if (wide) {
                    Row(Modifier.padding(start = 28.dp, top = 8.dp)) {
                        Cover(livre.uuid, livre.coverRev, livre.color, Modifier.width(260.dp).aspectRatio(2f / 3f).graphicsLayer { shadowElevation = 50f; shape = RoundedCornerShape(16.dp); clip = true }, RoundedCornerShape(16.dp))
                        Box(Modifier.weight(1f)) { contenu() }
                    }
                } else {
                    Cover(livre.uuid, livre.coverRev, livre.color, Modifier.align(Alignment.CenterHorizontally).width(200.dp).aspectRatio(2f / 3f).graphicsLayer { shadowElevation = 50f; shape = RoundedCornerShape(16.dp); clip = true }, RoundedCornerShape(16.dp))
                    Spacer(Modifier.height(24.dp))
                    contenu()
                }
                if (serie.size > 1) {
                    Text(stringResource(R.string.book_in_series), style = MaterialTheme.typography.titleLarge, modifier = Modifier.padding(start = 28.dp, top = 36.dp, bottom = 14.dp))
                    LazyRow(contentPadding = PaddingValues(horizontal = 28.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                        items(serie, key = { it.uuid }) { x ->
                            BookCard(x, Modifier.width(120.dp).graphicsLayer { alpha = if (x.uuid == livre.uuid) 0.45f else 1f }) { if (x.uuid != livre.uuid) nav.replace(BookKey(x.uuid)) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Telechargement(livre: BookRow) {
    val lib = NineApp.graph.library
    val scope = rememberCoroutineScope()
    when (livre.dlState) {
        null, DlState.FAILED -> FilledTonalButton(onClick = { scope.launch { lib.enqueue(listOf(livre.uuid)) } }) {
            Icon(Icons.Rounded.CloudDownload, null, Modifier.size(18.dp)); Spacer(Modifier.width(8.dp))
            Text(if (livre.dlState == DlState.FAILED) stringResource(R.string.download_retry) else stringResource(R.string.download_with_size, humanSize(livre.size)))
        }
        DlState.QUEUED, DlState.RUNNING, DlState.PAUSED -> FilledTonalButton(onClick = { scope.launch { lib.cancelDownload(livre.uuid) } }) {
            val f = if ((livre.dlTotal ?: 0) > 0) (livre.dlBytes ?: 0).toFloat() / livre.dlTotal!! else 0f
            Box(Modifier.size(18.dp), contentAlignment = Alignment.Center) {
                androidx.compose.material3.CircularProgressIndicator(progress = { f }, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
            }
            Spacer(Modifier.width(8.dp))
            Text(if (livre.dlState == DlState.QUEUED) stringResource(R.string.download_queued) else stringResource(R.string.percent, (f * 100).toInt()))
            Spacer(Modifier.width(6.dp)); Icon(Icons.Rounded.Close, stringResource(R.string.action_cancel), Modifier.size(16.dp))
        }
        DlState.DONE -> {
            FilledTonalButton(onClick = { scope.launch { lib.setPinned(livre.uuid, livre.pinned != true) } }) {
                Icon(if (livre.pinned == true) Icons.Rounded.PushPin else Icons.Outlined.PushPin, null, Modifier.size(18.dp)); Spacer(Modifier.width(8.dp))
                Text(stringResource(if (livre.pinned == true) R.string.book_pinned else R.string.tab_on_device))
            }
            OutlinedButton(onClick = { scope.launch { lib.cancelDownload(livre.uuid) } }) {
                Icon(Icons.Rounded.DeleteOutline, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text(stringResource(R.string.action_remove))
            }
        }
    }
}

@Composable
private fun Credits(b: BookRow) {
    val lignes = listOfNotNull(
        b.writer?.let { stringResource(R.string.credit_writer) to it }, b.penciller?.let { stringResource(R.string.credit_artist) to it }, b.colorist?.let { stringResource(R.string.credit_colors) to it },
        b.publisher?.let { stringResource(R.string.credit_publisher) to it }, b.genre?.let { stringResource(R.string.credit_genre) to it },
    )
    if (lignes.isEmpty()) return
    Column(Modifier.clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.04f)).padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        lignes.forEach { (k, v) ->
            Row {
                Text(k, color = Muted, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.width(110.dp))
                Text(v, style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}
