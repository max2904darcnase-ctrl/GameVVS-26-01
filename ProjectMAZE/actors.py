"""Правила персонажей для Android и Pygame. Координаты задаёт конкретный интерфейс."""
import random
from card import create_starting_deck
from config import (PLAYER_MAX_HP, BASE_EM, HAND_DRAW_COUNT, ENEMY_MAX_HP, ENEMY_ATTACK,
                    BOSS_MAX_HP, BOSS_ATTACK, BOSS_SPECIAL_ATTACK, BOSS_SPECIAL_EVERY,
                    BOSS_WEAKNESS_MULT, BOSS_PHASE2_HP, BOSS_PHASE2_SHIELD,
                    BOSS_PHASE2_BONUS, ATTACK_DEBUFF_TURNS, BOSS_SCALE_HP)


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


class Enemy:
    def __init__(self, x=0, y=0, hp=None, attack=None):
        self.x, self.y = x, y
        self.max_hp = hp if hp is not None else ENEMY_MAX_HP
        self.hp = self.max_hp
        self.attack = attack if attack is not None else ENEMY_ATTACK
        self.vulnerability = 0

    def take_damage(self, amount, dmg_type=None):
        # dmg_type игнорируется: слабость есть только у босса
        self.hp -= amount


class Boss:
    def __init__(self, x=0, y=0, level=0):
        self.x, self.y = x, y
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
