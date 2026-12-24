package ru.gamevvs.runelands

import android.app.AlertDialog
import android.app.Dialog
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import org.json.JSONObject
import kotlin.math.ceil

private val pale = Color.rgb(246, 239, 252)
private val dim = Color.rgb(192, 177, 201)
private val cyan = Color.rgb(131, 224, 217)
private val gold = Color.rgb(239, 193, 113)
private val red = Color.rgb(214, 78, 99)
private val green = Color.rgb(110, 211, 166)
private val glass = Color.argb(187, 22, 18, 33)

private fun Context.dp(value: Int) = (value * resources.displayMetrics.density + .5f).toInt()

private fun Context.panel(fill: Int, radius: Int = 12, stroke: Int = Color.TRANSPARENT) = GradientDrawable().apply {
    setColor(fill)
    cornerRadius = dp(radius).toFloat()
    if (stroke != Color.TRANSPARENT) setStroke(dp(1), stroke)
}

private fun Context.label(value: String = "", size: Float = 14f, color: Int = pale, bold: Boolean = false) =
    TextView(this).apply {
        text = value
        textSize = size
        setTextColor(color)
        includeFontPadding = false
        if (bold) setTypeface(null, Typeface.BOLD)
    }

private fun Context.gameButton(
    title: String,
    description: String = title,
    fill: Int = glass,
    size: Float = 13f,
    action: () -> Unit
) = Button(this).apply {
    text = title
    contentDescription = description
    textSize = size
    setTextColor(pale)
    setTypeface(null, Typeface.BOLD)
    isAllCaps = false
    setSingleLine()
    minWidth = 0
    minHeight = 0
    minimumWidth = 0
    minimumHeight = 0
    setPadding(dp(6), 0, dp(6), 0)
    stateListAnimator = null
    background = RippleDrawable(
        ColorStateList.valueOf(Color.argb(70, 255, 255, 255)),
        panel(fill, stroke = Color.argb(115, 156, 142, 179)), null
    )
    setOnClickListener { action() }
}

