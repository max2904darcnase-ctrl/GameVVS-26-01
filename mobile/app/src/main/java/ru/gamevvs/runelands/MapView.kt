package ru.gamevvs.runelands

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.View
import org.json.JSONObject
import kotlin.math.min

/** Python отдаёт клетки героя и объектов, а стены и обзор — в координатах тайлов. */
class MapView(context: Context, initialState: JSONObject, private val overview: Boolean = false) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val cell = RectF()
    private val route = Path()
    private val floor = BitmapFactory.decodeResource(resources, R.drawable.floor)
    private val wall = BitmapFactory.decodeResource(resources, R.drawable.wall)
    private val hero = BitmapFactory.decodeResource(resources, R.drawable.hero)
    private val portraits = mutableMapOf<Int, android.graphics.Bitmap>()
    private var state = initialState
    private var grid = ""
    private var columns = 0
    private var rows = 0
    private var heroX = 0
    private var heroY = 0
    private var tile = 0f
    private var leftEdge = 0f
    private var topEdge = 0f
    private var seen = BooleanArray(0)
    private var visible = BooleanArray(0)

    init {
        update(initialState)
    }

    fun update(nextState: JSONObject) {
        state = nextState
        columns = state.getInt("grid_w")
        rows = state.getInt("grid_h")
        grid = state.getString("grid")
        val position = state.getJSONArray("position")
        heroX = position.getInt(0) * 2 + 1
        heroY = position.getInt(1) * 2 + 1
        if (seen.size != grid.length) {
            seen = BooleanArray(grid.length)
            visible = BooleanArray(grid.length)
        }
        readMask("seen", seen)
        readMask("visible", visible)
        invalidate()
    }

    private fun readMask(name: String, mask: BooleanArray) {
        mask.fill(false)
        val indices = state.getJSONArray(name)
        for (i in 0 until indices.length()) mask[indices.getInt(i)] = true
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (width <= 0 || height <= 0) return
        canvas.drawColor(Color.rgb(13, 14, 23))
        if (overview) {
            tile = min(width.toFloat() / columns, height.toFloat() / rows)
            leftEdge = (width - columns * tile) / 2f
            topEdge = (height - rows * tile) / 2f
        } else {
            val density = resources.displayMetrics.density
            val top = min(82f * density, height * .23f)
            val bottom = height - min(124f * density, height * .32f)
            val cells = state.getInt("view_cells")
            tile = min(width.toFloat(), bottom - top) / (2 * cells)
            leftEdge = (width / 2f - (heroX + .5f) * tile)
                .coerceIn(min(0f, width - columns * tile), 0f)
            topEdge = ((top + bottom) / 2f - (heroY + .5f) * tile)
                .coerceIn(min(top, bottom - rows * tile), top)
        }
        val tiles = if (overview) seen else visible
        for (index in seen.indices) {
            if (!seen[index]) continue
            val x = index % columns
            val y = index / columns
            if (grid[index] == '1' && overview) continue
            bounds(x, y)
            if (overview) {
                paint.color = Color.rgb(98, 91, 124)
                canvas.drawRect(cell, paint)
            } else {
                if (cell.right <= 0 || cell.left >= width || cell.bottom <= 0 || cell.top >= height) continue
                drawImage(canvas, if (grid[index] == '1') wall else floor)
                if (!visible[index]) {
                    paint.color = Color.argb(state.getInt("fog_dim"), 0, 0, 0)
                    canvas.drawRect(cell, paint)
                }
            }
        }
        if (overview) drawRoute(canvas)
        val opponents = state.getJSONArray("enemies")
        for (i in 0 until opponents.length()) {
            val foe = opponents.getJSONObject(i)
            val x = foe.getInt("x") * 2 + 1
            val y = foe.getInt("y") * 2 + 1
            val isBoss = foe.getBoolean("boss")
            if (!tiles[y * columns + x] || (overview && !isBoss)) continue
            bounds(x, y)
            if (overview) marker(canvas, Color.rgb(245, 93, 110))
            else {
                val sprite = foe.enemyDrawable()
                drawImage(canvas, portraits.getOrPut(sprite) {
                    BitmapFactory.decodeResource(resources, sprite)
                })
            }
        }
        state.optJSONArray("key")?.let {
            val x = it.getInt(0) * 2 + 1
            val y = it.getInt(1) * 2 + 1
            if (tiles[y * columns + x]) {
                bounds(x, y)
                if (overview) marker(canvas, Color.rgb(255, 200, 74)) else drawKey(canvas)
            }
        }
        bounds(heroX, heroY)
        if (overview) marker(canvas, Color.rgb(116, 255, 229))
        else drawImage(canvas, hero)
    }

    private fun bounds(x: Int, y: Int) {
        val left = leftEdge + x * tile
        val top = topEdge + y * tile
        cell.set(left, top, left + tile, top + tile)
        if (!overview) {
            // Узкая полоса между клетками показывает стену или проход.
            val inset = tile * .32f
            cell.inset(if (x % 2 == 0) inset else -inset, if (y % 2 == 0) inset else -inset)
        }
    }

    private fun drawImage(canvas: Canvas, bitmap: Bitmap) {
        canvas.drawBitmap(bitmap, null, cell, paint)
    }

    private fun marker(canvas: Canvas, color: Int) {
        paint.color = color
        canvas.drawCircle(cell.centerX(), cell.centerY(), tile * .95f, paint)
    }

    private fun drawKey(canvas: Canvas) {
        paint.color = Color.rgb(255, 200, 74)
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = tile * .08f
        val x = cell.centerX()
        val y = cell.centerY()
        canvas.drawCircle(x, y - tile * .16f, tile * .17f, paint)
        canvas.drawLine(x, y, x, y + tile * .36f, paint)
        canvas.drawLine(x, y + tile * .32f, x + tile * .17f, y + tile * .32f, paint)
        canvas.drawLine(x, y + tile * .17f, x + tile * .12f, y + tile * .17f, paint)
        paint.style = Paint.Style.FILL
    }

    private fun drawRoute(canvas: Canvas) {
        val points = state.getJSONArray("route")
        route.reset()
        for (i in 0 until points.length()) {
            val point = points.getJSONArray(i)
            bounds(point.getInt(0) * 2 + 1, point.getInt(1) * 2 + 1)
            if (i == 0) route.moveTo(cell.centerX(), cell.centerY())
            else route.lineTo(cell.centerX(), cell.centerY())
        }
        paint.color = Color.rgb(255, 209, 113)
        paint.strokeWidth = tile * .42f
        paint.style = Paint.Style.STROKE
        canvas.drawPath(route, paint)
        paint.style = Paint.Style.FILL
    }
}

// На карте и в бою используем один и тот же спрайт врага.
internal fun JSONObject.enemyDrawable(): Int {
    if (getBoolean("boss")) return R.drawable.boss
    return when (optString("sprite")) {
        "enemy_imp" -> R.drawable.enemy_imp
        "enemy_bat", "enemy_ghost" -> R.drawable.enemy_bat
        else -> R.drawable.enemy_ram
    }
}
