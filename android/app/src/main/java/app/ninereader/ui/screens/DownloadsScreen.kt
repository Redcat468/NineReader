package app.ninereader.ui.screens

import app.ninereader.R
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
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
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.ErrorOutline
import androidx.compose.material.icons.rounded.PushPin
import androidx.compose.material.icons.rounded.RadioButtonUnchecked
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Tune
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.ninereader.NineApp
import app.ninereader.data.BookRow
import app.ninereader.data.DlState
import app.ninereader.data.StorageRules
import app.ninereader.ui.BookKey
import app.ninereader.ui.LocalNav
import app.ninereader.ui.components.Cover
import app.ninereader.ui.components.humanSize
import app.ninereader.ui.theme.Bad
import app.ninereader.ui.theme.Display
import app.ninereader.ui.theme.Eyebrow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import app.ninereader.ui.theme.Panel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DownloadsScreen() {
    val lib = NineApp.graph.library
    val nav = LocalNav.current
    val scope = rememberCoroutineScope()
    val rows by lib.dao.downloadsFlow().collectAsState(emptyList())
    val rules by lib.settings.rules.collectAsState(StorageRules())
    var stats by remember { mutableStateOf(lib.storageStats()) }
    LaunchedEffect(rows) { stats = lib.storageStats() }
    val selection = remember { mutableStateListOf<String>() }
    var reglages by remember { mutableStateOf(false) }

    val file = rows.filter { it.dlState != DlState.DONE }
    val faits = rows.filter { it.dlState == DlState.DONE }
    val parSerie = faits.groupBy { it.seriesUuid to it.seriesName }.entries.sortedBy { it.key.second.lowercase() }

    Box(Modifier.fillMaxSize()) {
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 28.dp, end = 28.dp, bottom = 120.dp)) {
            item(key = "head") {
                Row(Modifier.statusBarsPadding().padding(top = 24.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.tab_on_device), style = MaterialTheme.typography.displaySmall, modifier = Modifier.weight(1f))
                    IconButton(onClick = { reglages = true }) { Icon(Icons.Rounded.Tune, stringResource(R.string.storage_rules)) }
                }
                Spacer(Modifier.height(20.dp))
                Jauge(stats.usedBytes, stats.freeBytes, stats.totalBytes, faits.size, rules)
                Spacer(Modifier.height(12.dp))
                ReglesResume(rules) { reglages = true }
            }
            if (file.isNotEmpty()) {
                item(key = "t-file") {
                    Row(Modifier.padding(top = 30.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(stringResource(R.string.downloads_queue), style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                        if (file.any { it.dlState == DlState.FAILED }) TextButton(onClick = { scope.launch { lib.enqueue(file.map { it.uuid }) } }) { Icon(Icons.Rounded.Refresh, null, Modifier.size(16.dp)); Spacer(Modifier.width(6.dp)); Text(stringResource(R.string.downloads_retry_all)) }
                    }
                }
                items(file, key = { "q" + it.uuid }) { b -> LigneFile(b, Modifier.animateItem()) }
            }
            if (parSerie.isEmpty() && file.isEmpty()) {
                item {
                    Column(Modifier.fillMaxWidth().padding(top = 60.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(stringResource(R.string.downloads_empty_title), style = MaterialTheme.typography.titleMedium)
                        Spacer(Modifier.height(6.dp))
                        Text(stringResource(R.string.downloads_empty_body), color = Muted, style = MaterialTheme.typography.bodyMedium)
                    }
                }
            }
            parSerie.forEach { (k, livres) ->
                item(key = "s" + k.first) {
                    Row(Modifier.padding(top = 28.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(k.second, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(humanSize(livres.sumOf { it.size }), color = Muted, style = MaterialTheme.typography.bodySmall)
                        Spacer(Modifier.width(8.dp))
                        val tous = livres.all { it.uuid in selection }
                        TextButton(onClick = { if (tous) selection.removeAll(livres.map { it.uuid }.toSet()) else selection.addAll(livres.map { it.uuid }.filterNot { it in selection }) }) {
                            Text(stringResource(if (tous) R.string.action_deselect else R.string.action_select))
                        }
                    }
                }
                items(livres.trie(), key = { "d" + it.uuid }) { b ->
                    LigneLocale(b, b.uuid in selection, selection.isNotEmpty(), Modifier.animateItem(),
                        onToggle = { if (b.uuid in selection) selection.remove(b.uuid) else selection.add(b.uuid) },
                        onOpen = { nav.open(BookKey(b.uuid)) })
                }
            }
        }
        AnimatedVisibility(selection.isNotEmpty(), modifier = Modifier.align(Alignment.BottomCenter).padding(24.dp)) {
            val total = faits.filter { it.uuid in selection }.sumOf { it.size }
            Row(
                Modifier.clip(CircleShape).background(Panel).padding(start = 22.dp, end = 8.dp, top = 8.dp, bottom = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(pluralStringResource(R.plurals.selected_count, selection.size, selection.size) + " · " + humanSize(total), style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.width(16.dp))
                TextButton(onClick = { selection.clear() }) { Text(stringResource(R.string.action_cancel)) }
                Button(onClick = { val l = selection.toList(); selection.clear(); scope.launch { lib.deleteLocal(l) } }, colors = ButtonDefaults.buttonColors(containerColor = Bad, contentColor = Color.White)) {
                    Icon(Icons.Rounded.DeleteOutline, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text(stringResource(R.string.action_remove))
                }
            }
        }
    }
    if (reglages) ModalBottomSheet(onDismissRequest = { reglages = false }, containerColor = Panel) {
        ReglesStockage(rules) { r -> scope.launch { lib.settings.saveRules(r); lib.applyRules(); lib.startDownloads() } }
    }
}

@Composable
private fun Jauge(used: Long, free: Long, total: Long, count: Int, rules: StorageRules) {
    val autres = (total - free - used).coerceAtLeast(0)
    val fUsed by animateFloatAsState(if (total > 0) used.toFloat() / total else 0f, label = "u")
    val fAutres = if (total > 0) autres.toFloat() / total else 0f
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp)).background(Color.White.copy(alpha = 0.04f)).padding(22.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(110.dp), contentAlignment = Alignment.Center) {
            Canvas(Modifier.fillMaxSize()) {
                val st = 12.dp.toPx(); val sz = Size(size.width - st, size.height - st); val o = Offset(st / 2, st / 2)
                drawArc(Color.White.copy(alpha = 0.07f), -90f, 360f, false, o, sz, style = Stroke(st))
                drawArc(Color.White.copy(alpha = 0.22f), -90f, 360f * fAutres, false, o, sz, style = Stroke(st, cap = StrokeCap.Butt))
                drawArc(Gold, -90f + 360f * fAutres, (360f * fUsed).coerceAtLeast(2f), false, o, sz, style = Stroke(st, cap = StrokeCap.Round))
            }
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text("$count", fontFamily = Display, style = MaterialTheme.typography.headlineMedium)
                Text(stringResource(R.string.storage_books_label), color = Muted, style = MaterialTheme.typography.labelSmall)
            }
        }
        Spacer(Modifier.width(24.dp))
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Legende(Gold, "NineReader", humanSize(used) + if (rules.maxStorageGb > 0) " / " + stringResource(R.string.storage_gb_max, rules.maxStorageGb) else "")
            Legende(Color.White.copy(alpha = 0.3f), stringResource(R.string.storage_other_data), humanSize(autres))
            Legende(Color.White.copy(alpha = 0.08f), stringResource(R.string.storage_free), humanSize(free))
        }
    }
}