/** Полноэкранная карта с кнопками поверх. Обновляется без пересоздания кнопок при каждом шаге. */
internal class ExploreScreen(
    context: Context,
    initialState: JSONObject,
    move: (Int, Int) -> Unit,
    openDeck: () -> Unit,
    openMenu: () -> Unit
) : FrameLayout(context) {
    private val map = MapView(context, initialState)
    private val miniMap = MapView(context, initialState, overview = true)
    private var currentState = initialState
    private val health = context.label(size = 15f, bold = true)
    private val coins = context.label(size = 12f, color = gold, bold = true)
    private val details = context.label(size = 12f, color = cyan).apply {
        maxLines = 1
        ellipsize = TextUtils.TruncateAt.END
    }
    val status = context.label(size = 12f, color = gold)

    init {
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
        addView(map, LayoutParams(MATCH_PARENT, MATCH_PARENT))

        val margin = context.dp(10)
        val stats = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(context.dp(8), context.dp(7), context.dp(8), context.dp(7))
            background = context.panel(glass)
            addView(health, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
            addView(details, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply {
                topMargin = context.dp(4)
            })
        }
        stats.addView(coins, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
        val header = LinearLayout(context).apply { gravity = Gravity.TOP }
        header.addView(stats, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply {
            marginEnd = context.dp(6)
        })

        val tools = LinearLayout(context).apply { gravity = Gravity.END }
        listOf(
            context.gameButton("Колода", action = openDeck) to 64,
            context.gameButton("Карта", "Открыть карту маршрута", action = ::openMap) to 62,
            context.gameButton("⋮", "Профиль и помощь", size = 23f, action = openMenu) to 48
        ).forEachIndexed { index, (button, widthDp) ->
            tools.addView(button, LinearLayout.LayoutParams(context.dp(widthDp), context.dp(48)).apply {
                if (index > 0) marginStart = context.dp(4)
            })
        }
        header.addView(tools, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
        addView(header, LayoutParams(MATCH_PARENT, WRAP_CONTENT, Gravity.TOP).apply {
            topMargin = margin
            marginStart = margin
            marginEnd = margin
        })

        status.background = context.panel(glass)
        status.setPadding(context.dp(8), context.dp(5), context.dp(8), context.dp(5))
        status.maxLines = 2
        addView(status, LayoutParams(WRAP_CONTENT, WRAP_CONTENT, Gravity.TOP or Gravity.START).apply {
            topMargin = context.dp(63)
            marginStart = margin
            marginEnd = margin
        })

        val size = context.dp(52)
        val gap = context.dp(5)
        val arrows = FrameLayout(context)
        fun arrow(title: String, description: String, column: Int, row: Int, dx: Int, dy: Int) {
            val key = context.gameButton(title, description, Color.argb(111, 21, 17, 35), 26f) { move(dx, dy) }
            arrows.addView(key, LayoutParams(size, size, Gravity.TOP or Gravity.LEFT).apply {
                leftMargin = column * (size + gap)
                topMargin = row * (size + gap)
            })
        }
        arrow("↑", "Вверх", 1, 0, 0, -1)
        arrow("←", "Влево", 0, 1, -1, 0)
        arrow("↓", "Вниз", 1, 1, 0, 1)
        arrow("→", "Вправо", 2, 1, 1, 0)
        addView(arrows, LayoutParams(size * 3 + gap * 2, size * 2 + gap, Gravity.BOTTOM or Gravity.START).apply {
            marginStart = margin
            bottomMargin = margin
        })
        miniMap.background = context.panel(glass)
        miniMap.contentDescription = "Открыть карту маршрута"
        miniMap.setOnClickListener { openMap() }
        val mapSize = context.dp(if (resources.configuration.screenHeightDp < 450) 80 else 108)
        addView(miniMap, LayoutParams(mapSize, mapSize, Gravity.BOTTOM or Gravity.END).apply {
            marginEnd = margin
            bottomMargin = margin
        })
        update(initialState)
    }

    private fun openMap() {
        val dialog = Dialog(context)
        val content = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(context.dp(12), context.dp(12), context.dp(12), context.dp(12))
            setBackgroundColor(Color.rgb(13, 14, 23))
        }
        content.addView(context.label("Маршрут · Уровень ${currentState.getInt("level")}", 18f, gold, true))
        val overview = MapView(context, currentState, overview = true)
        content.addView(overview, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
        content.addView(context.label("Бирюзовая точка — ты · Красная — босс\nЗолотая линия — путь от входа · Ключ — золотая точка", 13f, pale))
        content.addView(context.gameButton("Вернуться", action = { dialog.dismiss() }),
            LinearLayout.LayoutParams(MATCH_PARENT, context.dp(48)).apply { topMargin = context.dp(8) })
        dialog.setContentView(content)
        dialog.show()
        dialog.window?.setLayout(MATCH_PARENT, MATCH_PARENT)
    }

    fun update(state: JSONObject) {
        currentState = state
        miniMap.update(state)
        map.update(state)
        health.text = "HP ${state.getInt("hp")}/${state.getInt("max_hp")}"
        val total = state.getInt("balance") + state.getInt("earnings")
        coins.text = "Монеты $total / ${state.getInt("rent")}"
        val levels = state.getInt("total_levels")
        val resourcesText = if (state.getBoolean("first_completed")) {
            "Ключи ${state.getInt("keys")}/$levels"
        } else {
            "ЕМ ${state.getInt("energy")}/${state.getInt("max_energy")}"
        }
        details.text = "Ур. ${state.getInt("level")} · $resourcesText"
        status.text = state.optString("message").ifBlank {
            if (state.optBoolean("need_key")) "Босс побеждён. Найди ключ уровня." else ""
        }
        status.visibility = if (status.text.isBlank()) GONE else VISIBLE
    }
}

/** Противник сверху, параметры героя и рука внизу — как в бою на компьютере. */
internal class BattleScreen(
    context: Context,
    state: JSONObject,
    previousHandScroll: Int,
    playCard: (Int) -> Unit,
    endTurn: () -> Unit,
    openMenu: () -> Unit
) : LinearLayout(context) {
    private val compact = resources.configuration.screenHeightDp < 450
    private val hand = HorizontalScrollView(context)
    val handScrollX get() = hand.scrollX
    val status = context.label(state.optString("message"), 12f, gold)

    init {
        orientation = VERTICAL
        val margin = context.dp(12)
        val opponent = state.getJSONObject("enemy")
        val isBoss = opponent.getBoolean("boss")
        val arena = FrameLayout(context).apply {
            background = GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.rgb(51, 26, 70), Color.rgb(37, 20, 54))
            )
        }
        addView(arena, LayoutParams(MATCH_PARENT, 0, 1f))
        val arenaContent = LinearLayout(context).apply {
            orientation = VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(margin, context.dp(9), margin, context.dp(6))
        }
        arena.addView(arenaContent, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))

        val opponentName = if (isBoss) "Босс" else "Враг"
        val hp = opponent.getInt("hp")
        val maxHp = opponent.getInt("max_hp")
        arenaContent.addView(context.label("$opponentName  $hp/$maxHp HP", 16f, if (isBoss) gold else pale, true))
        arenaContent.addView(healthBar(context, hp, maxHp, red), LayoutParams(context.dp(144), context.dp(7)).apply {
            topMargin = context.dp(5)
        })
        val effects = buildList {
            if (isBoss) add(if (opponent.optString("weakness") == "physical") "Слабость: физ. урон" else "Слабость: маг. урон")
            if (opponent.optInt("shield") > 0) add("Щит ${opponent.getInt("shield")}")
            if (opponent.optInt("vulnerability") > 0) add("Уязвимость ×${opponent.getInt("vulnerability")}")
        }
        if (effects.isNotEmpty()) {
            arenaContent.addView(context.label(effects.joinToString(" · "), 12f, gold).apply {
                gravity = Gravity.CENTER
                maxLines = if (compact) 1 else 2
                ellipsize = TextUtils.TruncateAt.END
            }, LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = context.dp(5) })
        }
        val portrait = ImageView(context).apply {
            setImageResource(opponent.enemyDrawable())
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = opponentName
            setPadding(0, context.dp(4), 0, context.dp(4))
        }
        arenaContent.addView(portrait, LayoutParams(context.dp(if (compact) 120 else 170), 0, 1f))
        arena.addView(context.gameButton("⋮", "Профиль и помощь", size = 23f, action = openMenu),
            FrameLayout.LayoutParams(context.dp(48), context.dp(48), Gravity.TOP or Gravity.END).apply {
                topMargin = context.dp(6)
                marginEnd = context.dp(6)
            })
        val log = state.getJSONArray("log")
        val messages = (0 until log.length()).map { log.getString(it) }
        val lastMessage = messages.lastOrNull().orEmpty()
        if (lastMessage.isNotEmpty()) {
            arenaContent.addView(context.label(lastMessage, 12f, dim).apply {
                gravity = Gravity.CENTER
                maxLines = if (compact) 1 else 2
                ellipsize = TextUtils.TruncateAt.END
                contentDescription = "$lastMessage. Открыть журнал боя"
                setPadding(context.dp(4), context.dp(6), context.dp(4), context.dp(6))
                setOnClickListener {
                    AlertDialog.Builder(context).setTitle("Журнал боя")
                        .setMessage(messages.joinToString("\n"))
                        .setPositiveButton("Закрыть", null).show()
                }
            }, LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }

        val lower = LinearLayout(context).apply {
            orientation = VERTICAL
            setBackgroundColor(Color.rgb(26, 26, 30))
            setPadding(margin, context.dp(8), margin, context.dp(9))
        }
        addView(lower, LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val controls = LinearLayout(context).apply { gravity = Gravity.CENTER_VERTICAL }
        lower.addView(controls, LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val player = LinearLayout(context).apply { orientation = VERTICAL }
        controls.addView(player, LayoutParams(0, WRAP_CONTENT, 1f).apply { marginEnd = context.dp(10) })
        val shield = state.getInt("shield")
        val health = "HP ${state.getInt("hp")}/${state.getInt("max_hp")}" + if (shield > 0) " · Щит $shield" else ""
        player.addView(context.label(health, 13f, pale, true))
        player.addView(healthBar(context, state.getInt("hp"), state.getInt("max_hp"), green),
            LayoutParams(MATCH_PARENT, context.dp(6)).apply { topMargin = context.dp(4) })

        val energy = state.getInt("energy")
        val maxEnergy = state.getInt("max_energy")
        val energyRow = LinearLayout(context).apply { gravity = Gravity.CENTER_VERTICAL }
        energyRow.addView(context.label("ЕМ $energy/$maxEnergy", 12f, cyan, true))
        energyRow.addView(EnergyPips(context, energy, maxEnergy),
            LayoutParams(0, context.dp(13), 1f).apply { marginStart = context.dp(8) })
        player.addView(energyRow, LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = context.dp(5) })
        controls.addView(context.gameButton("Конец хода", fill = Color.rgb(83, 67, 109), action = endTurn),
            LayoutParams(context.dp(112), context.dp(48)))

        status.visibility = if (status.text.isBlank()) GONE else VISIBLE
        lower.addView(status)
        lower.addView(context.label("Колода ${state.getInt("draw_count")}  ·  Сброс ${state.getInt("discard_count")}", 12f, dim),
            LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply {
                topMargin = context.dp(8)
                bottomMargin = context.dp(6)
            })
        hand.isHorizontalScrollBarEnabled = true
        hand.isFillViewport = true
        val cards = state.getJSONArray("hand")
        val row = LinearLayout(context).apply {
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(0, 0, 0, context.dp(4))
        }
        hand.addView(row, FrameLayout.LayoutParams(WRAP_CONTENT, MATCH_PARENT))
        lower.addView(hand, LayoutParams(MATCH_PARENT, context.dp(if (compact) 105 else 154)))
        val cardWidth = ((resources.configuration.screenWidthDp - 24 - 6 * 4) / 5).coerceIn(62, 108)
        for (index in 0 until cards.length()) {
            val card = cards.getJSONObject(index)
            row.addView(battleCard(context, card, playCard), LayoutParams(context.dp(cardWidth), MATCH_PARENT).apply {
                if (index > 0) marginStart = context.dp(6)
            })
        }
        if (cards.length() == 0) row.addView(context.label("Рука пуста", 14f, dim))
        if (previousHandScroll > 0) hand.post { hand.scrollTo(previousHandScroll, 0) }
    }

    private fun battleCard(context: Context, card: JSONObject, playCard: (Int) -> Unit): FrameLayout {
        val color = when (card.getString("rarity")) {
            "rare" -> Color.rgb(126, 171, 255)
            "epic" -> Color.rgb(202, 177, 255)
            "legendary" -> gold
            else -> dim
        }
        val playable = card.getBoolean("playable")
        val title = card.getString("title")
        val cost = card.getInt("cost")
        val description = card.getString("description")
        return FrameLayout(context).apply {
            background = context.panel(Color.rgb(33, 30, 42), radius = 7, stroke = color)
            foreground = RippleDrawable(ColorStateList.valueOf(Color.argb(75, 255, 255, 255)), null,
                context.panel(Color.WHITE, radius = 7))
            alpha = if (playable) 1f else .52f
            isFocusable = true
            contentDescription = "$title, $cost ЕМ. $description" + if (playable) "" else ". Недостаточно ЕМ"

            val art = ImageView(context).apply {
                setImageResource(runeImage(card.getString("image")))
                scaleType = ImageView.ScaleType.FIT_CENTER
                rotation = if (card.getBoolean("inverted")) 180f else 0f
            }
            addView(art, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT).apply {
                setMargins(context.dp(4), context.dp(12), context.dp(4), context.dp(22))
            })
            addView(context.label("$cost ЕМ", 11f, Color.rgb(21, 30, 36), true).apply {
                background = context.panel(cyan, radius = 5)
                setPadding(context.dp(4), context.dp(3), context.dp(4), context.dp(3))
            }, FrameLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT, Gravity.TOP or Gravity.START).apply {
                topMargin = context.dp(4)
                marginStart = context.dp(4)
            })
            addView(context.label(title.removePrefix("Руна ").removeSuffix(" (перев.)"), 11f, pale, true).apply {
                gravity = Gravity.CENTER
                maxLines = 1
                ellipsize = TextUtils.TruncateAt.END
            }, FrameLayout.LayoutParams(MATCH_PARENT, context.dp(22), Gravity.BOTTOM).apply {
                marginStart = context.dp(3)
                marginEnd = context.dp(3)
            })
            if (playable) setOnClickListener { playCard(card.getInt("index")) }
            setOnLongClickListener {
                AlertDialog.Builder(context).setTitle(title).setMessage("$cost ЕМ\n\n$description")
                    .setPositiveButton("Закрыть", null).show()
                true
            }
        }
    }
}

