package app.ninereader.ui.screens

import app.ninereader.R
import androidx.annotation.StringRes
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Sort
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.ninereader.NineApp
import app.ninereader.ui.BookKey
import app.ninereader.ui.LocalNav
import app.ninereader.ui.SeriesKey
import app.ninereader.ui.components.BookCard
import app.ninereader.ui.components.Pill
import app.ninereader.ui.components.SeriesCard
import app.ninereader.ui.theme.Body
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Muted
import java.text.Normalizer

// libellés résolus à la composition (langue courante)
private enum class Tri(@StringRes val label: Int) { NOM(R.string.sort_name), AJOUT(R.string.sort_recent), ANNEE(R.string.sort_year), TAILLE(R.string.sort_book_count) }
private enum class Filtre(@StringRes val label: Int) { TOUT(R.string.filter_all), NON_LUS(R.string.filter_unread), EN_COURS(R.string.filter_in_progress), LUS(R.string.filter_read), HORS_LIGNE(R.string.tab_on_device) }

fun sansAccents(s: String) = Normalizer.normalize(s, Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase()

@Composable
fun LibraryScreen(openSearch: Boolean) {
    val lib = NineApp.graph.library
    val nav = LocalNav.current
    val series by lib.dao.seriesFlow().collectAsState(emptyList())
    var q by rememberSaveable { mutableStateOf("") }
    var tri by rememberSaveable { mutableStateOf(Tri.NOM) }
    var filtre by rememberSaveable { mutableStateOf(Filtre.TOUT) }
    var genre by rememberSaveable { mutableStateOf<String?>(null) }
    var menuTri by remember { mutableStateOf(false) }
    val focus = remember { FocusRequester() }
    LaunchedEffect(openSearch) { if (openSearch) runCatching { focus.requestFocus() } }

    val genres = remember(series) {
        series.flatMap { (it.genres ?: "").split(',', '/', ';').map(String::trim).filter(String::isNotEmpty) }
            .groupingBy { it }.eachCount().entries.sortedByDescending { it.value }.take(14).map { it.key }
    }
    val livresTrouves by remember(q) {
        if (q.length >= 2) lib.dao.searchFlow("%${q.lowercase()}%") else kotlinx.coroutines.flow.flowOf(emptyList())
    }.collectAsState(emptyList())

    val liste = remember(series, q, tri, filtre, genre) {
        val nq = sansAccents(q)
        series.filter { s ->
            (nq.isEmpty() || sansAccents(s.name).contains(nq)) &&
                (genre == null || (s.genres ?: "").contains(genre!!, ignoreCase = true)) &&
                when (filtre) {
                    Filtre.TOUT -> true
                    Filtre.NON_LUS -> s.readCount == 0
                    Filtre.EN_COURS -> s.readCount in 1 until s.count
                    Filtre.LUS -> s.readCount == s.count
                    Filtre.HORS_LIGNE -> s.downloadedCount > 0
                }
        }.let { l ->
            when (tri) {
                Tri.NOM -> l.sortedBy { sansAccents(it.name) }
                Tri.AJOUT -> l.sortedByDescending { it.added }
                Tri.ANNEE -> l.sortedByDescending { it.yearMax ?: 0 }
                Tri.TAILLE -> l.sortedByDescending { it.count }
            }
        }
    }

    LazyVerticalGrid(
        columns = GridCells.Adaptive(140.dp),
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 28.dp, end = 28.dp, bottom = 40.dp),
        horizontalArrangement = Arrangement.spacedBy(18.dp),
        verticalArrangement = Arrangement.spacedBy(24.dp),
    ) {
        item(span = { GridItemSpan(maxLineSpan) }, key = "entete") {
            Column(Modifier.statusBarsPadding().padding(top = 24.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.tab_library), style = MaterialTheme.typography.displaySmall, modifier = Modifier.weight(1f))
                    Text(pluralStringResource(R.plurals.series_count, series.size, series.size) + " · " + series.sumOf { it.count }.let { pluralStringResource(R.plurals.books_count, it, it) }, color = Muted, style = MaterialTheme.typography.bodySmall)
                }
                Spacer(Modifier.height(20.dp))
                Row(
                    Modifier.fillMaxWidth().clip(CircleShape).background(Color.White.copy(alpha = 0.06f)).padding(horizontal = 18.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Rounded.Search, null, tint = Muted)
                    Spacer(Modifier.width(12.dp))
                    BasicTextField(
                        q, { q = it }, singleLine = true,
                        textStyle = TextStyle(color = Color.White, fontSize = 16.sp, fontFamily = Body),
                        cursorBrush = SolidColor(Gold),
                        modifier = Modifier.weight(1f).padding(vertical = 12.dp).focusRequester(focus),
                        decorationBox = { inner -> if (q.isEmpty()) Text(stringResource(R.string.library_search_hint), color = Muted, fontSize = 16.sp); inner() },
                    )
                    if (q.isNotEmpty()) IconButton(onClick = { q = "" }) { Icon(Icons.Rounded.Close, null, tint = Muted) }
                    Box {
                        IconButton(onClick = { menuTri = true }) { Icon(Icons.AutoMirrored.Rounded.Sort, stringResource(R.string.action_sort), tint = Muted) }
                        DropdownMenu(menuTri, { menuTri = false }) {
                            Tri.entries.forEach { t ->
                                DropdownMenuItem(text = { Text(stringResource(t.label), color = if (t == tri) Gold else Color.Unspecified) }, onClick = { tri = t; menuTri = false })
                            }
                        }
                    }
                }
                Spacer(Modifier.height(14.dp))
                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(Filtre.entries) { f -> Pill(stringResource(f.label), filtre == f) { filtre = f } }
                }
                if (genres.isNotEmpty()) {
                    Spacer(Modifier.height(8.dp))
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(genres) { g -> Pill(g, genre == g) { genre = if (genre == g) null else g } }
                    }
                }
                Spacer(Modifier.height(8.dp))
            }
        }
        if (livresTrouves.isNotEmpty()) {
            item(span = { GridItemSpan(maxLineSpan) }, key = "t-albums") { Text(stringResource(R.string.library_books), style = MaterialTheme.typography.titleLarge) }
            items(livresTrouves, key = { "b" + it.uuid }) { b -> BookCard(b, showSeries = true) { nav.open(BookKey(b.uuid)) } }
            item(span = { GridItemSpan(maxLineSpan) }, key = "t-series") { Text(stringResource(R.string.home_series), style = MaterialTheme.typography.titleLarge) }
        }
        items(liste, key = { it.uuid }) { s -> SeriesCard(s, Modifier.animateItem()) { nav.open(SeriesKey(s.uuid)) } }
        if (liste.isEmpty() && livresTrouves.isEmpty()) {
            item(span = { GridItemSpan(maxLineSpan) }) {
                Text(stringResource(R.string.library_no_results), color = Muted, modifier = Modifier.padding(top = 40.dp), style = MaterialTheme.typography.bodyLarge)
            }
        }
    }
}

@Composable
private fun Box(content: @Composable androidx.compose.foundation.layout.BoxScope.() -> Unit) = androidx.compose.foundation.layout.Box(content = content)
