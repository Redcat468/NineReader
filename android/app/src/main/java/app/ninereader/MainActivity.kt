package app.ninereader

import android.os.Bundle
import android.view.KeyEvent
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import app.ninereader.ui.NineApp
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.NineTheme

/** Touches matérielles (volume) : le lecteur s'y abonne quand l'option est active. */
object KeyBus {
    @Volatile var handler: ((Int) -> Boolean)? = null
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
        )
        super.onCreate(savedInstanceState)
        setContent {
            NineTheme {
                Surface(color = Ink, contentColor = MaterialTheme.colorScheme.onBackground) { NineApp() }
            }
        }
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val h = KeyBus.handler
        if (h != null && (event.keyCode == KeyEvent.KEYCODE_VOLUME_UP || event.keyCode == KeyEvent.KEYCODE_VOLUME_DOWN)) {
            if (event.action == KeyEvent.ACTION_DOWN && h(event.keyCode)) return true
            if (event.action == KeyEvent.ACTION_UP) return true
        }
        return super.dispatchKeyEvent(event)
    }

    override fun onStop() {
        super.onStop()
        NineApp.graph.library.pushProgressSoon()
    }
}
