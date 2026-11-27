# player.py
import os
import pygame
from config import COLORS, PLAYER_SPEED, PLAYER_MAX_HP, TILE_SIZE, BASE_EM


class Player(pygame.sprite.Sprite):
    def __init__(self, x, y, image_path="assets/player.png"):
        super().__init__()
        if os.path.isfile(image_path):
            self.image = pygame.image.load(image_path).convert_alpha()
            self.image = pygame.transform.scale(self.image, (TILE_SIZE, TILE_SIZE))
        else:
            self.image = pygame.Surface((TILE_SIZE, TILE_SIZE))
            self.image.fill(COLORS["green"])
        self.rect = self.image.get_rect(topleft=(x, y))
        
        self.player_hp = PLAYER_MAX_HP
        self.max_hp = PLAYER_MAX_HP
        self.player_em = BASE_EM
        self.player_max_em = BASE_EM
        self.shield = 0
        self.speed = PLAYER_SPEED

        self.plyer_deck = []        # изначальная колода
        self.plyer_deck_reset = []  # колода для сброса

    def move(self, dx, dy, walls):
        self.rect.x += dx * self.speed
        for wall in pygame.sprite.spritecollide(self, walls, False):
            if dx > 0:
                self.rect.right = wall.rect.left
            elif dx < 0:
                self.rect.left = wall.rect.right
        self.rect.y += dy * self.speed
        for wall in pygame.sprite.spritecollide(self, walls, False):
            if dy > 0:
                self.rect.bottom = wall.rect.top
            elif dy < 0:
                self.rect.top = wall.rect.bottom

    def take_damage(self, amount):
        if self.shield > 0:
            absorbed = min(self.shield, amount)
            self.shield -= absorbed
            amount -= absorbed
        self.player_hp = max(0, self.player_hp - amount)

    def heal(self, amount):
        self.player_hp = min(self.max_hp, self.player_hp + amount)

    def restore_resources(self):
        self.player_em = self.player_max_em
