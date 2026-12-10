# world.py
import os
import random
import pygame
from config import (COLORS, TILE_SIZE, ENEMY_MAX_HP, ENEMY_ATTACK,
                    BOSS_SCALE_HP, ENEMY_BASE_COUNT)
from boss import Boss

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

FLOOR_IMG = None
WALL_IMG = None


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


class World:
    def __init__(self, width, height, tile_size, player_start,
                 enemy_scale=1.0, enemy_count=ENEMY_BASE_COUNT, boss_level=0):
        self.width = width
        self.height = height
        self.tile_size = tile_size
        self.enemy_scale = enemy_scale
        self.enemy_count = enemy_count
        self.boss_level = boss_level

        self.walls = []
        self.enemies = pygame.sprite.Group()
        self.generate_room(player_start)

    def _random_free_cell(self, occupied, player_start, min_dist=2):
        while True:
            x = random.randrange(self.tile_size,
                                 self.width - self.tile_size, self.tile_size)
            y = random.randrange(self.tile_size,
                                 self.height - self.tile_size, self.tile_size)
            rect = pygame.Rect(x, y, self.tile_size, self.tile_size)
            if any(rect.colliderect(o) for o in occupied):
                continue
            if abs(x - player_start[0]) < self.tile_size * min_dist and \
               abs(y - player_start[1]) < self.tile_size * min_dist:
                continue
            return x, y

    def generate_room(self, player_start):
        # Стены
        occupied = [pygame.Rect(player_start[0], player_start[1],
                                self.tile_size, self.tile_size)]
        for _ in range(25):
            x, y = self._random_free_cell(occupied, player_start)
            rect = pygame.Rect(x, y, self.tile_size, self.tile_size)
            self.walls.append(rect)
            occupied.append(rect)
        # Враги с учётом уровня сложности
        for _ in range(self.enemy_count):
            x, y = self._random_free_cell(occupied, player_start)
            hp = int(ENEMY_MAX_HP * self.enemy_scale)
            attack = int(ENEMY_ATTACK * (1 + (self.enemy_scale - 1) * 0.6))
            self.enemies.add(Enemy(x, y, hp=hp, attack=attack))
            occupied.append(pygame.Rect(x, y, self.tile_size, self.tile_size))

    def spawn_boss(self, player_start):
        occupied = [w for w in self.walls]
        x, y = self._random_free_cell(occupied, player_start)
        level = self.boss_level
        boss = Boss(x, y, level=level)
        self.enemies.add(boss)

    def draw(self, screen):
        _load_tiles()
        # пол: застелить весь экран
        for x in range(0, self.width, self.tile_size):
            for y in range(0, self.height, self.tile_size):
                screen.blit(FLOOR_IMG, (x, y))
        # стены поверх пола
        for w in self.walls:
            screen.blit(WALL_IMG, w.topleft)
        for e in self.enemies:
            screen.blit(e.image, e.rect)
