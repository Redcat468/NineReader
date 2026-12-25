package app.ninereader.reader

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.BitmapRegionDecoder
import android.graphics.Rect
import android.util.LruCache
import app.ninereader.data.Http
import app.ninereader.data.bearer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.Request
import java.io.Closeable
import java.io.File
import java.util.zip.ZipFile

private val IMAGES = setOf("jpg", "jpeg", "png", "webp", "gif", "bmp", "avif", "heic", "jxl")

/** Tri « naturel » : page2 < page10. */
private val naturel = Comparator<String> { a, b ->
    val ra = Regex("\\d+|\\D+").findAll(a.lowercase()).map { it.value }.toList()
    val rb = Regex("\\d+|\\D+").findAll(b.lowercase()).map { it.value }.toList()
    for (i in 0 until minOf(ra.size, rb.size)) {
        val x = ra[i]; val y = rb[i]
        val c = if (x[0].isDigit() && y[0].isDigit()) x.toBigInteger().compareTo(y.toBigInteger()) else x.compareTo(y)
        if (c != 0) return@Comparator c
    }
    ra.size - rb.size
}

/** Source des octets des pages : archive locale ou serveur. */
sealed interface PageSource : Closeable {
    val count: Int
    suspend fun bytes(index: Int): ByteArray
    /** Dimensions d'origine sans décoder l'image (null si inconnues sans téléchargement). */
    suspend fun bounds(index: Int): Pair<Int, Int>? = null

    class Local(file: File) : PageSource {
        private val zip = ZipFile(file)
        private val entries = zip.entries().asSequence()
            .filter { !it.isDirectory && it.name.substringAfterLast('.').lowercase() in IMAGES &&
                    !it.name.substringAfterLast('/').startsWith(".") && !it.name.contains("__MACOSX") }
            .sortedWith(compareBy(naturel) { it.name })
            .toList()
        private val lock = Mutex()
        override val count = entries.size
        override suspend fun bytes(index: Int): ByteArray = withContext(Dispatchers.IO) {
            lock.withLock { zip.getInputStream(entries[index]).use { it.readBytes() } }
        }
        override suspend fun bounds(index: Int): Pair<Int, Int>? = withContext(Dispatchers.IO) {
            lock.withLock {
                zip.getInputStream(entries[index]).use { s ->
                    val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                    BitmapFactory.decodeStream(s, null, o)
                    if (o.outWidth > 0) o.outWidth to o.outHeight else null
                }
            }
        }
        override fun close() = zip.close()
    }

    class Remote(private val base: String, private val token: String, private val uuid: String, override val count: Int) : PageSource {
        override suspend fun bytes(index: Int): ByteArray = withContext(Dispatchers.IO) {
            val req = Request.Builder().url("${base.trimEnd('/')}/api/v1/books/$uuid/pages/$index")
                .header("Authorization", bearer(token)).build()
            Http.client.newCall(req).execute().use { r ->
                if (!r.isSuccessful) throw IllegalStateException("page $index : HTTP ${r.code}")
                r.body.bytes()
            }
        }
        override fun close() {}
    }
}

/** Page décodée prête à afficher. */
class PageImage(val bitmap: Bitmap, val crop: Rect, val fullWidth: Int, val fullHeight: Int) {
    val isSpread get() = fullWidth > fullHeight * 1.15f
    val aspect get() = crop.width().toFloat() / crop.height().coerceAtLeast(1)
}

/**
 * Décodage des pages : sous-échantillonnage à la taille de l'écran, rognage automatique des marges,
 * cache mémoire et préchargement autour de la page courante.
 */
/** Image impossible à décoder : message traduit côté interface. */
class PageIllisible(i: Int) : IllegalStateException("image illisible (page ${i + 1})")

