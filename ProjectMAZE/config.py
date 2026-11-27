# config.py
a = 64
TILE_SIZE = a
SCREEN_WIDTH = a*20
SCREEN_HEIGHT = a*12
FPS = 60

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

# Размер картинки руны
CARD_IMG_W = 10*6.5
CARD_IMG_H = 16*6.5

# Механика
BASE_EM = 4
PLAYER_MAX_HP = 100
PLAYER_SPEED = a
HAND_DRAW_COUNT = 5
ENEMY_MAX_HP = 80
ENEMY_ATTACK = 10
VULNERABILITY_MULT = 0.2   # +20% урона за наложение уязвимости

# Цена легендарной руны Тейваз (в спеке не задана — меняй тут)
TEIVAZ_COST = 2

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
