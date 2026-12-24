package ru.gamevvs.runelands

import android.app.Activity
import android.app.AlertDialog
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.view.WindowInsets
import android.widget.*
import org.json.JSONObject

/** Экраны Android. Все игровые решения принимает mobile_api на Python. */
class MainActivity : Activity() {
    private val ink = Color.rgb(244, 239, 255)
    private val muted = Color.rgb(174, 167, 193)
    private val accent = Color.rgb(202, 177, 255)
    private val panel = Color.rgb(33, 29, 47)
    private lateinit var body: LinearLayout
    private lateinit var status: TextView
    private var screen = JSONObject().put("state", "auth").put("revision", 0)
    private var busy = false
    private var exploration: ExploreScreen? = null
    private var battle: BattleScreen? = null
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
            if (result != null) render(result, keepHandPosition = action == "play")
            else {
                status.text = "Действие не завершено"
                status.visibility = View.VISIBLE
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

    /** Оставляет карту и управление на месте при обычном шаге. */
    private fun render(state: JSONObject, keepHandPosition: Boolean = false) {
        screen = state
        when (val current = state.getString("state")) {
            "explore" -> {
                battle = null
                val existing = exploration
                if (existing != null) {
                    existing.update(state)
                } else {
                    val map = ExploreScreen(this, state, ::move, { send("deck") }, ::menu)
                    exploration = map
                    status = map.status
                    placeScreen(map)
                }
            }
            "combat" -> {
                exploration = null
                val handPosition = if (keepHandPosition) battle?.handScrollX ?: 0 else 0
                val arena = BattleScreen(this, state, handPosition, { index ->
                    send("play", JSONObject().put("index", index))
                }, { send("end_turn") }, ::menu)
                battle = arena
                status = arena.status
                placeScreen(arena)
            }
            else -> {
                exploration = null
                battle = null
                renderMenuScreen(state, current)
            }
        }
    }

    /** Даёт экрану всё пространство между системными панелями Android. */
    private fun placeScreen(content: View) {
        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.rgb(13, 14, 23))
            addView(content, FrameLayout.LayoutParams(-1, -1))
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            root.setOnApplyWindowInsetsListener { view, insets ->
                val safe = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
                insets
            }
        }
        setContentView(root)
        root.requestApplyInsets()
    }

    private fun renderMenuScreen(state: JSONObject, current: String) {
        val scroll = ScrollView(this).apply {
            setBackgroundColor(Color.rgb(16, 15, 24))
            isFillViewport = true
        }
        body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(16), dp(16), dp(16))
        }
        scroll.addView(body)
        placeScreen(scroll)
        text("РУНИЧЕСКИЕ ЗЕМЛИ", 12f, accent)
        status = text(state.optString("message").ifBlank { "Прогресс сохраняется автоматически" }, 13f, muted)
        if (current == "auth") {
            authScreen()
            return
        }
        text("${state.getString("username")} · Побед: ${state.getInt("wins")} · Уровень: ${state.getInt("level")}", 13f, muted)
        when (current) {
            "reward" -> rewardScreen()
            "boss_reward" -> bossRewardScreen()
            "deck" -> deckScreen()
            "gameover" -> gameoverScreen()
            "ending", "true_ending" -> endingScreen()
        }
        button("Профиль и помощь") { menu() }
    }

    /** Локальная регистрация и вход: проверка пароля выполняется Python/SQLite. */
    private fun authScreen() {
        text("Твой следующий ход", 30f)
        text("Найди выход из трёх лабиринтов и победи их боссов.", 16f, muted)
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

    /** Только направление: стены и встречу с врагом проверяет Python. */
    private fun move(dx: Int, dy: Int) = send("move", JSONObject().put("dx", dx).put("dy", dy))

    /** Показывает три уже выбранные Python карты; здесь случайного выбора нет. */
    private fun rewardScreen() {
        text("Победа!  +${screen.getInt("pay")} монет", 24f)
        text("Выбери одну руну для колоды.", 16f, muted)
        cardRow(screen.getJSONArray("cards"), "Забрать") { card ->
            send("reward", JSONObject().put("index", card.getInt("index")))
        }
    }

    /** Предлагает постоянные улучшения после босса. */
    private fun bossRewardScreen() {
        text("Босс побеждён  +${screen.getInt("pay")} монет", 23f)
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
        cardRow(screen.getJSONArray("cards"), "Убрать копию") { card ->
            AlertDialog.Builder(this).setTitle("Убрать карту?")
                .setMessage(card.getString("title"))
                .setPositiveButton("Убрать") { _, _ -> send("remove", JSONObject().put("key", card.getJSONArray("key"))) }
                .setNegativeButton("Оставить", null).show()
        }
    }

    /** Рисует карточки, выбирает локальную картинку и назначает обработчик кнопки. */
    private fun cardRow(cards: org.json.JSONArray, label: String, onClick: (JSONObject) -> Unit) {
        val scroll = HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = true }
        val row = LinearLayout(this)
        scroll.addView(row)
        body.addView(scroll, LinearLayout.LayoutParams(-1, -2))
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
                it.setImageResource(runeImage(card.getString("image")))
                it.rotation = if (card.getBoolean("inverted")) 180f else 0f
                it.scaleType = ImageView.ScaleType.FIT_CENTER
                it.contentDescription = card.getString("title")
                column.addView(it, LinearLayout.LayoutParams(-1, dp(140)))
            }
            text(card.getString("title"), 17f, parent = column).minHeight = dp(56)
            text(card.getString("description"), 14f, muted, column).minHeight = dp(76)
            if (card.has("count")) text("Копий: ${card.getInt("count")}", 14f, accent, column)
            button(label, column) { onClick(card) }
        }
    }

    /** Экран поражения не стирает аккаунт; новый забег требует нажатия кнопки. */
    private fun gameoverScreen() {
        text("Забег окончен", 30f)
        text("Побед: ${screen.getInt("wins")}. Можно попробовать другую колоду.", 16f, muted)
        text("За смену заработано: ${screen.getInt("earnings")} · Сохранено 5%: ${screen.getInt("kept")}", 15f)
        text("Баланс после смерти: ${screen.getInt("balance")}", 16f)
        button("Начать новый забег") { send("restart") }
    }

    private fun endingScreen() {
        text(screen.getString("title"), 28f)
        text("За смену: +${screen.getInt("earnings")} · За комнату: −${screen.getInt("rent")}", 16f)
        val balance = screen.getInt("balance")
        text(if (balance < 0) "Долг за жильё: ${-balance}" else "Осталось монет: $balance", 17f)
        val story = screen.getJSONArray("story")
        for (i in 0 until story.length()) text(story.getString(i), 16f)
        button(screen.getString("button")) { send("restart") }
    }

    /** Профиль, краткое управление и подтверждённый сброс забега. */
    private fun menu() {
        val name = screen.optString("username")
        val wins = screen.optInt("wins")
        AlertDialog.Builder(this).setTitle("$name · Побед: $wins")
            .setItems(arrayOf("Как играть", "Выйти из профиля", "Начать заново")) { _, item ->
                when (item) {
                    0 -> AlertDialog.Builder(this).setTitle("Как играть")
                        .setMessage("Стрелки перемещают героя через открытые проходы. Встреча с врагом начинает бой.\n\nКоснись карты, чтобы разыграть её. Зажми карту, чтобы прочитать её эффект. Кнопка конца хода передаёт ход врагу и обновляет руку. Руку можно прокручивать вбок.\n\nНа карте видны исследованные пути и маршрут от входа. Красная точка отмечает обнаруженного босса. Перед боем с боссом здоровье восстановится. После победы выбери улучшение. На втором прохождении ищи золотой ключ на каждом уровне.\n\nЗа мобов платят 10, 15 и 20 монет по этажам. За босса — втрое больше. После трёх этажей за комнату спишут ${screen.getInt("rent")} монет. Долг переносится. При гибели или сбросе останется 5% заработка смены.\n\nКаждое действие автоматически сохраняется на этом устройстве.")
                        .setPositiveButton("Понятно", null).show()
                    1 -> send("logout")
                    2 -> AlertDialog.Builder(this).setTitle("Начать заново?")
                        .setMessage("Герой начнёт с первого уровня со стартовой колодой. Найденные ключи и 5% заработка смены сохранятся.")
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