@Composable
private fun Legende(c: Color, k: String, v: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(10.dp).clip(CircleShape).background(c))
        Spacer(Modifier.width(10.dp))
        Text(k, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.width(130.dp))
        Text(v, color = Muted, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun ReglesResume(r: StorageRules, onClick: () -> Unit) {
    val items = buildList {
        add(stringResource(if (r.wifiOnly) R.string.rules_wifi_only else R.string.rules_any_network))
        if (r.autoDownloadNext && r.keepAhead > 0) add(pluralStringResource(R.plurals.rules_keep_ahead, r.keepAhead, r.keepAhead))
        if (r.deleteAfterReadDays > 0) add(stringResource(R.string.rules_delete_after, r.deleteAfterReadDays))
        if (r.maxStorageGb > 0) add(stringResource(R.string.rules_cap, r.maxStorageGb))
    }
    Text(
        items.joinToString(" · "), color = Muted, style = MaterialTheme.typography.bodySmall,
        modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = onClick).padding(4.dp),
    )
}

@Composable
private fun LigneFile(b: BookRow, modifier: Modifier) {
    val lib = NineApp.graph.library
    val scope = rememberCoroutineScope()
    Row(modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Cover(b.uuid, b.coverRev, b.color, Modifier.width(44.dp).aspectRatio(2f / 3f), RoundedCornerShape(6.dp))
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text("${b.seriesName} — ${b.displayName}", style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Spacer(Modifier.height(6.dp))
            when (b.dlState) {
                DlState.RUNNING -> {
                    val f = if ((b.dlTotal ?: 0) > 0) (b.dlBytes ?: 0).toFloat() / b.dlTotal!! else 0f
                    LinearProgressIndicator(progress = { f }, modifier = Modifier.fillMaxWidth().height(4.dp).clip(CircleShape), color = Gold, trackColor = Color.White.copy(alpha = 0.1f), drawStopIndicator = {})
                    Text("${humanSize(b.dlBytes ?: 0)} / ${humanSize(b.size)}", color = Muted, style = MaterialTheme.typography.bodySmall)
                }
                DlState.FAILED -> Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.ErrorOutline, null, tint = Bad, modifier = Modifier.size(14.dp)); Spacer(Modifier.width(6.dp))
                    Text(stringResource(R.string.download_failed_retry), color = Bad, style = MaterialTheme.typography.bodySmall)
                }
                else -> Text(stringResource(R.string.download_waiting, humanSize(b.size)), color = Muted, style = MaterialTheme.typography.bodySmall)
            }
        }
        IconButton(onClick = { scope.launch { lib.cancelDownload(b.uuid) } }) { Icon(Icons.Rounded.Close, stringResource(R.string.action_cancel), tint = Muted) }
    }
}

