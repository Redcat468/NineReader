package app.ninereader.ui.theme

import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.ninereader.R
import com.materialkolor.PaletteStyle
import com.materialkolor.dynamicColorScheme

val Gold = Color(0xFFFEC733)
val Ink = Color(0xFF0A0A0D)
val Panel = Color(0xFF15151B)
val Line = Color(0x1AFFFFFF)
val Muted = Color(0xFF9A9AA6)
val Dim = Color(0xFF63636E)
val Ok = Color(0xFF5BD69A)
val Bad = Color(0xFFF2606B)

@OptIn(androidx.compose.ui.text.ExperimentalTextApi::class)
private fun bricolage(w: Int) = Font(R.font.bricolage, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w), FontVariation.Setting("opsz", 48f)))
@OptIn(androidx.compose.ui.text.ExperimentalTextApi::class)
private fun inter(w: Int) = Font(R.font.inter, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w)))

val Display = FontFamily(bricolage(500), bricolage(600), bricolage(700), bricolage(800))
val Body = FontFamily(inter(400), inter(500), inter(600), inter(700))

private val base = Typography()
val NineTypography = Typography(
    displayLarge = base.displayLarge.copy(fontFamily = Display, fontWeight = FontWeight.ExtraBold, letterSpacing = (-1).sp),
    displayMedium = base.displayMedium.copy(fontFamily = Display, fontWeight = FontWeight.ExtraBold, letterSpacing = (-0.8).sp),
    displaySmall = base.displaySmall.copy(fontFamily = Display, fontWeight = FontWeight.ExtraBold, letterSpacing = (-0.5).sp),
    headlineLarge = base.headlineLarge.copy(fontFamily = Display, fontWeight = FontWeight.Bold),
    headlineMedium = base.headlineMedium.copy(fontFamily = Display, fontWeight = FontWeight.Bold),
    headlineSmall = base.headlineSmall.copy(fontFamily = Display, fontWeight = FontWeight.Bold),
    titleLarge = base.titleLarge.copy(fontFamily = Display, fontWeight = FontWeight.Bold),
    titleMedium = base.titleMedium.copy(fontFamily = Body, fontWeight = FontWeight.SemiBold),
    titleSmall = base.titleSmall.copy(fontFamily = Body, fontWeight = FontWeight.SemiBold),
    bodyLarge = base.bodyLarge.copy(fontFamily = Body),
    bodyMedium = base.bodyMedium.copy(fontFamily = Body),
    bodySmall = base.bodySmall.copy(fontFamily = Body),
    labelLarge = base.labelLarge.copy(fontFamily = Body, fontWeight = FontWeight.SemiBold),
    labelMedium = base.labelMedium.copy(fontFamily = Body, fontWeight = FontWeight.SemiBold),
    labelSmall = base.labelSmall.copy(fontFamily = Body, fontWeight = FontWeight.SemiBold, letterSpacing = 1.2.sp),
)

val Eyebrow = TextStyle(fontFamily = Body, fontWeight = FontWeight.Bold, fontSize = 11.sp, letterSpacing = 2.sp, color = Gold)

private val NineDark = darkColorScheme(
    primary = Gold, onPrimary = Ink,
    primaryContainer = Color(0xFF3A2C12), onPrimaryContainer = Color(0xFFFFDDA6),
    secondary = Color(0xFFD9C3A0), onSecondary = Ink,
    background = Ink, onBackground = Color(0xFFF1F1F4),
    surface = Ink, onSurface = Color(0xFFF1F1F4),
    surfaceVariant = Panel, onSurfaceVariant = Muted,
    surfaceContainerLowest = Color(0xFF07070A),
    surfaceContainerLow = Color(0xFF101015),
    surfaceContainer = Panel,
    surfaceContainerHigh = Color(0xFF1C1C24),
    surfaceContainerHighest = Color(0xFF24242D),
    outline = Color(0x33FFFFFF), outlineVariant = Line,
    error = Bad,
)

@Composable
fun NineTheme(seed: Color? = null, content: @Composable () -> Unit) {
    val scheme: ColorScheme = if (seed == null) NineDark else remember(seed) {
        dynamicColorScheme(seedColor = seed, isDark = true, isAmoled = true, style = PaletteStyle.Vibrant).copy(
            background = Ink, surface = Ink,
        )
    }
    MaterialTheme(
        colorScheme = scheme,
        typography = NineTypography,
        shapes = Shapes(
            small = RoundedCornerShape(10.dp), medium = RoundedCornerShape(16.dp),
            large = RoundedCornerShape(24.dp), extraLarge = RoundedCornerShape(32.dp),
        ),
        content = content,
    )
}

fun parseHex(hex: String?): Color? = runCatching {
    if (hex.isNullOrBlank()) null else Color(android.graphics.Color.parseColor(if (hex.startsWith("#")) hex else "#$hex"))
}.getOrNull()