internal fun runeImage(key: String) = when (key) {
    "hagalaz" -> R.drawable.hagalaz
    "isa" -> R.drawable.isa
    "thurisaz" -> R.drawable.thurisaz
    "teivaz" -> R.drawable.teivaz
    "uruz" -> R.drawable.uruz
    "ansuz" -> R.drawable.ansuz
    else -> R.drawable.app_icon
}

private fun healthBar(context: Context, value: Int, limit: Int, color: Int) =
    ProgressBar(context, null, android.R.attr.progressBarStyleHorizontal).apply {
        max = limit.coerceAtLeast(1)
        progress = value.coerceIn(0, max)
        progressTintList = ColorStateList.valueOf(color)
        progressBackgroundTintList = ColorStateList.valueOf(Color.rgb(92, 48, 65))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }

private class EnergyPips(context: Context, private val current: Int, private val total: Int) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    init { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }

    override fun onDraw(canvas: Canvas) {
        val count = total.coerceIn(0, 10)
        if (count == 0 || width == 0 || height == 0) return
        val filled = ceil(current.coerceIn(0, total) * count.toDouble() / total).toInt()
        val step = minOf(context.dp(11).toFloat(), width.toFloat() / count)
        val radius = minOf(context.dp(3).toFloat(), step * .36f, height * .4f)
        for (index in 0 until count) {
            paint.color = if (index < filled) cyan else Color.rgb(84, 78, 94)
            canvas.drawCircle((index + .5f) * step, height / 2f, radius, paint)
        }
    }
}
