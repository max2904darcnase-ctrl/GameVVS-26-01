# card.py
import os
import random
from config import (CARD_IMG_W, CARD_IMG_H, COLORS, RARITY_COLORS, RARITY_NAMES,
                    RARITY_ORDER, REWARD_CHANCES,
                    VULNERABILITY_MULT, ATTACK_DEBUFF)

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

LETTERS = {
    "Hagalaz": "H", "Isa": "I", "Thurisaz": "Th",
    "Teivaz": "T", "Uruz": "U", "Ansuz": "A",
}


class Card:
    """Руна-карта. effect_type:
    physical / magic — атака, shield — щит, vulnerability — уязвимость,
    em_up — +ЕМ до конца боя, draw_up — +карты в ход до конца боя,
    extra_turn — дополнительный ход."""

    def __init__(self, rune, rarity, cost, effect_type, value,
                 title, description, inverted=False, variant=""):
        self.rune = rune
        self.rarity = rarity
        self.cost = cost
        self.effect_type = effect_type
        self.value = value
        self.title = title
        self.description = description
        self.inverted = inverted
        self.variant = variant
        self.image_name = f"Руна {rune}.png"
        self.image = None
        self.exhausts = self.effect_type in ("em_up", "draw_up")

    def key(self):
        return (self.rune, self.rarity, self.cost, self.effect_type,
                self.value, self.inverted)

    def save_key(self):
        """Ключ для SQLite сохраняет вариант карты при изменении баланса."""
        return (self.rune, self.rarity, self.effect_type, self.inverted, self.variant)

    def label(self):
        base = f"{self.rune} ({RARITY_NAMES[self.rarity]})"
        if self.inverted:
            base += " [перевёрнутая]"
        return base

    # ---------- картинка ----------
    def get_image(self):
        import pygame

        if self.image is None:
            path = os.path.join(ASSETS_DIR, self.image_name)
            img = None
            if os.path.isfile(path):
                try:
                    img = pygame.image.load(path).convert_alpha()
                    img = pygame.transform.scale(img, (CARD_IMG_W, CARD_IMG_H))
                except pygame.error:
                    img = None
            if img is None:
                img = self._make_placeholder()
            if self.inverted:
                img = pygame.transform.rotate(img, 180)
            self.image = img
        return self.image

    def _make_placeholder(self):
        import pygame

        surf = pygame.Surface((CARD_IMG_W, CARD_IMG_H), pygame.SRCALPHA)
        surf.fill((30, 30, 40))
        border = COLORS[RARITY_COLORS[self.rarity]]
        pygame.draw.rect(surf, border, (0, 0, CARD_IMG_W, CARD_IMG_H), 3)
        font = pygame.font.SysFont("Arial", 36, bold=True)
        letter = LETTERS.get(self.rune, self.rune[:2])
        text = font.render(letter, True, border)
        surf.blit(text, text.get_rect(center=(CARD_IMG_W // 2, CARD_IMG_H // 2)))
        return surf

    # ---------- эффект ----------
    def apply(self, player, enemy=None, combat=None):
        if self.effect_type in ("physical", "magic"):
            if enemy:
                dmg = int(round(self.value * player.attack_mult))   # награда: ярость
                if getattr(player, "attack_debuff_turns", 0) > 0:   # дебаф босса
                    dmg = int(round(dmg * (1 - ATTACK_DEBUFF)))
                stacks = getattr(enemy, "vulnerability", 0)
                if stacks:
                    dmg = int(round(dmg * (1 + stacks * VULNERABILITY_MULT)))
                enemy.take_damage(dmg, self.effect_type)  # тип урона — для слабости босса
                return f"{self.rune}: {dmg} урона"
        elif self.effect_type == "shield":
            player.shield += self.value
            return f"{self.rune}: +{self.value} щита"
        elif self.effect_type == "vulnerability":
            if enemy:
                enemy.vulnerability += self.value
                return f"{self.rune}: уязвимость на враге x{enemy.vulnerability}"
        elif self.effect_type == "em_up":
            player.player_max_em += self.value
            player.player_em += self.value
            return f"{self.rune}: +{self.value} ЕМ до конца боя"
        elif self.effect_type == "draw_up":
            combat.draw_bonus += self.value
            return f"{self.rune}: +{self.value} карт в ход до конца боя"
        elif self.effect_type == "extra_turn":
            combat.extra_turn_pending = True
            return f"{self.rune}: дополнительный ход!"
        return f"{self.rune}: применена"


# ---------- пул карт ----------
def build_card_pool():
    return [
        # Обычные
        Card("Хагалаз", "common", 1, "physical", 6, "Руна Хагалаз", "Физическая атака: 6 урона"),
        Card("Иса", "common", 1, "magic", 7, "Руна Иса", "Магическая атака: 7 урона"),
        Card("Турисаз", "common", 1, "shield", 5, "Руна Турисаз", "Щит: 5"),
        # Редкие
        Card("Хагалаз", "rare", 1, "physical", 10, "Руна Хагалаз", "Физическая атака: 10 урона"),
        Card("Иса", "rare", 1, "magic", 12, "Руна Иса", "Магическая атака: 12 урона"),
        Card("Турисаз", "rare", 1, "shield", 12, "Руна Турисаз", "Щит: 12"),
        Card("Турисаз", "rare", 1, "vulnerability", 1,
             "Руна Турисаз (перев.)", "Уязвимость: +20% урона по врагу за наложение", inverted=True),
        Card("Ансуз", "rare", 2, "draw_up", 1, "Руна Ансуз", "+1 карта в ход до конца боя"),
        # Эпические
        Card("Уруз", "epic", 1, "em_up", 1, "Руна Уруз", "+1 ЕМ до конца боя", variant="1"),
        Card("Хагалаз", "epic", 2, "physical", 17, "Руна Хагалаз", "Физическая атака: 17 урона"),
        Card("Иса", "epic", 2, "magic", 19, "Руна Иса", "Магическая атака: 19 урона"),
        Card("Уруз", "epic", 2, "em_up", 2, "Руна Уруз", "+2 ЕМ до конца боя", variant="2"),
        Card("Турисаз", "epic", 2, "shield", 23, "Руна Турисаз", "Щит: 23"),
        # Легендарная
        Card("Тейваз", "legendary", 2, "extra_turn", 1, "Руна Тейваз", "Дополнительный ход"),
    ]


def card_from_key(key):
    """Восстанавливает карту по новому или старому ключу из SQLite."""
    key = tuple(key)
    cards = build_card_pool()
    if len(key) == 6:
        for card in cards:
            if key == card.key():
                return card
        # В старой записи два варианта Уруз различаются исходным значением ЕМ.
        rune, rarity, _, effect_type, value, inverted = key
        variant = str(value) if (rune, effect_type) == ("Уруз", "em_up") else ""
        key = (rune, rarity, effect_type, inverted, variant)
    return next((card for card in cards if key == card.save_key()), None)


def create_starting_deck():
    """3 Хагалаз (об.), 2 Иса (об.), 2 Турисаз прямая (об.)."""
    by_id = {}
    for c in build_card_pool():
        by_id[(c.rune, c.rarity, c.effect_type, c.inverted)] = c
    deck = []
    deck += [by_id[("Хагалаз", "common", "physical", False)]] * 3
    deck += [by_id[("Иса", "common", "magic", False)]] * 2
    deck += [by_id[("Турисаз", "common", "shield", False)]] * 2
    return list(deck)


def _pick_rarity():
    roll = random.uniform(0, 100)
    acc = 0
    for rarity, chance in REWARD_CHANCES:
        acc += chance
        if roll <= acc:
            return rarity
    return "common"


def pick_reward_cards(count=3):
    """Редкость выбирается ОДИН РАЗ на карту награды (был баг: пустой options)."""
    pool = build_card_pool()
    cards = []
    while len(cards) < count:
        rarity = _pick_rarity()
        options = [c for c in pool if c.rarity == rarity]
        if not options:
            options = pool  # редкость есть в шансах, но нет в пуле — берём из всего пула
        cards.append(random.choice(options))
    return cards


# ---------- универсальная отрисовка карты ----------
def draw_card_face(screen, card, rect, small_font, dimmed=False, count=None):
    import pygame

    border = COLORS[RARITY_COLORS[card.rarity]]
    pygame.draw.rect(screen, (25, 25, 35), rect, border_radius=6)
    pygame.draw.rect(screen, border, rect, 3, border_radius=6)

    inner = rect.inflate(-10, -14)
    img = card.get_image()
    scaled = pygame.transform.scale(img, (inner.w, inner.h))
    screen.blit(scaled, inner.topleft)

    badge = small_font.render(f"{card.cost} ЕМ", True, COLORS["black"], COLORS["cyan"])
    screen.blit(badge, (rect.x + 3, rect.y + 2))
    if count is not None:
        cnt = small_font.render(f"x{count}", True, COLORS["yellow"], COLORS["black"])
        screen.blit(cnt, (rect.right - cnt.get_width() - 4, rect.y + 2))

    if dimmed:
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 140))
        screen.blit(overlay, rect.topleft)