@Composable
private fun LigneLocale(b: BookRow, selected: Boolean, selecting: Boolean, modifier: Modifier, onToggle: () -> Unit, onOpen: () -> Unit) {
    val lib = NineApp.graph.library
    val scope = rememberCoroutineScope()
    Row(
        modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
            .background(if (selected) Gold.copy(alpha = 0.1f) else Color.Transparent)
            .combinedClickable(onClick = { if (selecting) onToggle() else onOpen() }, onLongClick = onToggle)
            .padding(horizontal = 8.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (selecting) {
            Icon(if (selected) Icons.Rounded.CheckCircle else Icons.Rounded.RadioButtonUnchecked, null, tint = if (selected) Gold else Muted)
            Spacer(Modifier.width(12.dp))
        }
        Cover(b.uuid, b.coverRev, b.color, Modifier.width(40.dp).aspectRatio(2f / 3f), RoundedCornerShape(6.dp))
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(b.displayName + (b.cleanTitle?.takeIf { b.kind != "oneshot" }?.let { " — $it" } ?: ""), style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(
                listOfNotNull(humanSize(b.size), if (b.isRead) stringResource(R.string.series_all_read) else if ((b.page ?: 0) > 0) stringResource(R.string.page_short, b.page!! + 1, b.pages) else null).joinToString(" · "),
                color = Muted, style = MaterialTheme.typography.bodySmall,
            )
        }
        IconButton(onClick = { scope.launch { lib.setPinned(b.uuid, b.pinned != true) } }) {
            Icon(Icons.Rounded.PushPin, stringResource(if (b.pinned == true) R.string.action_unpin else R.string.action_pin), tint = if (b.pinned == true) Gold else Color.White.copy(alpha = 0.25f))
        }
    }
}

@Composable
fun ReglesStockage(r: StorageRules, onChange: (StorageRules) -> Unit) {
    Column(Modifier.padding(horizontal = 28.dp).padding(bottom = 40.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(stringResource(R.string.storage_rules).uppercase(), style = Eyebrow)
        Spacer(Modifier.height(8.dp))
        Interrupteur(stringResource(R.string.rules_wifi_only_title), stringResource(R.string.rules_wifi_only_desc), r.wifiOnly) { onChange(r.copy(wifiOnly = it)) }
        Interrupteur(stringResource(R.string.rules_auto_next_title), stringResource(R.string.rules_auto_next_desc), r.autoDownloadNext) { onChange(r.copy(autoDownloadNext = it)) }
        if (r.autoDownloadNext) Curseur(stringResource(R.string.rules_keep_ahead_title), r.keepAhead.toFloat(), 1f..5f, 3, "${r.keepAhead}") { onChange(r.copy(keepAhead = it.toInt())) }
        Curseur(stringResource(R.string.rules_delete_after_title), r.deleteAfterReadDays.toFloat(), 0f..60f, 11, if (r.deleteAfterReadDays == 0) stringResource(R.string.rules_never) else pluralStringResource(R.plurals.days_count, r.deleteAfterReadDays, r.deleteAfterReadDays)) { onChange(r.copy(deleteAfterReadDays = (it / 5).toInt() * 5)) }
        Curseur(stringResource(R.string.rules_max_space_title), r.maxStorageGb.toFloat(), 0f..100f, 19, if (r.maxStorageGb == 0) stringResource(R.string.rules_unlimited) else stringResource(R.string.size_gb, r.maxStorageGb)) { onChange(r.copy(maxStorageGb = (it / 5).toInt() * 5)) }
        Text(stringResource(R.string.rules_footer), color = Muted, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 8.dp))
    }
}

@Composable
fun Interrupteur(titre: String, sous: String?, valeur: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { onChange(!valeur) }.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(titre, style = MaterialTheme.typography.bodyLarge)
            if (sous != null) Text(sous, color = Muted, style = MaterialTheme.typography.bodySmall)
        }
        Switch(valeur, onChange, colors = SwitchDefaults.colors(checkedTrackColor = Gold, checkedThumbColor = Ink))
    }
}

@Composable
fun Curseur(titre: String, valeur: Float, plage: ClosedFloatingPointRange<Float>, pas: Int, affichage: String, onChange: (Float) -> Unit) {
    var local by remember(valeur) { mutableStateOf(valeur) }
    Column(Modifier.padding(vertical = 6.dp)) {
        Row {
            Text(titre, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
            Text(affichage, color = Gold, style = MaterialTheme.typography.titleSmall)
        }
        Slider(local, { local = it }, valueRange = plage, steps = pas, onValueChangeFinished = { onChange(local) })
    }
}
