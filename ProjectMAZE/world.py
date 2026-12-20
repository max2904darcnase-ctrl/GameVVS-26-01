# world.py
import os
import random
import pygame
from config import (COLORS, TILE_SIZE, ENEMY_MAX_HP, ENEMY_ATTACK,
                    MAZE_COLS, MAZE_ROWS, VIEW_TILES, FOG_DIM_ALPHA,
                   ENEMY_BASE_COUNT)
from boss import Boss
from collections import deque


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


class Enemy(pygame.sprite.Sprite):
    def __init__(self, x, y, hp=None, attack=None):
        super().__init__()
        self.max_hp = hp if hp is not None else ENEMY_MAX_HP
        self.hp = self.max_hp
        self.attack = attack if attack is not None else ENEMY_ATTACK
        self.vulnerability = 0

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

    def take_damage(self, amount, dmg_type=None):
        # dmg_type игнорируется: слабость есть только у босса
        self.hp -= amount


DIRS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


class World:
    """Лабиринт по алгоритму Уилсона (loop-erased random walk).

    Логический лабиринт — MAZE_COLS x MAZE_ROWS клеток. На тайловой сетке
    клетки стоят на нечётных индексах, стены между ними — на чётных.
    Алгоритм даёт равномерное остовное дерево: все лабиринты равновероятны.
    """

    def __init__(self, tile_size, player_start_cell=(0, 0),
                 enemy_scale=1.0, enemy_count=ENEMY_BASE_COUNT, boss_level=0,
                 key_cell=None, maze_json=None, boss_done=False):
        self.tile_size = tile_size
        self.cols = MAZE_COLS
        self.rows = MAZE_ROWS
        self.grid_w = self.cols * 2 + 1
        self.grid_h = self.rows * 2 + 1
        self.width = self.grid_w * tile_size
        self.height = self.grid_h * tile_size
        self.enemy_scale = enemy_scale
        self.enemy_count = enemy_count
        self.boss_level = boss_level
        self.start_cell = tuple(player_start_cell)

        self.walls = []        # прямоугольники стен (коллизии + отрисовка)
        self.walkable = set()  # проходимые тайлы
        self.seen = set()      # исследованные тайлы (туман войны)
        self.enemies = pygame.sprite.Group()

        if maze_json and len(maze_json) == (self.cols * 2 + 1) * (self.rows * 2 + 1):
            self._load_maze_json(maze_json)      # восстанавливаем сохранённый лабиринт
        else:
            self._generate_maze()
        self._build_wall_rects()
        self.exit_cell = self._farthest_cell()   # выход уровня = дальняя клетка
        self._place_enemies()
        if not boss_done:                        # убитый босс не возрождается
            self._place_boss()
        self.key_cell = tuple(key_cell) if key_cell else None

    # ---------- генерация лабиринта ----------
    def _generate_maze(self):
        gw, gh = self.grid_w, self.grid_h
        grid = [[True] * gw for _ in range(gh)]   # True — стена
        visited = [[False] * self.cols for _ in range(self.rows)]

        def carve(cx, cy):
            grid[cy * 2 + 1][cx * 2 + 1] = False

        # 1) случайная стартовая клетка
        sx, sy = random.randrange(self.cols), random.randrange(self.rows)
        visited[sy][sx] = True
        carve(sx, sy)
        remaining = self.cols * self.rows - 1

        # 2) пока есть непосещённые клетки
        while remaining:
            while True:
                x, y = random.randrange(self.cols), random.randrange(self.rows)
                if not visited[y][x]:
                    break
            # случайное блуждание, пока не попадём в посещённую клетку
            path = [(x, y)]
            cur = (x, y)
            while not visited[cur[1]][cur[0]]:
                nbrs = [(cur[0] + dx, cur[1] + dy) for dx, dy in DIRS4
                        if 0 <= cur[0] + dx < self.cols
                        and 0 <= cur[1] + dy < self.rows]
                nxt = random.choice(nbrs)
                if nxt in path:                     # стирание петли
                    path = path[:path.index(nxt) + 1]
                else:
                    path.append(nxt)
                cur = nxt
            # 3) прорезаем проходы вдоль пути
            for (ax, ay), (bx, by) in zip(path, path[1:]):
                if not visited[ay][ax]:
                    visited[ay][ax] = True
                    carve(ax, ay)
                    remaining -= 1
                grid[ay * 2 + 1 + (by - ay)][ax * 2 + 1 + (bx - ax)] = False
            if not visited[path[-1][1]][path[-1][0]]:
                visited[path[-1][1]][path[-1][0]] = True
                carve(path[-1][0], path[-1][1])
                remaining -= 1

        self.grid = grid

    def _build_wall_rects(self):
        """Стены — прямоугольники: соседние тайлы в строке объединяем в один rect."""
        T = self.tile_size
        self.walkable = {(tx, ty)
                         for ty in range(self.grid_h)
                         for tx in range(self.grid_w) if not self.grid[ty][tx]}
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

    # ---------- вспомогательное ----------
    def cell_to_tile(self, cx, cy):
        return (cx * 2 + 1, cy * 2 + 1)

    def cell_px(self, cx, cy):
        tx, ty = self.cell_to_tile(cx, cy)
        return (tx * self.tile_size, ty * self.tile_size)

    def cell_of_pixel(self, px, py):
        tx = int(px) // self.tile_size
        ty = int(py) // self.tile_size
        cx = max(0, min(self.cols - 1, (tx - 1) // 2))
        cy = max(0, min(self.rows - 1, (ty - 1) // 2))
        return (cx, cy)

    def player_start_px(self):
        return self.cell_px(*self.start_cell)

    def visible_tiles(self, ptx, pty):
        """Клетки в зоне обзора: квадрат VIEW_TILES x VIEW_TILES вокруг игрока."""
        r = VIEW_TILES // 2
        return {(tx, ty)
                for tx in range(ptx - r, ptx + r + 1)
                for ty in range(pty - r, pty + r + 1)
                if 0 <= tx < self.grid_w and 0 <= ty < self.grid_h}

    def seen_cells(self):
        """Исследованные клетки (для миникарты и карты маршрута)."""
        out = set()
        for tx, ty in self.seen:
            cx = (tx - 1) // 2 if tx >= 1 else 0
            cy = (ty - 1) // 2 if ty >= 1 else 0
            out.add((min(cx, self.cols - 1), min(cy, self.rows - 1)))
        return out

    # ---------- расстановка врагов ----------
    def _random_cell(self, min_dist, occupied=()):
        sc = self.start_cell
        while True:
            cx = random.randrange(self.cols)
            cy = random.randrange(self.rows)
            if max(abs(cx - sc[0]), abs(cy - sc[1])) < min_dist:
                continue
            if (cx, cy) in occupied:
                continue
            return (cx, cy)

    def _place_enemies(self):
        occupied = {self.exit_cell}
        for _ in range(self.enemy_count):
            cx, cy = self._random_cell(min_dist=3, occupied=occupied)
            occupied.add((cx, cy))
            hp = int(ENEMY_MAX_HP * self.enemy_scale)
            attack = int(ENEMY_ATTACK * (1 + (self.enemy_scale - 1) * 0.6))
            x, y = self.cell_px(cx, cy)
            self.enemies.add(Enemy(x, y, hp=hp, attack=attack))

    def _farthest_cell(self):
        """Самая далёкая от старта клетка (BFS) — выход уровня с боссом."""
        seen = {self.start_cell}
        q = deque([self.start_cell])
        far = self.start_cell
        while q:
            far = q.popleft()
            x, y = far
            for dx, dy in DIRS4:
                n = (x + dx, y + dy)
                if 0 <= n[0] < self.cols and 0 <= n[1] < self.rows and n not in seen:
                    seen.add(n)
                    q.append(n)
        return far

    def _place_boss(self):
        x, y = self.cell_px(*self.exit_cell)
        self.enemies.add(Boss(x, y, level=self.boss_level))

    def pick_key_cell(self, min_dist=5):
        """Случайная клетка для ключа: подальше от старта, не на выходе."""
        while True:
            cx = random.randrange(self.cols)
            cy = random.randrange(self.rows)
            if max(abs(cx - self.start_cell[0]), abs(cy - self.start_cell[1])) < min_dist:
                continue
            if (cx, cy) == self.exit_cell:
                continue
            return (cx, cy)
        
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

    def maze_to_json(self):
        """Сжатая строка сетки лабиринта для сохранения."""
        return "".join("".join("1" if v else "0" for v in row) for row in self.grid)

    def _load_maze_json(self, s):
        """Восстановление сетки из сохранения."""
        w = self.cols * 2 + 1
        self.grid = [[int(ch) for ch in s[i * w:(i + 1) * w]]
                     for i in range(len(s) // w)]
