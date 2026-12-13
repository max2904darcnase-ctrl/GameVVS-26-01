# player.py
import os
from card import create_starting_deck
from config import COLORS, TILE_SIZE, PLAYER_MAX_HP, BASE_EM, HAND_DRAW_COUNT

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


class Player:
    def __init__(self):
        # Здоровье и ресурсы
        self.max_hp = PLAYER_MAX_HP
        self.player_hp = self.max_hp
        self.player_max_em = BASE_EM
        self.player_em = self.player_max_em
        self.shield = 0

        # Колода
        self.plyer_deck = create_starting_deck()
        self.plyer_deck_reset = []

        # Постоянные апгрейды (награды за боссов)
        self.base_em = BASE_EM
        self.base_hand = HAND_DRAW_COUNT
        self.attack_mult = 1.0     # множитель урона карт
        self.start_shield = 0      # щит, с которым начинается каждый бой
        self.regen = 0             # HP за ход боя

        # Дебаф от спец-атаки босса
        self.attack_debuff_turns = 0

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
            self.player_hp = max(0, self.player_hp - incoming)
        return incoming


def load_player_image():
    #Загружает спрайт для компьютерного интерфейса.
    import pygame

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
    return img
