package vn.trinhhungloi.giamsat

import android.content.Context
import android.graphics.*
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.content.res.ColorStateList
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*
import androidx.core.graphics.PathParser
import kotlin.math.min
import kotlin.math.roundToInt

internal const val INK = 0xff171933.toInt()
internal const val PURPLE = 0xff4937ce.toInt()
internal const val MUTED = 0xff626781.toInt()
internal const val BG = 0xfff5f5fa.toInt()
internal const val BORDER = 0xffe5e5ef.toInt()
internal const val PALE = 0xffefedff.toInt()
internal const val GOOD = 0xff087953.toInt()
internal const val CAUTION = 0xffb34316.toInt()
internal const val MATCH = ViewGroup.LayoutParams.MATCH_PARENT
internal const val WRAP = ViewGroup.LayoutParams.WRAP_CONTENT

internal fun Context.dp(n: Int) = (n * resources.displayMetrics.density).roundToInt()
internal fun Context.round(fill: Int, radius: Int = 14, outline: Int? = null) = GradientDrawable().apply {
    setColor(fill)
    cornerRadius = dp(radius).toFloat()
    if (outline != null) setStroke(dp(1), outline)
}
internal fun Context.touch(fill: Int, radius: Int = 12): RippleDrawable =
    RippleDrawable(ColorStateList.valueOf(0x247575aa), round(fill, radius), round(Color.WHITE, radius))

internal fun View.pad(x: Int, y: Int = x) = setPadding(context.dp(x), context.dp(y), context.dp(x), context.dp(y))
internal fun Context.txt(value: String, size: Int = 14, color: Int = INK, bold: Boolean = false) =
    TextView(this).apply {
        text = value
        textSize = size.toFloat()
        typeface = Typeface.create(if (bold) "sans-serif-medium" else "sans-serif", Typeface.NORMAL)
        setTextColor(color)
        gravity = Gravity.CENTER_VERTICAL
        includeFontPadding = false
    }

internal fun Context.row() = LinearLayout(this).apply {
    orientation = LinearLayout.HORIZONTAL
    gravity = Gravity.CENTER_VERTICAL
}
internal fun Context.col() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
internal fun Context.card(padding: Int = 14) = col().apply {
    background = round(Color.WHITE, 17, BORDER)
    pad(padding)
}
internal fun <V: View> LinearLayout.put(v: V, w: Int = MATCH, h: Int = WRAP, weight: Float = 0f): V {
    addView(v, LinearLayout.LayoutParams(w, h, weight))
    return v
}
internal fun LinearLayout.gap(value: Int) {
    if (orientation == LinearLayout.HORIZONTAL) put(Space(context), context.dp(value), 1)
    else put(Space(context), 1, context.dp(value))
}

internal fun Context.action(value: String, primary: Boolean = false, click: () -> Unit) =
    txt(value, 14, if (primary) Color.WHITE else PURPLE, true).apply {
        gravity = Gravity.CENTER
        minHeight = dp(46)
        pad(8, 10)
        background = touch(if (primary) PURPLE else PALE)
        isFocusable = true
        setOnClickListener { click() }
    }

internal enum class Glyph(val data: String) {
    Camera("M4,5H13Q15,5 15,7V17Q15,19 13,19H4Q2,19 2,17V7Q2,5 4,5Z M15,10L22,6V18L15,14Z"),
    Stats("M4,20V15 M9,20V11 M14,20V6 M19,20V3"),
    Search("M18,10.5 A7.5,7.5 0,1 1,3 10.5 A7.5,7.5 0,1 1,18 10.5 M16,16L22,22"),
    Swap("M3,11A9,9 0,0 1,19 6L21,9 M21,4V9H16 M21,13A9,9 0,0 1,5 18L3,15 M3,20V15H8"),
    Folder("M2,7Q2,5 4,5H9L12,8H20Q22,8 22,10V18Q22,20 20,20H4Q2,20 2,18Z"),
    More("M9,6L15,12L9,18"),
    Pause("M8,5V19 M16,5V19"),
    Play("M6,4V20L20,12Z"),
    Settings("M12,8.8A3.2,3.2 0,1 0,12 15.2A3.2,3.2 0,1 0,12 8.8 M19.4,15L21.5,16.5L19.5,20L17.1,19L15.6,20L15,22H9L8.4,20L6.9,19L4.5,20L2.5,16.5L4.6,15L4.6,12L4.6,9L2.5,7.5L4.5,4L6.9,5L8.4,4L9,2H15L15.6,4L17.1,5L19.5,4L21.5,7.5L19.4,9L19.4,12Z")
}

internal class Symbol(context: Context, var glyph: Glyph, var ink: Int) : View(context) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeWidth = 1.85f
        style = Paint.Style.STROKE
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
    }
    override fun onDraw(canvas: Canvas) {
        val s = min(width, height) / 24f
        canvas.translate((width - s * 24f) / 2, (height - s * 24f) / 2)
        canvas.scale(s, s)
        pen.color = ink
        canvas.drawPath(PathParser.createPathFromPathData(glyph.data), pen)
    }
}

internal fun Context.iconButton(glyph: Glyph, name: String, click: () -> Unit): LinearLayout = row().apply {
    gravity = Gravity.CENTER
    background = touch(0x990c1125.toInt(), 24)
    contentDescription = name
    isFocusable = true
    put(Symbol(context, glyph, Color.WHITE), dp(23), dp(23))
    setOnClickListener { click() }
}

internal class Overlay(context: Context) : View(context) {
    var marks: Marks? = null
    var mirror = false
    override fun onDraw(canvas: Canvas) {
        val data = marks ?: return
        val scale = min(width.toFloat() / data.width, height.toFloat() / data.height)
        if (mirror) canvas.scale(-1f, 1f, width / 2f, height / 2f)
        canvas.translate((width - data.width * scale) / 2f, (height - data.height * scale) / 2f)
        canvas.scale(scale, scale)
        data.draw(canvas, context.dp(2) / scale, mirror)
    }
}

internal fun TextView.ellipsizeEnd() {
    maxLines = 1
    ellipsize = TextUtils.TruncateAt.END
}
