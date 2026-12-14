package ru.gamevvs.runelands

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.view.View
import org.json.JSONObject
import kotlin.math.max

/** Рисует комнату на весь экран. Камера держит героя в доступной части карты. */
class MapView(context: Context, initialState: JSONObject) : View(context) {
    private var state = initialState
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val cell = RectF()
    private val density = resources.displayMetrics.density
    private val floor = BitmapFactory.decodeResource(resources, R.drawable.floor)
    private val wall = BitmapFactory.decodeResource(resources, R.drawable.wall)
    private val hero = BitmapFactory.decodeResource(resources, R.drawable.hero)
    private val enemy = BitmapFactory.decodeResource(resources, R.drawable.enemy)

    init {
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    fun update(nextState: JSONObject) {
        state = nextState
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (width <= 0 || height <= 0) return

        val columns = state.getInt("width")
        val rows = state.getInt("height")
        val position = state.getJSONArray("position")
        val heroX = position.getInt(0)
        val heroY = position.getInt(1)

        // The camera uses a safe area for the hero, but the terrain extends behind the controls.
        val top = minOf(72f * density, height * .18f)
        val bottom = height - minOf(123f * density, height * .32f)
        val tile = max(width.toFloat() / columns, (bottom - top) / rows)
        val left = cameraOrigin(0f, width.toFloat(), columns * tile, (heroX + .5f) * tile)
        val upper = cameraOrigin(top, bottom, rows * tile, (heroY + .5f) * tile)

        canvas.drawColor(Color.rgb(13, 14, 23))
        for (x in 0 until columns) for (y in 0 until rows) {
            drawTile(canvas, floor, left, upper, tile, x, y)
        }
        val walls = state.getJSONArray("walls")
        for (i in 0 until walls.length()) {
            val wallCell = walls.getJSONArray(i)
            drawTile(canvas, wall, left, upper, tile, wallCell.getInt(0), wallCell.getInt(1))
        }
        val enemies = state.getJSONArray("enemies")
        for (i in 0 until enemies.length()) {
            val opponent = enemies.getJSONObject(i)
            drawTile(canvas, enemy, left, upper, tile, opponent.getInt("x"), opponent.getInt("y"))
            if (opponent.optBoolean("boss")) drawOutline(canvas, Color.rgb(235, 187, 98))
        }
        drawTile(canvas, hero, left, upper, tile, heroX, heroY)
        drawOutline(canvas, Color.rgb(160, 224, 202))
    }

    private fun cameraOrigin(start: Float, end: Float, extent: Float, focus: Float): Float {
        val center = (start + end) / 2f
        return if (extent <= end - start) center - extent / 2f
        else (center - focus).coerceIn(end - extent, start)
    }

    private fun drawTile(canvas: Canvas, bitmap: Bitmap, left: Float, top: Float, size: Float, x: Int, y: Int) {
        val px = left + x * size
        val py = top + y * size
        cell.set(px, py, px + size, py + size)
        canvas.drawBitmap(bitmap, null, cell, paint)
    }

    private fun drawOutline(canvas: Canvas, color: Int) {
        val inset = density * 2f
        paint.color = color
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = density * 1.5f
        canvas.drawRect(cell.left + inset, cell.top + inset, cell.right - inset, cell.bottom - inset, paint)
        paint.style = Paint.Style.FILL
    }
}
