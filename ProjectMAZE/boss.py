# boss.py
import random
import os
import pygame
from config import (COLORS, TILE_SIZE, BOSS_MAX_HP, BOSS_ATTACK,
                    BOSS_SPECIAL_ATTACK, BOSS_SPECIAL_EVERY,
                    BOSS_WEAKNESS_MULT, BOSS_PHASE2_HP, BOSS_PHASE2_SHIELD,
                    BOSS_PHASE2_BONUS, ATTACK_DEBUFF_TURNS, BOSS_SCALE_HP)

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

WEAKNESS_TEXT = {"physical": "физическому", "magic": "магическому"}


class Boss:
    def __init__(self, x, y, level=0):
        self.image = None
        path = os.path.join(ASSETS_DIR, "boss.png")
        if os.path.isfile(path):
            try:
                self.image = pygame.image.load(path).convert_alpha()
                self.image = pygame.transform.scale(self.image, (TILE_SIZE * 2, TILE_SIZE * 2))
            except pygame.error:
                self.image = None
        if self.image is None:
            self.image = pygame.Surface((TILE_SIZE * 2, TILE_SIZE * 2))
            self.image.fill(COLORS["purple"])
            pygame.draw.circle(self.image, COLORS["black"],
                               (TILE_SIZE, TILE_SIZE), 12)
        # rect вдвое больше обычного врага
        self.rect = self.image.get_rect(topleft=(x - TILE_SIZE // 2, y - TILE_SIZE // 2))

        self.max_hp = int(BOSS_MAX_HP * (1 + BOSS_SCALE_HP * level))
        self.hp = self.max_hp
        self.attack = BOSS_ATTACK
        self.weakness_type = random.choice(["physical", "magic"])
        self.vulnerability = 0     # совместимость с механикой уязвимости
        self.turn_count = 0
        self.phase2 = False
        self.shield = 0

    def take_damage(self, amount, dmg_type=None):
        """Урон с учётом слабости и собственного щита."""
        if dmg_type == self.weakness_type:
            amount = int(round(amount * (1 + BOSS_WEAKNESS_MULT)))
        if self.shield > 0:
            absorbed = min(self.shield, amount)
            self.shield -= absorbed
            amount -= absorbed
        if amount > 0:
            self.hp -= amount
        return amount

    def take_turn(self, player):
        """Ход босса. Возвращает список сообщений для лога боя."""
        msgs = []
        self.turn_count += 1

        # Переход во вторую фазу — в НАЧАЛЕ хода босса
        if not self.phase2 and self.hp <= self.max_hp * BOSS_PHASE2_HP:
            self.phase2 = True
            self.shield += BOSS_PHASE2_SHIELD
            msgs.append("Босс в ярости! ВТОРАЯ ФАЗА — щит +15 каждый ход, удары сильнее!")

        bonus = BOSS_PHASE2_BONUS if self.phase2 else 0

        if self.turn_count % BOSS_SPECIAL_EVERY == 0:
            dmg = BOSS_SPECIAL_ATTACK + bonus
            real = player.take_damage(dmg)
            player.attack_debuff_turns = ATTACK_DEBUFF_TURNS
            msgs.append(f"СПЕЦ-АТАКА босса: {real} урона! Атаки игрока -10% на 2 хода")
        else:
            real = player.take_damage(self.attack + bonus)
            msgs.append(f"Босс наносит {real} урона")
        return msgs
