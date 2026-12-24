# player.py
import os
import pygame
from actors import Player as PlayerModel
from config import COLORS, TILE_SIZE, PLAYER_SPEED


ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


class Player(pygame.sprite.Sprite, PlayerModel):
    def __init__(self, x, y):
        pygame.sprite.Sprite.__init__(self)
        # Картинка героя или заглушка
        path = os.path.join(ASSETS_DIR, "player.png")
        img = None
        if os.path.isfile(path):
            try:
                img = pygame.image.load(path).convert_alpha()
                self.original_image = img.copy()          # ИСХОДНИК: до сжатия
                img = pygame.transform.scale(img, (TILE_SIZE, TILE_SIZE))
            except pygame.error:
                img = None
        if img is None:
            img = pygame.Surface((TILE_SIZE, TILE_SIZE))
            img.fill(COLORS["cyan"])
            self.original_image = img.copy()              # заглушка как исходник
        self.image = img
        self.rect = self.image.get_rect(topleft=(x, y))

        PlayerModel.__init__(self)
        self.speed = PLAYER_SPEED

    def move(self, dx, dy, walls, bounds=None):
        nx = self.rect.x + dx * self.speed
        ny = self.rect.y + dy * self.speed
        old = self.rect.topleft
        self.rect.topleft = (nx, ny)
        # не выпускаем за края мира (а не экрана)
        if bounds is not None:
            bw, bh = bounds
            if self.rect.left < 0: self.rect.left = 0
            if self.rect.top < 0: self.rect.top = 0
            if self.rect.right > bw: self.rect.right = bw
            if self.rect.bottom > bh: self.rect.bottom = bh
        # стены
        for w in walls:
            if self.rect.colliderect(w):
                self.rect.topleft = old
                return
