package ru.gamevvs.runelands

import com.chaquo.python.android.PyApplication

/** Живёт дольше Activity: поворот экрана не создаёт новый забег. */
class GameApplication : PyApplication() {
    val bridge: GameBridge by lazy { GameBridge(this) }
}
