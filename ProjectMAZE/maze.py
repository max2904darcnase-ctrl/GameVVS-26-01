"""Общая генерация лабиринта и обзор. Координаты клеток и тайлов различаются."""
import random
from collections import deque
from config import (MAZE_COLS, MAZE_ROWS, VIEW_TILES, ENEMY_BASE_COUNT,
                    ENEMY_MAX_HP, ENEMY_ATTACK)

DIRS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Maze:
    """Лабиринт по алгоритму Уилсона (loop-erased random walk).

    Логический лабиринт — MAZE_COLS x MAZE_ROWS клеток. На тайловой сетке
    клетки стоят на нечётных индексах, стены между ними — на чётных.
    Алгоритм даёт равномерное остовное дерево: все лабиринты равновероятны.
    """

    def __init__(self, tile_size, player_start_cell=(0, 0),
                 enemy_scale=1.0, enemy_count=ENEMY_BASE_COUNT, boss_level=0,
                 key_cell=None, maze_json=None, rng=None):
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

        self.seen = set()
        self.key_cell = tuple(key_cell) if key_cell is not None else None
        if maze_json:
            self._load_maze_json(maze_json)
        else:
            self._generate_maze(rng if rng is not None else random)
        self.walkable = {(x, y) for y, row in enumerate(self.grid)
                         for x, wall in enumerate(row) if not wall}
        # При входе с сохранением герой может стоять в другой точке.
        # Выход остаётся тем же, что и при первом входе на уровень.
        self.exit_cell = self._farthest_cell()

    # ---------- генерация лабиринта ----------
    def _generate_maze(self, rng):
        gw, gh = self.grid_w, self.grid_h
        grid = [[True] * gw for _ in range(gh)]   # True — стена
        visited = [[False] * self.cols for _ in range(self.rows)]

        def carve(cx, cy):
            grid[cy * 2 + 1][cx * 2 + 1] = False

        # 1) случайная стартовая клетка
        sx, sy = rng.randrange(self.cols), rng.randrange(self.rows)
        visited[sy][sx] = True
        carve(sx, sy)
        remaining = self.cols * self.rows - 1

        # 2) пока есть непосещённые клетки
        while remaining:
            while True:
                x, y = rng.randrange(self.cols), rng.randrange(self.rows)
                if not visited[y][x]:
                    break
            # случайное блуждание, пока не попадём в посещённую клетку
            path = [(x, y)]
            cur = (x, y)
            while not visited[cur[1]][cur[0]]:
                nbrs = [(cur[0] + dx, cur[1] + dy) for dx, dy in DIRS4
                        if 0 <= cur[0] + dx < self.cols
                        and 0 <= cur[1] + dy < self.rows]
                nxt = rng.choice(nbrs)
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

    # ---------- вспомогательное ----------
    def cell_to_tile(self, cx, cy):
        return (cx * 2 + 1, cy * 2 + 1)

    def can_step(self, x, y, dx, dy):
        """Между двумя соседними клетками тоже есть тайл — проход или стена."""
        if abs(dx) + abs(dy) != 1:
            return False
        tx, ty = self.cell_to_tile(x, y)
        return ((tx + dx, ty + dy) in self.walkable and
                (tx + 2 * dx, ty + 2 * dy) in self.walkable)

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

    def visible_tiles(self, ptx, pty, radius=VIEW_TILES // 2):
        return {(tx, ty)
                for tx in range(ptx - radius, ptx + radius + 1)
                for ty in range(pty - radius, pty + radius + 1)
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

    def enemy_spawns(self):
        occupied = {self.exit_cell, self.key_cell}
        for _ in range(self.enemy_count):
            cx, cy = self._random_cell(min_dist=3, occupied=occupied)
            occupied.add((cx, cy))
            hp = int(ENEMY_MAX_HP * self.enemy_scale)
            attack = int(ENEMY_ATTACK * (1 + (self.enemy_scale - 1) * 0.6))
            yield cx, cy, hp, attack

    def _farthest_cell(self):
        """Самая далёкая от старта клетка (BFS) — выход уровня с боссом."""
        entrance = (0, 0)
        seen = {entrance}
        q = deque([entrance])
        far = entrance
        while q:
            far = q.popleft()
            x, y = far
            for dx, dy in DIRS4:
                n = (x + dx, y + dy)
                if n not in seen and self.can_step(x, y, dx, dy):
                    seen.add(n)
                    q.append(n)
        return far

    def pick_key_cell(self, min_dist=5, occupied=()):
        """Случайная клетка для ключа: подальше от старта, не на выходе."""
        return self._random_cell(min_dist, set(occupied) | {self.exit_cell})

    def maze_to_json(self):
        """Сжатая строка сетки лабиринта для сохранения."""
        return "".join("".join("1" if v else "0" for v in row) for row in self.grid)

    def _load_maze_json(self, s):
        """Восстановление сетки из сохранения."""
        if len(s) != self.grid_w * self.grid_h or set(s) - {"0", "1"}:
            raise ValueError("Повреждена карта лабиринта.")
        self.grid = [[ch == "1" for ch in s[i:i + self.grid_w]]
                     for i in range(0, len(s), self.grid_w)]
