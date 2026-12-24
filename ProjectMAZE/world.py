# world.py
import os
import pygame
from actors import Enemy as EnemyModel
from config import COLORS, TILE_SIZE, FOG_DIM_ALPHA, ENEMY_BASE_COUNT
from boss import Boss
from maze import Maze

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

FLOOR_IMG = None
WALL_IMG = None
KEY_IMG = None

def load_key_img():
    """Пиксельный золотой ключ (простая отрисовка)."""
    global KEY_IMG
    if KEY_IMG is None:
        img = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        g = COLORS["gold"]
        cx, cy = TILE_SIZE // 2, TILE_SIZE // 2
        pygame.draw.circle(img, g, (cx, cy - 10), 11, 5)          # кольцо
        pygame.draw.line(img, g, (cx, cy), (cx, TILE_SIZE - 12), 5)   # стержень
        pygame.draw.line(img, g, (cx, TILE_SIZE - 12), (cx + 11, TILE_SIZE - 12), 5)
        pygame.draw.line(img, g, (cx, TILE_SIZE - 22), (cx + 9, TILE_SIZE - 22), 5)
        KEY_IMG = img
    return KEY_IMG

def _load_tiles():
    """Грузим текстуры пола и стен один раз при первом обращении."""
    global FLOOR_IMG, WALL_IMG
    if FLOOR_IMG is not None:
        return
    for name, attr in (("floor.png", "FLOOR_IMG"), ("wall.png", "WALL_IMG")):
        path = os.path.join(ASSETS_DIR, name)
        img = None
        if os.path.isfile(path):
            try:
                img = pygame.image.load(path).convert_alpha()
                img = pygame.transform.scale(img, (TILE_SIZE, TILE_SIZE))
            except pygame.error:
                img = None
        if img is None:   # заглушка
            img = pygame.Surface((TILE_SIZE, TILE_SIZE))
            if name == "floor.png":
                img.fill((30, 30, 45))
                # лёгкая клетка-текстура
                pygame.draw.rect(img, (40, 40, 58), (0, 0, TILE_SIZE, TILE_SIZE), 1)
            else:
                img.fill(COLORS["gray"])
                # «кирпичи», чтобы стена не была мёртвым пятном
                for yy in range(0, TILE_SIZE, 16):
                    pygame.draw.line(img, (70, 70, 70), (0, yy), (TILE_SIZE, yy))
                pygame.draw.line(img, (70, 70, 70), (TILE_SIZE // 2, 0),
                                 (TILE_SIZE // 2, TILE_SIZE))
        if attr == "FLOOR_IMG":
            FLOOR_IMG = img
        else:
            WALL_IMG = img


class Enemy(pygame.sprite.Sprite, EnemyModel):
    def __init__(self, x, y, hp=None, attack=None):
        pygame.sprite.Sprite.__init__(self)
        EnemyModel.__init__(self, x, y, hp, attack)

        img = None
        path = os.path.join(ASSETS_DIR, "enemy.png")
        if os.path.isfile(path):
            try:
                img = pygame.image.load(path).convert_alpha()
                img = pygame.transform.scale(img, (TILE_SIZE, TILE_SIZE))
            except pygame.error:
                img = None
        if img is None:
            img = pygame.Surface((TILE_SIZE, TILE_SIZE))
            img.fill(COLORS["red"])
        self.image = img
        self.rect = self.image.get_rect(topleft=(x, y))


class World(Maze):
    """Спрайты, коллизии и отрисовка общего лабиринта для Pygame."""

    def __init__(self, tile_size, player_start_cell=(0, 0),
                 enemy_scale=1.0, enemy_count=ENEMY_BASE_COUNT, boss_level=0,
                 key_cell=None, maze_json=None, boss_done=False):
        super().__init__(tile_size, player_start_cell, enemy_scale, enemy_count,
                         boss_level, key_cell, maze_json)
        self._build_wall_rects()
        self.enemies = pygame.sprite.Group()
        for cx, cy, hp, attack in self.enemy_spawns():
            self.enemies.add(Enemy(*self.cell_px(cx, cy), hp=hp, attack=attack))
        if not boss_done:
            self.enemies.add(Boss(*self.cell_px(*self.exit_cell), level=boss_level))

    def _build_wall_rects(self):
        """Стены — прямоугольники: соседние тайлы в строке объединяем в один rect."""
        T = self.tile_size
        self.walls = []
        for ty in range(self.grid_h):
            run_start = None
            for tx in range(self.grid_w + 1):
                is_wall = tx < self.grid_w and self.grid[ty][tx]
                if is_wall and run_start is None:
                    run_start = tx
                elif not is_wall and run_start is not None:
                    self.walls.append(pygame.Rect(run_start * T, ty * T,
                                                  (tx - run_start) * T, T))
                    run_start = None

    def key_image(self):
        return load_key_img()

    # ---------- отрисовка ----------
    _DIM = None

    def _dim_tile(self):
        """Полупрозрачная затемняющая плитка для тумана войны."""
        if World._DIM is None or World._DIM.get_width() != self.tile_size:
            World._DIM = pygame.Surface((self.tile_size, self.tile_size),
                                        pygame.SRCALPHA)
            World._DIM.fill((0, 0, 0, FOG_DIM_ALPHA))
        return World._DIM

    def draw(self, screen, cam=(0, 0), visible=None, view_off=(0, 0)):
        """Рисуем только исследованные тайлы, смещённые камерой.

        visible — тайлы текущего обзора (полная яркость);
        остальные исследованные — затемнены; неисследованные — туман (чёрное).
        """
        _load_tiles()
        T = self.tile_size
        ox = view_off[0] - cam[0]
        oy = view_off[1] - cam[1]
        sw, sh = screen.get_size()
        dim = self._dim_tile()
        for ty in range(self.grid_h):
            y = ty * T + oy
            if y + T < 0 or y > sh:
                continue
            row = self.grid[ty]
            for tx in range(self.grid_w):
                if (tx, ty) not in self.seen:
                    continue
                x = tx * T + ox
                if x + T < 0 or x > sw:
                    continue
                screen.blit(WALL_IMG if row[tx] else FLOOR_IMG, (x, y))
                if visible is not None and (tx, ty) not in visible:
                    screen.blit(dim, (x, y))
