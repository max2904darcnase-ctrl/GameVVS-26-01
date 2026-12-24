# boss.py
import os
import pygame
from actors import Boss as BossModel
from config import COLORS, TILE_SIZE

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

WEAKNESS_TEXT = {"physical": "физическому", "magic": "магическому"}


class Boss(pygame.sprite.Sprite, BossModel):
    def __init__(self, x, y, level=0):
        pygame.sprite.Sprite.__init__(self)

        size = TILE_SIZE * 2        # босс занимает 2x2 клетки
        img = None
        for name in ("boss.png", "boss.jpeg", "boss.jpg"):
            path = os.path.join(ASSETS_DIR, name)
            if os.path.isfile(path):
                try:
                    img = pygame.image.load(path).convert_alpha()
                    img = pygame.transform.scale(img, (size, size))
                    break
                except pygame.error:
                    img = None
        if img is None:             # заглушка: фиолетовый квадрат с «глазом»
            img = pygame.Surface((size, size))
            img.fill(COLORS["purple"])
            pygame.draw.circle(img, COLORS["black"], (size // 2, size // 2), 12)
        self.original_image = img.copy()    # исходник для чёткого масштабирования
        self.image = img
        # rect вдвое больше обычного врага, центр приведён к переданной клетке
        self.rect = self.image.get_rect(center=(x + TILE_SIZE // 2, y + TILE_SIZE // 2))

        BossModel.__init__(self, x, y, level)
