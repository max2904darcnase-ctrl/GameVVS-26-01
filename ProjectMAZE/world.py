# world.py
import os
import random
from collections import deque
from config import (COLORS, TILE_SIZE, ENEMY_MAX_HP, ENEMY_ATTACK,
                    ENEMY_SCALE_HP, ENEMY_SCALE_ATK, ENEMY_BASE_COUNT,
                    ENEMY_COUNT_PER_LEVEL, ENEMY_MAX_COUNT)
from boss import Boss

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

FLOOR_IMG = None
WALL_IMG = None


def _load_tiles():
    """Грузим текстуры пола и стен один раз при первом обращении."""
    import pygame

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


ROOM_WIDTH, ROOM_HEIGHT = 12, 8
START_CELL = (0, 0)


class Enemy:
    def __init__(self, x=0, y=0, level=0):
        self.x, self.y = x, y
        self.max_hp = int(ENEMY_MAX_HP * (1 + level * ENEMY_SCALE_HP))
        self.hp = self.max_hp
        self.attack = int(ENEMY_ATTACK * (1 + level * ENEMY_SCALE_ATK))
        self.vulnerability = 0

    def take_damage(self, amount, dmg_type=None):
        self.hp = max(0, self.hp - amount)


def reachable_cells(walls):
    """Клетки комнаты, до которых можно дойти от точки входа."""
    visited = {START_CELL}
    queue = deque(visited)
    blocked = set(map(tuple, walls))
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cell = (x + dx, y + dy)
            if (0 <= cell[0] < ROOM_WIDTH and 0 <= cell[1] < ROOM_HEIGHT
                    and cell not in blocked and cell not in visited):
                visited.add(cell)
                queue.append(cell)
    return visited


def generate_room(level, with_boss=False):
    """Генерирует одну комнату для обоих интерфейсов."""
    entrance = {START_CELL, (1, 0), (0, 1)}
    cells = [(x, y) for x in range(ROOM_WIDTH) for y in range(ROOM_HEIGHT)
             if (x, y) not in entrance]
    count = min(ENEMY_MAX_COUNT, ENEMY_BASE_COUNT + level * ENEMY_COUNT_PER_LEVEL)
    total = min(count + int(with_boss), len(cells))
    for _ in range(50):
        walls = random.sample(cells, 14)
        free = sorted(reachable_cells(walls) - entrance)
        if len(free) >= max(30, total):
            break
    else:
        walls, free = [], cells
    positions = random.sample(free, total)
    enemies = [Enemy(x, y, level) for x, y in positions[:total - int(with_boss)]]
    if with_boss:
        enemies.append(Boss(*positions[-1], level=level))
    return [list(cell) for cell in walls], enemies


def load_enemy_image():
    """Загружает спрайт обычного врага для компьютерного интерфейса."""
    import pygame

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
    return img


class World:
    """Рисует общую комнату поверх исходных текстур Pygame."""

    def __init__(self, origin, enemy_image, boss_image):
        self.origin = origin
        self.enemy_image = enemy_image
        self.boss_image = boss_image

    def cell_position(self, x, y):
        return self.origin[0] + x * TILE_SIZE, self.origin[1] + y * TILE_SIZE

    def draw(self, screen, walls, enemies):
        _load_tiles()
        for x in range(ROOM_WIDTH):
            for y in range(ROOM_HEIGHT):
                screen.blit(FLOOR_IMG, self.cell_position(x, y))
        for x, y in walls:
            screen.blit(WALL_IMG, self.cell_position(x, y))
        for enemy in enemies:
            image = self.boss_image if isinstance(enemy, Boss) else self.enemy_image
            x, y = self.cell_position(enemy.x, enemy.y)
            screen.blit(image, image.get_rect(center=(x + TILE_SIZE // 2, y + TILE_SIZE // 2)))