class PageLoader(private val source: PageSource, private val maxSide: Int) : Closeable {
    val count get() = source.count
    private val cache = object : LruCache<String, PageImage>((Runtime.getRuntime().maxMemory() / 4).toInt()) {
        override fun sizeOf(key: String, value: PageImage) = value.bitmap.allocationByteCount
    }
    private val crops = HashMap<Int, Rect>()
    private val bytesCache = object : LruCache<Int, ByteArray>(48 * 1024 * 1024) {
        override fun sizeOf(key: Int, value: ByteArray) = value.size
    }
    private val inFlight = HashMap<Int, Mutex>()

    private suspend fun raw(i: Int): ByteArray {
        bytesCache.get(i)?.let { return it }
        val m = synchronized(inFlight) { inFlight.getOrPut(i) { Mutex() } }
        return m.withLock {
            bytesCache.get(i) ?: source.bytes(i).also { bytesCache.put(i, it) }
        }
    }

    fun cached(i: Int, crop: Boolean): PageImage? = cache.get("$i/$crop")

    suspend fun load(i: Int, crop: Boolean): PageImage = cache.get("$i/$crop") ?: withContext(Dispatchers.Default) {
        val data = raw(i)
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(data, 0, data.size, o)
        val w = o.outWidth.coerceAtLeast(1); val h = o.outHeight.coerceAtLeast(1)
        var sample = 1
        while (maxOf(w, h) / (sample * 2) >= maxSide) sample *= 2
        val bmp = BitmapFactory.decodeByteArray(data, 0, data.size, BitmapFactory.Options().apply {
            inSampleSize = sample
            inPreferredConfig = Bitmap.Config.ARGB_8888
        }) ?: throw PageIllisible(i)
        // mipmaps : réduction propre (filtrage trilinéaire) quand la page est affichée plus petite
        // que le bitmap (paysage, double page) — évite les moirés sur les trames d'impression
        bmp.setHasMipMap(true)
        bmp.prepareToDraw()
        val r = if (crop) synchronized(crops) { crops[i] } ?: Crop.detect(bmp).also { synchronized(crops) { crops[i] = it } }
                else Rect(0, 0, bmp.width, bmp.height)
        PageImage(bmp, r, w, h).also { cache.put("$i/$crop", it) }
    }

    private val thumbs = object : LruCache<Int, Bitmap>(24 * 1024 * 1024) {
        override fun sizeOf(key: Int, value: Bitmap) = value.allocationByteCount
    }

    /** Vignette basse résolution (aperçu du curseur de pages). */
    suspend fun thumb(i: Int): Bitmap = thumbs.get(i) ?: withContext(Dispatchers.Default) {
        val data = raw(i)
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(data, 0, data.size, o)
        var sample = 1
        while (maxOf(o.outWidth, o.outHeight) / (sample * 2) >= 360) sample *= 2
        (BitmapFactory.decodeByteArray(data, 0, data.size, BitmapFactory.Options().apply { inSampleSize = sample })
            ?: throw IllegalStateException("vignette illisible")).also { thumbs.put(i, it) }
    }

    /** Dimensions de toutes les pages (pour apparier les doubles pages) ; null si indisponible. */
    suspend fun allBounds(): List<Pair<Int, Int>?>? {
        if (source !is PageSource.Local) return null
        return (0 until count).map { source.bounds(it) }
    }

    /** Décodeurs de région (zoom) : relisent une zone de l'image d'origine à pleine résolution. */
    private val regions = object : LruCache<Int, BitmapRegionDecoder>(3) {
        override fun entryRemoved(evicted: Boolean, key: Int, old: BitmapRegionDecoder, new: BitmapRegionDecoder?) { synchronized(old) { old.recycle() } }
    }

