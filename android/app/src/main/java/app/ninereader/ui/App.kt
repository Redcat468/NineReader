package app.ninereader.ui

import app.ninereader.R
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.annotation.StringRes
import androidx.compose.foundation.Image
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.ExperimentalSharedTransitionApi
import androidx.compose.animation.SharedTransitionLayout
import androidx.compose.animation.SharedTransitionScope
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.DownloadForOffline
import androidx.compose.material.icons.rounded.GridView
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.NavigationRailItemDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation3.runtime.NavKey
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.runtime.rememberSaveableStateHolderNavEntryDecorator
import androidx.navigation3.ui.NavDisplay
import app.ninereader.NineApp
import app.ninereader.data.ServerState
import app.ninereader.ui.screens.BookScreen
import app.ninereader.ui.screens.ConnectScreen
import app.ninereader.ui.screens.DownloadsScreen
import app.ninereader.ui.screens.HomeScreen
import app.ninereader.ui.screens.LibraryScreen
import app.ninereader.ui.screens.SeriesScreen
import app.ninereader.ui.screens.SettingsScreen
import app.ninereader.reader.ReaderScreen
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import kotlinx.serialization.Serializable
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.CoroutineScope

@Serializable data object HomeKey : NavKey
@Serializable data class LibraryKey(val search: Boolean = false) : NavKey
@Serializable data object DownloadsKey : NavKey
@Serializable data object SettingsKey : NavKey
@Serializable data class SeriesKey(val uuid: String) : NavKey
@Serializable data class BookKey(val uuid: String) : NavKey
@Serializable data class ReaderKey(val uuid: String) : NavKey

/**
 * Navigation accessible depuis tous les écrans.
 *
 * Pile hiérarchique : le lecteur a toujours la fiche de son album derrière lui, et la fiche d'un album la page de
 * sa série. « Retour » depuis le lecteur ramène donc à l'album, puis à la série, puis à l'écran d'origine, d'où
 * qu'on l'ait ouvert (accueil, recherche, téléchargements, album suivant enchaîné dans le lecteur…).
 * Les parents sont insérés SOUS l'écran affiché : rien ne bouge à l'écran, et le geste « retour » prédictif
 * montre bien la destination réelle.
 */
class Nav(
    private val stack: MutableList<NavKey>,
    private val scope: CoroutineScope,
    private val seriesOf: suspend (bookUuid: String) -> String?,
) {
    fun open(k: NavKey) { stack.add(k); hierarchiser() }
    fun back() { if (stack.size > 1) stack.removeAt(stack.lastIndex) }
    fun replace(k: NavKey) { stack[stack.lastIndex] = k; hierarchiser() }

    private fun hierarchiser() {
        val haut = stack.lastOrNull()
        val livre = when (haut) { is ReaderKey -> haut.uuid; is BookKey -> haut.uuid; else -> return }
        scope.launch {
            val serie = seriesOf(livre) ?: return@launch
            if (stack.lastOrNull() != haut) return@launch          // l'utilisateur a déjà navigué ailleurs
            val parents = buildList { add(SeriesKey(serie)); if (haut is ReaderKey) add(BookKey(livre)) }
            val dessous = stack.subList(0, stack.size - 1).toMutableList()
            if (dessous.takeLast(parents.size) == parents) return@launch   // déjà bien rangé
            // on retire sous l'écran les restes de la même série (album précédent, ancien lecteur…)
            while (dessous.isNotEmpty()) {
                val d = dessous.last()
                val memeSerie = when (d) {
                    is SeriesKey -> d.uuid == serie
                    is BookKey -> seriesOf(d.uuid) == serie
                    is ReaderKey -> seriesOf(d.uuid) == serie
                    else -> false
                }
                if (!memeSerie) break
                dessous.removeAt(dessous.lastIndex)
            }
            if (stack.lastOrNull() != haut) return@launch
            val voulu = dessous + parents + haut
            // mise à jour minimale : on garde le début commun (et l'état mémorisé de ces écrans)
            var commun = 0
            while (commun < voulu.size - 1 && commun < stack.size - 1 && stack[commun] == voulu[commun]) commun++
            while (stack.size > commun + 1) stack.removeAt(commun)          // garde l'écran affiché en dernier
            voulu.subList(commun, voulu.size - 1).forEachIndexed { i, k -> stack.add(commun + i, k) }
        }
    }
    /** Onglet principal : « retour » depuis un onglet ramène à l'Accueil avant de quitter. */
    fun root(k: NavKey) { stack.clear(); if (k !is HomeKey) stack.add(HomeKey); stack.add(k) }
    val current get() = stack.lastOrNull()
}

val LocalNav = compositionLocalOf<Nav> { error("Nav absente") }
@OptIn(ExperimentalSharedTransitionApi::class)
val LocalShared = compositionLocalOf<SharedTransitionScope?> { null }

// libellé résolu à la composition (langue courante)
private data class Tab(val key: NavKey, @StringRes val label: Int, val icon: ImageVector)

