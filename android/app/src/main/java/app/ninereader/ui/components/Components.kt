package app.ninereader.ui.components

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.Downloading
import androidx.compose.material.icons.rounded.PushPin
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import app.ninereader.R
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.ninereader.NineApp
import app.ninereader.data.BookRow
import app.ninereader.data.DlState
import app.ninereader.data.SeriesRow
import app.ninereader.ui.theme.Gold
import app.ninereader.ui.theme.Ink
import app.ninereader.ui.theme.Muted
import app.ninereader.ui.theme.Panel
import app.ninereader.ui.theme.parseHex
import coil3.compose.AsyncImage
import coil3.request.ImageRequest
import coil3.request.crossfade
import java.text.DecimalFormat
import kotlin.math.ln
import kotlin.math.pow

/** Couverture : fichier local si disponible (hors ligne), sinon serveur ; couleur dominante en attendant. */
@Composable
fun Cover(uuid: String, rev: Int, color: String?, modifier: Modifier = Modifier, shape: Shape = RoundedCornerShape(10.dp)) {
    val conn by NineApp.graph.connection.collectAsStateWithLifecycle()
    val model = remember(uuid, rev, conn?.url) { NineApp.graph.library.coverModel(uuid, rev, conn?.url) }
    val fond = parseHex(color) ?: Panel
    val ctx = LocalContext.current
    Box(modifier.clip(shape).background(fond)) {
        AsyncImage(
            model = remember(model) { ImageRequest.Builder(ctx).data(model).crossfade(220).build() },
            contentDescription = null,
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
        )
    }
}

/** Effet de pression : léger enfoncement façon iOS / Apple TV. */
@Composable
fun Modifier.pressable(onClick: () -> Unit, onLongClick: (() -> Unit)? = null): Modifier {
    val src = remember { MutableInteractionSource() }
    val pressed by src.collectIsPressedAsState()
    val s by animateFloatAsState(if (pressed) 0.96f else 1f, label = "press")
    return this
        .scale(s)
        .then(
            if (onLongClick == null) Modifier.clickable(src, null, onClick = onClick)
            else Modifier.combinedClickableCompat(src, onClick, onLongClick)
        )
}

private fun Modifier.combinedClickableCompat(src: MutableInteractionSource, onClick: () -> Unit, onLongClick: () -> Unit) =
    this.combinedClickable(interactionSource = src, indication = null, onClick = onClick, onLongClick = onLongClick)

@Composable
fun ProgressLine(fraction: Float, modifier: Modifier = Modifier, height: Dp = 3.dp) {
    Box(modifier.height(height).clip(CircleShape).background(Color.White.copy(alpha = 0.15f))) {
        Box(Modifier.fillMaxWidth(fraction.coerceIn(0f, 1f)).height(height).clip(CircleShape).background(Gold))
    }
}

/** Pastille d'état local (téléchargé / en cours / épinglé). */
@Composable
fun BoxScope.LocalBadge(book: BookRow) {
    val st = book.dlState ?: return
    val (icon, tint) = when {
        st == DlState.DONE && book.pinned == true -> Icons.Rounded.PushPin to Gold
        st == DlState.DONE -> Icons.Rounded.CloudDone to Color.White
        else -> Icons.Rounded.Downloading to Gold
    }
    Box(
        Modifier.align(Alignment.TopEnd).padding(6.dp).size(24.dp).clip(CircleShape).background(Ink.copy(alpha = 0.72f)),
        contentAlignment = Alignment.Center,
    ) { Icon(icon, null, tint = tint, modifier = Modifier.size(14.dp)) }
}