    /**
     * Zone [rect] (coordonnées de l'image d'origine) décodée avec le sous-échantillonnage [sample] ;
     * null si le format ne permet pas le décodage par région.
     */
    suspend fun region(i: Int, rect: Rect, sample: Int): Bitmap? = withContext(Dispatchers.Default) {
        val dec = synchronized(regions) { regions.get(i) } ?: run {
            val data = raw(i)
            @Suppress("DEPRECATION")
            val d = runCatching { BitmapRegionDecoder.newInstance(data, 0, data.size, false) }.getOrNull() ?: return@withContext null
            synchronized(regions) { regions.get(i) ?: d.also { regions.put(i, it) } }
        }
        runCatching {
            synchronized(dec) {
                if (dec.isRecycled) null
                else dec.decodeRegion(rect, BitmapFactory.Options().apply { inSampleSize = sample; inPreferredConfig = Bitmap.Config.ARGB_8888 })
            }
        }.getOrNull()
    }

    override fun close() { cache.evictAll(); thumbs.evictAll(); synchronized(regions) { regions.evictAll() }; source.close() }
}

/**
 * Détection des marges uniformes (blanches, noires ou de couleur unie) autour de la planche.
 * Analyse une version réduite ; tolérance au bruit de scan ; ne rogne jamais plus de 20 % par côté.
 */
object Crop {
    fun detect(src: Bitmap): Rect {
        val full = Rect(0, 0, src.width, src.height)
        val scale = 300f / maxOf(src.width, src.height)
        if (scale <= 0f) return full
        val sw = (src.width * scale).toInt().coerceAtLeast(8)
        val sh = (src.height * scale).toInt().coerceAtLeast(8)
        val small = Bitmap.createScaledBitmap(src, sw, sh, true)
        val px = IntArray(sw * sh)
        small.getPixels(px, 0, sw, 0, 0, sw, sh)
        if (small !== src) small.recycle()

        fun lum(c: Int) = ((c shr 16 and 0xFF) * 299 + (c shr 8 and 0xFF) * 587 + (c and 0xFF) * 114) / 1000
        // couleur de fond : médiane des coins
        val coins = listOf(px[0], px[sw - 1], px[(sh - 1) * sw], px[sh * sw - 1]).map(::lum).sorted()
        val fond = (coins[1] + coins[2]) / 2
        if (fond in 60..195) return full    // fond non uni (illustration pleine page)
        val tol = 28

        fun ligneVide(y: Int): Boolean {
            var bad = 0
            for (x in 0 until sw) if (kotlin.math.abs(lum(px[y * sw + x]) - fond) > tol) bad++
            return bad <= sw / 100 + 1
        }
        fun colonneVide(x: Int, y0: Int, y1: Int): Boolean {
            var bad = 0
            for (y in y0 until y1) if (kotlin.math.abs(lum(px[y * sw + x]) - fond) > tol) bad++
            return bad <= (y1 - y0) / 100 + 1
        }
        val maxH = (sh * 0.2f).toInt(); val maxW = (sw * 0.2f).toInt()
        var top = 0; while (top < maxH && ligneVide(top)) top++
        var bottom = sh - 1; while (sh - 1 - bottom < maxH && ligneVide(bottom)) bottom--
        var left = 0; while (left < maxW && colonneVide(left, top, bottom)) left++
        var right = sw - 1; while (sw - 1 - right < maxW && colonneVide(right, top, bottom)) right--
        // petite marge de respiration
        val pad = 1
        top = (top - pad).coerceAtLeast(0); left = (left - pad).coerceAtLeast(0)
        bottom = (bottom + pad).coerceAtMost(sh - 1); right = (right + pad).coerceAtMost(sw - 1)
        if (right <= left || bottom <= top) return full
        val inv = 1f / scale
        val r = Rect((left * inv).toInt(), (top * inv).toInt(), ((right + 1) * inv).toInt().coerceAtMost(src.width), ((bottom + 1) * inv).toInt().coerceAtMost(src.height))
        // ignore un rognage insignifiant (< 1,5 %)
        return if (r.width() > src.width * 0.985f && r.height() > src.height * 0.985f) full else r
    }
}