private val tabs = listOf(
    Tab(HomeKey, R.string.tab_home, Icons.Rounded.Home),
    Tab(LibraryKey(), R.string.tab_library, Icons.Rounded.GridView),
    Tab(DownloadsKey, R.string.tab_on_device, Icons.Rounded.DownloadForOffline),
    Tab(SettingsKey, R.string.tab_settings, Icons.Rounded.Settings),
)

@OptIn(ExperimentalSharedTransitionApi::class)
@Composable
fun NineApp() {
    val graph = NineApp.graph
    val conn by graph.connection.collectAsStateWithLifecycle()
    if (conn == null) {
        ConnectScreen()
        return
    }
    val stack = rememberNavBackStack(HomeKey)
    val navScope = rememberCoroutineScope()
    val nav = remember(stack) { Nav(stack, navScope) { u -> graph.library.dao.book(u)?.seriesUuid } }
    val wide = LocalConfiguration.current.screenWidthDp >= 600
    val current = stack.lastOrNull()
    val topLevel = current is HomeKey || current is LibraryKey || current is DownloadsKey || current is SettingsKey
    val server by graph.library.server.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) { graph.library.sync(); graph.library.applyRules() }

    SharedTransitionLayout {
        CompositionLocalProvider(LocalNav provides nav, LocalShared provides this) {
            Row(Modifier.fillMaxSize().background(Ink)) {
                AnimatedVisibility(wide && topLevel, enter = fadeIn(), exit = fadeOut()) {
                    NavigationRail(containerColor = Ink, modifier = Modifier.fillMaxHeight().padding(top = 12.dp, start = 16.dp, end = 8.dp), header = {
                        Image(painterResource(R.drawable.logo_mark), contentDescription = stringResource(R.string.app_name), modifier = Modifier.padding(vertical = 18.dp).size(40.dp))
                    }) {
                        Spacer(Modifier.weight(1f))
                        tabs.forEach { t ->
                            NavigationRailItem(
                                selected = current?.let { it::class == t.key::class } == true,
                                onClick = { if (current?.let { it::class == t.key::class } != true) nav.root(t.key) },
                                icon = { Icon(t.icon, null) },
                                label = { Text(stringResource(t.label), textAlign = androidx.compose.ui.text.style.TextAlign.Center, maxLines = 2) },
                                colors = NavigationRailItemDefaults.colors(indicatorColor = Gold.copy(alpha = 0.18f), selectedIconColor = Gold, selectedTextColor = Gold, unselectedIconColor = Muted, unselectedTextColor = Muted),
                                modifier = Modifier.padding(vertical = 6.dp).width(96.dp),
                            )
                        }
                        Spacer(Modifier.weight(1.4f))
                    }
                }
                Column(Modifier.weight(1f).fillMaxHeight()) {
                    AnimatedVisibility(topLevel && server == ServerState.OFFLINE, enter = expandVertically(), exit = shrinkVertically()) {
                        Row(Modifier.fillMaxWidth().background(Color(0xFF2A2212)).statusBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Rounded.CloudOff, null, tint = Gold, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(10.dp))
                            Text(stringResource(R.string.offline_banner), style = MaterialTheme.typography.bodySmall, color = Color.White.copy(alpha = 0.85f))
                        }
                    }
                    Box(Modifier.weight(1f)) {
                        NavDisplay(
                            backStack = stack,
                            onBack = { nav.back() },
                            entryDecorators = listOf(rememberSaveableStateHolderNavEntryDecorator()),
                            transitionSpec = { (fadeIn(tween(260)) + scaleIn(tween(260), initialScale = 0.985f)) togetherWith fadeOut(tween(180)) },
                            popTransitionSpec = { fadeIn(tween(220)) togetherWith (fadeOut(tween(200)) + scaleOut(tween(200), targetScale = 0.985f)) },
                            predictivePopTransitionSpec = { fadeIn(tween(220)) togetherWith (fadeOut(tween(200)) + scaleOut(tween(200), targetScale = 0.94f)) },
                            entryProvider = entryProvider {
                                entry<HomeKey> { HomeScreen() }
                                entry<LibraryKey> { LibraryScreen(it.search) }
                                entry<DownloadsKey> { DownloadsScreen() }
                                entry<SettingsKey> { SettingsScreen() }
                                entry<SeriesKey> { SeriesScreen(it.uuid) }
                                entry<BookKey> { BookScreen(it.uuid) }
                                entry<ReaderKey> { ReaderScreen(it.uuid) }
                            },
                        )
                    }
                    AnimatedVisibility(!wide && topLevel, enter = fadeIn(), exit = fadeOut()) {
                        NavigationBar(containerColor = Ink) {
                            tabs.forEach { t ->
                                NavigationBarItem(
                                    selected = current?.let { it::class == t.key::class } == true,
                                    onClick = { nav.root(t.key) },
                                    icon = { Icon(t.icon, null) },
                                    label = { Text(stringResource(t.label), textAlign = androidx.compose.ui.text.style.TextAlign.Center, maxLines = 2) },
                                    colors = NavigationBarItemDefaults.colors(indicatorColor = Gold.copy(alpha = 0.18f), selectedIconColor = Gold, selectedTextColor = Gold),
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
