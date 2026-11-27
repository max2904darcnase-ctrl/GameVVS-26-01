# world.py
import os
import random
import pygame
from config import TILE_SIZE, COLORS, ENEMY_MAX_HP, ENEMY_ATTACK, SCREEN_WIDTH, SCREEN_HEIGHT

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def load_image(name, fallback_color, size=TILE_SIZE):
    """Загружает assets/<name> и масштабирует под size.
    Если файла нет — возвращает цветную заглушку."""
    path = os.path.join(ASSETS_DIR, name)
    if os.path.isfile(path):
        try:
            img = pygame.image.load(path).convert_alpha()
            return pygame.transform.scale(img, (size, size))
        except pygame.error:
            pass
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill(fallback_color)
    return surf


class Wall(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = load_image("wall.png", COLORS["gray"])
        self.rect = self.image.get_rect(topleft=(x, y))


class FloorTile(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = load_image("floor.png", (20, 20, 20))
        self.rect = self.image.get_rect(topleft=(x, y))


class Enemy(pygame.sprite.Sprite):
    def __init__(self, x, y, hp=None, attack=None):
        super().__init__()
        self.image = load_image("enemy.png", COLORS["red"])
        self.rect = self.image.get_rect(topleft=(x, y))
        self.max_hp = hp if hp is not None else ENEMY_MAX_HP
        self.hp = self.max_hp
        self.attack = attack if attack is not None else ENEMY_ATTACK
        self.vulnerability = 0

    def take_damage(self, amount):
        self.hp -= amount


class World:
    def __init__(self, width, height, tile_size, player_start):
        self.width = width
        self.height = height
        self.tile_size = tile_size
        self.walls = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()
        self.floor = pygame.sprite.Group()
        self.generate_room(player_start)

    def generate_room(self, player_start):
        self.floor.empty()
        self.walls.empty()
        self.enemies.empty()

        for x in range(0, self.width, self.tile_size):
            for y in range(0, self.height, self.tile_size):
                self.floor.add(FloorTile(x, y))

        for x in range(0, self.width, self.tile_size):
            for y in (0, self.height - self.tile_size):
                self.walls.add(Wall(x, y))
        for y in range(0, self.height, self.tile_size):
            for x in (0, self.width - self.tile_size):
                self.walls.add(Wall(x, y))

        cells = (self.width // self.tile_size) * (self.height // self.tile_size)
        placed = 0
        while placed < cells // 6:
            x = random.randrange(0, self.width, self.tile_size)
            y = random.randrange(0, self.height, self.tile_size)
            if abs(x - player_start[0]) < self.tile_size * 2 and \
               abs(y - player_start[1]) < self.tile_size * 2:
                continue
            self.walls.add(Wall(x, y))
            placed += 1

        occupied = [w.rect for w in self.walls]
        placed = 0
        while placed < 10:
            x = random.randrange(self.tile_size, self.width - self.tile_size, self.tile_size)
            y = random.randrange(self.tile_size, self.height - self.tile_size, self.tile_size)
            rect = pygame.Rect(x, y, self.tile_size, self.tile_size)
            if rect.collidelist(occupied) != -1:
                continue
            if abs(x - player_start[0]) < self.tile_size * 3 and \
               abs(y - player_start[1]) < self.tile_size * 3:
                continue
            self.enemies.add(Enemy(x, y))
            placed += 1

    def draw(self, screen):
        self.floor.draw(screen)
        self.walls.draw(screen)
        self.enemies.draw(screen)
