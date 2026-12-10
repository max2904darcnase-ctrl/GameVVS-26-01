# player.py
import os
import pygame
from config import (COLORS, TILE_SIZE, PLAYER_MAX_HP, BASE_EM,
                    HAND_DRAW_COUNT, PLAYER_SPEED,
                    SCREEN_WIDTH, SCREEN_HEIGHT)


ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


class Player(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        # Картинка героя или заглушка
        path = os.path.join(ASSETS_DIR, "player.png")
        img = None
        if os.path.isfile(path):
            try:
                img = pygame.image.load(path).convert_alpha()
                img = pygame.transform.scale(img, (TILE_SIZE, TILE_SIZE))
            except pygame.error:
                img = None
        if img is None:
            img = pygame.Surface((TILE_SIZE, TILE_SIZE))
            img.fill(COLORS["cyan"])
        self.image = img
        self.rect = self.image.get_rect(topleft=(x, y))

        # Здоровье и ресурсы
        self.max_hp = PLAYER_MAX_HP
        self.player_hp = self.max_hp
        self.player_max_em = BASE_EM
        self.player_em = self.player_max_em
        self.shield = 0

        # Колода
        self.plyer_deck = []
        self.plyer_deck_reset = []

        # Постоянные апгрейды (награды за боссов)
        self.base_em = BASE_EM
        self.base_hand = HAND_DRAW_COUNT
        self.attack_mult = 1.0     # множитель урона карт
        self.start_shield = 0      # щит, с которым начинается каждый бой
        self.regen = 0             # HP за ход боя

        # Дебаф от спец-атаки босса
        self.attack_debuff_turns = 0

        self.speed = PLAYER_SPEED

    def move(self, dx, dy, walls):
        nx = self.rect.x + dx * self.speed
        ny = self.rect.y + dy * self.speed
        old = self.rect.topleft
        self.rect.topleft = (nx, ny)
        # не выпускаем за края экрана
        if self.rect.left < 0: self.rect.left = 0
        if self.rect.right > SCREEN_WIDTH: self.rect.right = SCREEN_WIDTH
        if self.rect.top < 0: self.rect.top = 0
        if self.rect.bottom > SCREEN_HEIGHT: self.rect.bottom = SCREEN_HEIGHT
        # стены
        for w in walls:
            if self.rect.colliderect(w):
                self.rect.topleft = old
                return


    def restore_resources(self):
        """ЕМ восстанавливается в начале каждого нового хода."""
        self.player_em = self.player_max_em

    def take_damage(self, amount):
        """Возвращает фактически полученный урон (после щита)."""
        incoming = amount
        if self.shield > 0:
            absorbed = min(self.shield, incoming)
            self.shield -= absorbed
            incoming -= absorbed
        if incoming > 0:
            self.player_hp -= incoming
        return incoming
