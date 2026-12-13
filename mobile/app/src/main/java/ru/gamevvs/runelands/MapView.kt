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

/** Рисует полученную от Python сетку. Не генерирует мир и не проверяет столкновения. */
class MapView(context: Context, private val state: JSONObject) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val sprites: Map<String, Bitmap> = mapOf(
        "floor" to R.drawable.floor, "wall" to R.drawable.wall,
        "hero" to R.drawable.hero, "enemy" to R.drawable.enemy
    ).mapValues { BitmapFactory.decodeResource(resources, it.value) }
    init { contentDescription = "Карта комнаты. Управление кнопками под картой." }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val width = MeasureSpec.getSize(widthMeasureSpec)
        setMeasuredDimension(width, width * state.getInt("height") / state.getInt("width"))
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val columns = state.getInt("width")
        val rows = state.getInt("height")
        val tile = width.toFloat() / columns
        fun drawTile(name: String, x: Int, y: Int) {
            canvas.drawBitmap(sprites.getValue(name), null,
                RectF(x * tile, y * tile, (x + 1) * tile, (y + 1) * tile), paint)
        }
        for (x in 0 until columns) for (y in 0 until rows) drawTile("floor", x, y)
        val walls = state.getJSONArray("walls")
        for (i in 0 until walls.length()) {
            val cell = walls.getJSONArray(i)
            drawTile("wall", cell.getInt(0), cell.getInt(1))
        }
        val enemies = state.getJSONArray("enemies")
        for (i in 0 until enemies.length()) {
            val enemy = enemies.getJSONObject(i)
            val x = enemy.getInt("x"); val y = enemy.getInt("y")
            drawTile("enemy", x, y)
            if (enemy.getBoolean("boss")) {
                paint.color = Color.rgb(232, 183, 89)
                paint.style = Paint.Style.STROKE; paint.strokeWidth = 3f
                canvas.drawRect(x * tile + 2, y * tile + 2, (x + 1) * tile - 2, (y + 1) * tile - 2, paint)
                paint.style = Paint.Style.FILL
            }
        }
        val hero = state.getJSONArray("position")
        drawTile("hero", hero.getInt(0), hero.getInt(1))
    }
}
