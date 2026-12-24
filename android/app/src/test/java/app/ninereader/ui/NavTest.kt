package app.ninereader.ui

import androidx.navigation3.runtime.NavKey
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import org.junit.Assert.assertEquals
import org.junit.Test

/** Parcours de la touche « retour » : lecteur → album → série → écran d'origine. */
@OptIn(ExperimentalCoroutinesApi::class)
class NavTest {
    // albums a1..a3 dans la série A, b1 dans la série B
    private val series = mapOf("a1" to "A", "a2" to "A", "a3" to "A", "b1" to "B")

    private fun nav(vararg depart: NavKey): Pair<MutableList<NavKey>, Nav> {
        val stack = mutableListOf(*depart)
        return stack to Nav(stack, TestScope(UnconfinedTestDispatcher())) { series[it] }
    }

    @Test fun lecteurOuvertDepuisAccueil() {
        val (s, nav) = nav(HomeKey)
        nav.open(ReaderKey("a2"))
        assertEquals(listOf(HomeKey, SeriesKey("A"), BookKey("a2"), ReaderKey("a2")), s)
        nav.back(); assertEquals(BookKey("a2"), s.last())
        nav.back(); assertEquals(SeriesKey("A"), s.last())
        nav.back(); assertEquals(HomeKey, s.last())
    }

    @Test fun parcoursNormalInchange() {
        val (s, nav) = nav(HomeKey, LibraryKey(), SeriesKey("A"))
        nav.open(BookKey("a1"))
        nav.open(ReaderKey("a1"))
        assertEquals(listOf(HomeKey, LibraryKey(), SeriesKey("A"), BookKey("a1"), ReaderKey("a1")), s)
    }

    @Test fun albumSuivantDansLeLecteur() {
        val (s, nav) = nav(HomeKey, LibraryKey(), SeriesKey("A"), BookKey("a1"), ReaderKey("a1"))
        nav.replace(ReaderKey("a2"))
        assertEquals(listOf(HomeKey, LibraryKey(), SeriesKey("A"), BookKey("a2"), ReaderKey("a2")), s)
    }

    @Test fun lecteurDepuisLaSerie() {
        val (s, nav) = nav(HomeKey, SeriesKey("A"))
        nav.open(ReaderKey("a3"))
        assertEquals(listOf(HomeKey, SeriesKey("A"), BookKey("a3"), ReaderKey("a3")), s)
    }

    @Test fun ficheAlbumDepuisRechercheAutreSerie() {
        val (s, nav) = nav(HomeKey, SeriesKey("A"), BookKey("a1"))
        nav.open(BookKey("b1"))
        assertEquals(listOf(HomeKey, SeriesKey("A"), BookKey("a1"), SeriesKey("B"), BookKey("b1")), s)
    }

    @Test fun retourNeQuitteJamaisLaRacine() {
        val (s, nav) = nav(HomeKey)
        nav.back()
        assertEquals(listOf<NavKey>(HomeKey), s)
    }
}
