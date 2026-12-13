package ru.gamevvs.runelands

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.chaquo.python.Python
import org.json.JSONObject
import java.util.concurrent.Executors

/** Последовательно вызывает Python в рабочем потоке, не блокируя интерфейс. */
class GameBridge(context: Context) {
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private val databasePath = context.getDatabasePath("rune_mobile.db").also {
        it.parentFile?.mkdirs()
    }.absolutePath
    private var game: com.chaquo.python.PyObject? = null

    fun send(action: String, payload: JSONObject, callback: (JSONObject?, String?) -> Unit) {
        worker.execute {
            try {
                val engine = game ?: Python.getInstance().getModule("mobile_api")
                    .callAttr("MobileGame", databasePath).also { game = it }
                val result = JSONObject(engine.callAttr("command_json", action, payload.toString()).toString())
                main.post { callback(result, null) }
            } catch (error: Exception) {
                android.util.Log.e("RuneLands", "Python command failed: $action", error)
                main.post { callback(null, "Не удалось выполнить действие. Повтори попытку.\n${error.javaClass.simpleName}") }
            }
        }
    }
}