@Composable
fun BookCard(book: BookRow, modifier: Modifier = Modifier, showSeries: Boolean = false, onLongClick: (() -> Unit)? = null, onClick: () -> Unit) {
    Column(modifier.pressable(onClick, onLongClick)) {
        Box(Modifier.fillMaxWidth().aspectRatio(2f / 3f)) {
            Cover(book.uuid, book.coverRev, book.color, Modifier.fillMaxSize(), RoundedCornerShape(12.dp))
            Box(Modifier.matchParentSize().clip(RoundedCornerShape(12.dp)).border(1.dp, Color.White.copy(alpha = 0.07f), RoundedCornerShape(12.dp)))
            LocalBadge(book)
            if (book.isRead) {
                Box(Modifier.align(Alignment.TopStart).padding(6.dp).size(24.dp).clip(CircleShape).background(Gold), contentAlignment = Alignment.Center) {
                    Icon(Icons.Rounded.Check, null, tint = Ink, modifier = Modifier.size(15.dp))
                }
            } else if (book.page != null && book.page > 0) {
                ProgressLine(book.progressFraction, Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(8.dp))
            }
        }
        Spacer(Modifier.height(8.dp))
        if (showSeries) {
            Text(book.seriesName, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(book.displayName, style = MaterialTheme.typography.bodySmall, color = Muted, maxLines = 1, overflow = TextOverflow.Ellipsis)
        } else {
            Text(book.displayName, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
            val sub = if (book.kind != "oneshot") book.cleanTitle else book.year?.toString()
            if (!sub.isNullOrBlank()) Text(sub, style = MaterialTheme.typography.bodySmall, color = Muted, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
fun SeriesCard(s: SeriesRow, modifier: Modifier = Modifier, onClick: () -> Unit) {
    Column(modifier.pressable(onClick)) {
        Box(Modifier.fillMaxWidth().aspectRatio(2f / 3f)) {
            if (s.count > 1) {
                // pile d'albums suggérée derrière la couverture
                Box(Modifier.fillMaxSize().padding(start = 10.dp, end = 0.dp, top = 0.dp, bottom = 10.dp).clip(RoundedCornerShape(12.dp)).background((parseHex(s.color) ?: Panel).copy(alpha = 0.35f)))
            }
            Cover(s.coverUuid, s.coverRev, s.color, Modifier.fillMaxSize().padding(end = if (s.count > 1) 6.dp else 0.dp, top = if (s.count > 1) 6.dp else 0.dp), RoundedCornerShape(12.dp))
            if (s.count > 1) {
                Text(
                    "${s.count}", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = Ink,
                    modifier = Modifier.align(Alignment.BottomEnd).padding(end = 14.dp, bottom = 8.dp).clip(CircleShape).background(Gold).padding(horizontal = 8.dp, vertical = 2.dp),
                )
            }
            if (s.downloadedCount > 0) {
                Box(Modifier.align(Alignment.TopEnd).padding(end = 12.dp, top = 12.dp).size(22.dp).clip(CircleShape).background(Ink.copy(alpha = 0.72f)), contentAlignment = Alignment.Center) {
                    Icon(Icons.Rounded.CloudDone, null, tint = if (s.downloadedCount == s.count) Gold else Color.White, modifier = Modifier.size(13.dp))
                }
            }
        }
        Spacer(Modifier.height(8.dp))
        Text(s.name, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
        val sous = buildList {
            if (s.count > 1) add(pluralStringResource(R.plurals.books_count, s.count, s.count))
            if (s.readCount > 0) add(if (s.readCount == s.count) stringResource(R.string.series_all_read) else pluralStringResource(R.plurals.series_read_count, s.readCount, s.readCount))
        }.joinToString(" · ")
        if (sous.isNotEmpty()) Text(sous, style = MaterialTheme.typography.bodySmall, color = Muted, maxLines = 1)
    }
}

@Composable
fun SectionTitle(title: String, modifier: Modifier = Modifier, action: (@Composable () -> Unit)? = null) {
    Row(modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
        Text(title, style = MaterialTheme.typography.titleLarge)
        action?.invoke()
    }
}

@Composable
fun Pill(text: String, selected: Boolean, modifier: Modifier = Modifier, onClick: () -> Unit) {
    val bg by animateColorAsState(if (selected) Gold else Color.White.copy(alpha = 0.06f), label = "pill")
    val fg by animateColorAsState(if (selected) Ink else Color.White.copy(alpha = 0.8f), label = "pillfg")
    Text(
        text, color = fg, style = MaterialTheme.typography.labelLarge,
        modifier = modifier.clip(CircleShape).background(bg).clickable(onClick = onClick).padding(horizontal = 16.dp, vertical = 8.dp),
    )
}

/** Dégradé pour fondre une image dans le fond. */
fun fadeToInk(alphaTop: Float = 0f) = Brush.verticalGradient(0f to Ink.copy(alpha = alphaTop), 0.55f to Ink.copy(alpha = 0.55f), 1f to Ink)

@Composable
fun humanSize(bytes: Long): String {
    // unités traduites (o/Ko/Mo… en français, B/KB/MB… en anglais)
    val u = stringArrayResource(R.array.size_units)
    if (bytes <= 0) return "0 " + u[0]
    val e = (ln(bytes.toDouble()) / ln(1024.0)).toInt().coerceIn(0, 4)
    return DecimalFormat(if (e >= 3) "#,##0.0" else "#,##0").format(bytes / 1024.0.pow(e)) + " " + u[e]
}

@Composable
fun relativeTime(epochSeconds: Double?): String {
    if (epochSeconds == null || epochSeconds <= 0) return ""
    val d = System.currentTimeMillis() / 1000.0 - epochSeconds
    return when {
        d < 60 -> stringResource(R.string.time_just_now)
        d < 3600 -> stringResource(R.string.time_minutes_ago, (d / 60).toInt())
        d < 86400 -> stringResource(R.string.time_hours_ago, (d / 3600).toInt())
        d < 86400 * 2 -> stringResource(R.string.time_yesterday)
        d < 86400 * 30 -> (d / 86400).toInt().let { pluralStringResource(R.plurals.time_days_ago, it, it) }
        d < 86400 * 365 -> (d / 86400 / 30).toInt().let { pluralStringResource(R.plurals.time_months_ago, it, it) }
        else -> (d / 86400 / 365).toInt().let { pluralStringResource(R.plurals.time_years_ago, it, it) }
    }
}

/** Fait déborder un élément sur le padding horizontal de son conteneur (fond pleine largeur). */
fun Modifier.fullBleed(h: Dp) = this.layout { m, c ->
    val p = h.roundToPx()
    val w = c.maxWidth + 2 * p
    val pl = m.measure(c.copy(minWidth = w, maxWidth = w))
    layout(c.maxWidth, pl.height) { pl.place(-p, 0) }
}
