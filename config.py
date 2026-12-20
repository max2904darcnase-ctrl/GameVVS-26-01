# config.py
TILE_SIZE = 64
SCREEN_WIDTH = int(TILE_SIZE * 16)   # виртуальный размер игры (не окна!)
SCREEN_HEIGHT = int(TILE_SIZE * 9)
FPS = 60

# Масштабирование: реальное окно -> виртуальный холст (letterbox).
# Обновляются из main.py при изменении размера окна.
SCALE_X = 1.0
SCALE_Y = 1.0
OFFSET_X = 0   # смещение холста внутри окна (чёрные полосы слева/сверху)
OFFSET_Y = 0


def to_virtual(pos):
    """Клик из координат окна -> координаты виртуального холста."""
    return (int((pos[0] - OFFSET_X) * SCALE_X),
            int((pos[1] - OFFSET_Y) * SCALE_Y))


COLORS = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "gray": (50, 50, 50),
    "red": (200, 50, 50),
    "green": (50, 200, 50),
    "yellow": (255, 255, 0),
    "orange": (255, 165, 0),
    "cyan": (0, 255, 255),
    "lightgray": (200, 200, 200),
    "blue": (60, 90, 200),
    "purple": (150, 60, 200),
    "gold": (230, 180, 40),
}

# Размер картинки руны (целые числа — дробный размер падает в pygame.Surface)
CARD_IMG_W = 65
CARD_IMG_H = 104

# Механика
BASE_EM = 4
PLAYER_MAX_HP = 100
PLAYER_SPEED = TILE_SIZE
HAND_DRAW_COUNT = 5
ENEMY_MAX_HP = 80
ENEMY_ATTACK = 10
VULNERABILITY_MULT = 0.2   # +20% урона за наложение уязвимости

RARITY_ORDER = ["common", "rare", "epic", "legendary"]
RARITY_NAMES = {
    "common": "Обычная",
    "rare": "Редкая",
    "epic": "Эпическая",
    "legendary": "Легендарная",
}
RARITY_COLORS = {
    "common": "lightgray",
    "rare": "blue",
    "epic": "purple",
    "legendary": "gold",
}
# Шансы награды в процентах
REWARD_CHANCES = [("common", 55), ("rare", 25), ("epic", 13), ("legendary", 7)]

# ---------- Босс ----------
BOSS_AFTER_BATTLES = 15     # босс появляется после каждых 15 побед
BOSS_MAX_HP = 400
BOSS_ATTACK = 18
BOSS_SPECIAL_ATTACK = 35
BOSS_SPECIAL_EVERY = 5      # спец-атака каждый 5-й ход босса
BOSS_WEAKNESS_MULT = 0.3    # +30% урона по слабости
BOSS_PHASE2_HP = 0.25       # порог второй фазы: 25% ХП
BOSS_PHASE2_SHIELD = 15     # щит за каждый ход во 2-й фазе
BOSS_PHASE2_BONUS = 5       # доп. урон атак во 2-й фазе
ATTACK_DEBUFF = 0.1         # -10% к атакам игрока (дебаф спец-атаки)
ATTACK_DEBUFF_TURNS = 2     # длительность дебафа

# ---------- Усиление врагов после боссов ----------
ENEMY_SCALE_HP = 0.5        # +50% макс. ХП за каждого убитого босса
ENEMY_SCALE_ATK = 0.3       # +30% атаки за каждого убитого босса
ENEMY_BASE_COUNT = 10       # врагов в комнате до первого босса
ENEMY_COUNT_PER_LEVEL = 1   # +1 враг за каждый уровень сложности
ENEMY_MAX_COUNT = 15
BOSS_SCALE_HP = 0.5         # боссы тоже крепнут: +50% ХП за уровень

# ---------- Лабиринт ----------
MAZE_COLS = 22              # клеток лабиринта по горизонтали
MAZE_ROWS = 22              # клеток лабиринта по вертикали
VIEW_TILES = 5              # обзор камеры: 5x5 клеток вокруг игрока
FOG_DIM_ALPHA = 150         # затемнение исследованных клеток вне обзора
MINIMAP_CELL = 4            # размер клетки на миникарте, пикселей
BIGMAP_CELL = 14            # размер клетки на большой карте маршрута

# ---------- Уровни и концовки ----------
TOTAL_LEVELS = 3            # уровней (и мастер-ключей) в кибертюрьме
