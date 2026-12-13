package ru.gamevvs.runelands

import android.app.Activity
import android.app.AlertDialog
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*
import org.json.JSONObject

/** Экраны Android. Все игровые решения принимает rune_game.mobile_api на Python. */
class MainActivity : Activity() {
    private val ink = Color.rgb(244, 239, 255)
    private val muted = Color.rgb(174, 167, 193)
    private val accent = Color.rgb(202, 177, 255)
    private val panel = Color.rgb(33, 29, 47)
    private lateinit var body: LinearLayout
    private lateinit var status: TextView
    private var screen = JSONObject().put("state", "auth").put("revision", 0)
    private var busy = false
    private val bridge get() = (application as GameApplication).bridge

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        render(screen)
        send("state")
    }

    /** Преобразует dp в пиксели с учётом плотности экрана. */
    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()

    /** Отправляет команду с версией экрана и показывает ответ Python. */
    private fun send(action: String, data: JSONObject = JSONObject()) {
        if (busy) return
        busy = true
        status.text = "Подождите…"
        data.put("revision", screen.optInt("revision"))
        bridge.send(action, data) { result, error ->
            if (isDestroyed) return@send
            busy = false
            if (result != null) render(result)
            else {
                status.text = "Действие не завершено"
                AlertDialog.Builder(this).setTitle("Не удалось выполнить действие")
                    .setMessage(error).setPositiveButton("Повторить") { _, _ -> send(action, data) }
                    .setNegativeButton("Закрыть", null).show()
            }
        }
    }

    /** Создаёт вертикальную группу элементов с внутренними отступами. */
    private fun column(parent: LinearLayout = body): LinearLayout = LinearLayout(this).also {
        it.orientation = LinearLayout.VERTICAL
        it.setPadding(dp(12), dp(12), dp(12), dp(12))
        parent.addView(it, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(12) })
    }

    /** Создаёт текст; заголовки получают больший размер и жирное начертание. */
    private fun text(value: String, size: Float = 16f, color: Int = ink, parent: LinearLayout = body): TextView =
        TextView(this).also {
            it.text = value; it.textSize = size; it.setTextColor(color)
            it.setPadding(0, dp(4), 0, dp(8))
            if (size >= 22f) it.setTypeface(null, Typeface.BOLD)
            parent.addView(it, LinearLayout.LayoutParams(-1, -2))
        }

    /** Скруглённая панель или рамка карты. */
    private fun background(border: Int = panel): GradientDrawable = GradientDrawable().apply {
        setColor(panel); cornerRadius = dp(16).toFloat(); setStroke(dp(1), border)
    }

    /** Создаёт достаточно большую для касания кнопку. */
    private fun button(label: String, parent: LinearLayout = body, enabled: Boolean = true, action: () -> Unit): Button =
        Button(this).also {
            it.text = label; it.isAllCaps = false; it.textSize = 16f
            it.setTextColor(ink); it.backgroundTintList = android.content.res.ColorStateList.valueOf(Color.rgb(82, 61, 117))
            it.isEnabled = enabled; it.minHeight = dp(52)
            it.setOnClickListener { if (!busy) action() }
            parent.addView(it, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(6) })
        }

    /** Полностью отображает снимок состояния, полученный от Python. */
    private fun render(state: JSONObject) {
        screen = state
        val scroll = ScrollView(this).apply {
            setBackgroundColor(Color.rgb(16, 15, 24)); isFillViewport = true
        }
        body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(16), dp(16), dp(16))
        }
        scroll.addView(body)
        scroll.setOnApplyWindowInsetsListener { view, insets ->
            view.setPadding(insets.systemWindowInsetLeft, insets.systemWindowInsetTop,
                insets.systemWindowInsetRight, insets.systemWindowInsetBottom)
            insets
        }
        setContentView(scroll)
        scroll.requestApplyInsets()
        text("РУНИЧЕСКИЕ ЗЕМЛИ", 12f, accent)
        status = text(state.optString("message").ifBlank { "Прогресс сохраняется автоматически" }, 13f, muted)
        val current = state.getString("state")
        if (current == "auth") { authScreen(); return }
        text("${state.getString("username")} · Побед: ${state.getInt("wins")} · Уровень: ${state.getInt("level")}", 13f, muted)
        when (current) {
            "explore" -> exploreScreen()
            "combat" -> combatScreen()
            "reward" -> rewardScreen()
            "boss_reward" -> bossRewardScreen()
            "deck" -> deckScreen()
            "gameover" -> gameoverScreen()
        }
        button("Профиль и помощь") { menu() }
    }

    /** Локальная регистрация и вход: проверка пароля выполняется Python/SQLite. */
    private fun authScreen() {
        text("Твой следующий ход", 30f)
        text("Исследуй комнаты, собирай руны и побеждай боссов.", 16f, muted)
        val card = column().apply { background = background() }
        text("Войти в игру", 22f, parent = card)
        val login = EditText(this).apply {
            hint = "Логин"; setSingleLine(); setTextColor(ink); setHintTextColor(muted)
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            maxLines = 1; minHeight = dp(52)
        }
        val password = EditText(this).apply {
            hint = "Пароль"; setSingleLine(); setTextColor(ink); setHintTextColor(muted)
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            minHeight = dp(52)
        }
        card.addView(login); card.addView(password)
        fun credentials() = JSONObject().put("username", login.text.toString()).put("password", password.text.toString())
        button("Продолжить", card) { send("login", credentials()) }
        button("Создать профиль", card) { send("register", credentials()) }
        text("Логин: 3–32 символа. Пароль: 4–128 символов.\nПрофиль хранится только на этом устройстве. Аккаунты компьютерной версии сюда не переносятся.", 14f, muted)
    }

    /** Показывает здоровье, энергию и щит без расчёта их значений. */
    private fun playerStats() {
        val card = column().apply { background = background() }
        text("HP ${screen.getInt("hp")} / ${screen.getInt("max_hp")}    ·    Щит ${screen.getInt("shield")}", 18f, parent = card)
        ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).also {
            it.max = screen.getInt("max_hp"); it.progress = screen.getInt("hp")
            it.progressTintList = android.content.res.ColorStateList.valueOf(Color.rgb(143, 211, 171))
            card.addView(it, LinearLayout.LayoutParams(-1, dp(10)))
        }
        text("Энергия ${screen.getInt("energy")} / ${screen.getInt("max_energy")} ЕМ", 14f, accent, card)
    }

    /** Карта комнаты и четыре сенсорные кнопки перемещения. */
    private fun exploreScreen() {
        text("Исследование", 28f)
        playerStats()
        body.addView(MapView(this, screen), LinearLayout.LayoutParams(-1, -2))
        val enemies = screen.getJSONArray("enemies").length()
        text("Врагов в комнате: $enemies. Золотая рамка — босс.", 13f, muted)
        val controls = column()
        val up = LinearLayout(this).apply { gravity = Gravity.CENTER }
        controls.addView(up)
        button("↑", up) { move(0, -1) }.layoutParams = LinearLayout.LayoutParams(dp(80), dp(54))
        val row = LinearLayout(this).apply { gravity = Gravity.CENTER }
        controls.addView(row)
        for ((label, delta) in listOf("←" to Pair(-1, 0), "↓" to Pair(0, 1), "→" to Pair(1, 0))) {
            button(label, row) { move(delta.first, delta.second) }.layoutParams = LinearLayout.LayoutParams(dp(80), dp(54))
        }
        button("Колода · ${screen.getInt("deck_count")} карт") { send("deck") }
        button("Новая комната") { send("room") }
        if (screen.optBoolean("pending_boss")) text("В следующей комнате появится босс.", 14f, accent)
    }

    /** Только направление: стены и встречу с врагом проверяет Python. */
    private fun move(dx: Int, dy: Int) = send("move", JSONObject().put("dx", dx).put("dy", dy))

    /** Экран боя, включая прокручиваемую руку любой длины. */
    private fun combatScreen() {
        val enemy = screen.getJSONObject("enemy")
        text(if (enemy.getBoolean("boss")) "Бой с боссом" else "Встреча с врагом", 28f)
        val opponent = column().apply { background = background() }
        text("Противник · HP ${enemy.getInt("hp")} / ${enemy.getInt("max_hp")}", 22f, parent = opponent)
        ImageView(this).also {
            it.setImageResource(R.drawable.enemy); it.contentDescription = "Противник"
            opponent.addView(it, LinearLayout.LayoutParams(-1, dp(90)))
        }
        text("Щит: ${enemy.getInt("shield")} · Уязвимость: ${enemy.getInt("vulnerability")}", 14f, muted, opponent)
        if (enemy.getBoolean("boss")) {
            val weakness = if (enemy.getString("weakness") == "physical") "физическому" else "магическому"
            text("Слабость к $weakness урону", 14f, accent, opponent)
        }
        playerStats()
        text("Твоя рука", 22f)
        text("Колода: ${screen.getInt("draw_count")} · Сброс: ${screen.getInt("discard_count")}", 13f, muted)
        cardRow(screen.getJSONArray("hand"), "Разыграть", true) { card ->
            send("play", JSONObject().put("index", card.getInt("index")))
        }
        button("Закончить ход") { send("end_turn") }
        val log = screen.getJSONArray("log")
        text((0 until log.length()).joinToString("\n") { log.getString(it) }, 14f, muted)
    }

    /** Показывает три уже выбранные Python карты; здесь случайного выбора нет. */
    private fun rewardScreen() {
        text("Победа!", 30f)
        text("Выбери одну руну для колоды.", 16f, muted)
        cardRow(screen.getJSONArray("cards"), "Забрать", false) { card ->
            send("reward", JSONObject().put("index", card.getInt("index")))
        }
    }

    /** Предлагает постоянные улучшения после босса. */
    private fun bossRewardScreen() {
        text("Босс побеждён", 30f)
        text("Выбери одно постоянное улучшение.", 16f, muted)
        val options = screen.getJSONArray("options")
        for (i in 0 until options.length()) {
            val option = options.getJSONObject(i)
            val card = column().apply { background = background(accent) }
            text(option.getString("title"), 22f, parent = card)
            text(option.getString("description"), 16f, muted, card)
            button("Выбрать", card) { send("reward", JSONObject().put("index", option.getInt("index"))) }
        }
    }

    /** Удаление одной копии с подтверждением, чтобы избежать случайного касания. */
    private fun deckScreen() {
        text("Твоя колода", 28f)
        text("Можно убрать лишние руны. Хотя бы одна карта должна остаться.", 15f, muted)
        button("Вернуться к карте") { send("back") }
        cardRow(screen.getJSONArray("cards"), "Убрать копию", false) { card ->
            AlertDialog.Builder(this).setTitle("Убрать карту?")
                .setMessage(card.getString("title"))
                .setPositiveButton("Убрать") { _, _ -> send("remove", JSONObject().put("key", card.getJSONArray("key"))) }
                .setNegativeButton("Оставить", null).show()
        }
    }

    /** Рисует карточки, выбирает локальную картинку и назначает обработчик кнопки. */
    private fun cardRow(cards: org.json.JSONArray, label: String, checkEnergy: Boolean, onClick: (JSONObject) -> Unit) {
        val scroll = HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = true }
        val row = LinearLayout(this)
        scroll.addView(row)
        body.addView(scroll, LinearLayout.LayoutParams(-1, -2))
        val resourcesByKey = mapOf("hagalaz" to R.drawable.hagalaz, "isa" to R.drawable.isa,
            "thurisaz" to R.drawable.thurisaz, "teivaz" to R.drawable.teivaz,
            "uruz" to R.drawable.uruz, "ansuz" to R.drawable.ansuz)
        val colors = mapOf("common" to muted, "rare" to Color.rgb(126, 171, 255),
            "epic" to accent, "legendary" to Color.rgb(238, 197, 107))
        for (i in 0 until cards.length()) {
            val card = cards.getJSONObject(i)
            val column = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(dp(12), dp(12), dp(12), dp(12))
                background = background(colors[card.getString("rarity")] ?: muted)
            }
            row.addView(column, LinearLayout.LayoutParams(dp(184), -2).apply { rightMargin = dp(12); bottomMargin = dp(12) })
            text("${card.getInt("cost")} ЕМ", 16f, accent, column)
            ImageView(this).also {
                it.setImageResource(resourcesByKey[card.getString("image")] ?: R.drawable.app_icon)
                it.rotation = if (card.getBoolean("inverted")) 180f else 0f
                it.scaleType = ImageView.ScaleType.FIT_CENTER
                it.contentDescription = card.getString("title")
                column.addView(it, LinearLayout.LayoutParams(-1, dp(140)))
            }
            text(card.getString("title"), 17f, parent = column).minHeight = dp(56)
            text(card.getString("description"), 14f, muted, column).minHeight = dp(76)
            if (card.has("count")) text("Копий: ${card.getInt("count")}", 14f, accent, column)
            button(label, column, !checkEnergy || card.getBoolean("playable")) { onClick(card) }
        }
    }

    /** Экран поражения не стирает аккаунт; новый забег требует нажатия кнопки. */
    private fun gameoverScreen() {
        text("Забег окончен", 30f)
        text("Побед: ${screen.getInt("wins")}. Можно попробовать другую колоду.", 16f, muted)
        button("Начать новый забег") { send("restart") }
    }

    /** Профиль, краткое управление и подтверждённый сброс забега. */
    private fun menu() {
        AlertDialog.Builder(this).setTitle("Профиль и помощь")
            .setItems(arrayOf("Как играть", "Выйти из профиля", "Начать заново")) { _, item ->
                when (item) {
                    0 -> AlertDialog.Builder(this).setTitle("Как играть")
                        .setMessage("Стрелки перемещают героя по клеткам. Встреча с врагом начинает бой.\n\nРазыгрывай руны, пока хватает ЕМ. Кнопка конца хода передаёт ход врагу и обновляет руку. Руку можно прокручивать вбок.\n\nПосле победы выбери награду. Комнату можно сменить в любой момент вне боя. Босс появляется в новой комнате после каждых 15 побед.\n\nКаждое действие автоматически сохраняется на этом устройстве.")
                        .setPositiveButton("Понятно", null).show()
                    1 -> send("logout")
                    2 -> AlertDialog.Builder(this).setTitle("Начать заново?")
                        .setMessage("Текущий забег и его улучшения будут сброшены. Профиль останется.")
                        .setPositiveButton("Начать") { _, _ -> send("restart") }
                        .setNegativeButton("Отмена", null).show()
                }
            }.show()
    }

    @Deprecated("Legacy back callback for native Activity")
    override fun onBackPressed() {
        if (screen.optString("state") == "deck") send("back")
        else if (screen.optString("state") == "auth") super.onBackPressed()
        else menu()
    }
}
