# reward_screen.py
import random
from card import draw_card_face
from config import COLORS, SCREEN_WIDTH, SCREEN_HEIGHT

REWARD_LAYOUT = [(240, 170), (560, 170), (880, 170)]  # позиции трёх карточек

# было: REWARD_LAYOUT = [(240, 170), (560, 170), (880, 170)]
CARD_W, CARD_H = 160, 256
REWARD_GAP = 120


def reward_layout(count):
    """Центрируем ряд карточек по ширине экрана."""
    import pygame
    total = count * CARD_W + (count - 1) * REWARD_GAP
    x0 = (SCREEN_WIDTH - total) // 2
    y = (SCREEN_HEIGHT - CARD_H) // 2
    return [pygame.Rect(x0 + i * (CARD_W + REWARD_GAP), y, CARD_W, CARD_H)
            for i in range(count)]

class RewardScreen:
    """Выбор одной из трёх выпавших рун после обычной победы."""

    def __init__(self, player, cards):
        self.player = player
        self.cards = cards
        self.done = False
        self.chosen = None

    def handle_event(self, event):
        import pygame
        if event.type == pygame.KEYDOWN:
            for i in range(len(self.cards)):
                if event.key == pygame.K_1 + i:
                    self.player.plyer_deck.append(self.cards[i])
                    self.chosen = self.cards[i]
                    self.done = True
                    break

    def draw(self, screen, font, small_font):
        screen.fill(COLORS["black"])
        title = font.render("Победа! Выбери руну-награду:", True, COLORS["gold"])
        screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 70)))
        rects = reward_layout(len(self.cards))
        for i, (card, rect) in enumerate(zip(self.cards, rects)):
            draw_card_face(screen, card, rect, small_font)
            key = font.render(str(i + 1), True, COLORS["yellow"])
            screen.blit(key, (rect.centerx - 8, rect.y - 40))
        hint = small_font.render("1 / 2 / 3 — выбрать", True, COLORS["lightgray"])
        screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 40)))


BOSS_REWARDS = [
    (0, "ЕМ +2 и рука +1", "Постоянно: базовый ЕМ +2, размер руки +1"),
    (1, "Максимум HP +25", "Постоянно: +25 к максимальному здоровью, лечит до полного"),
    (2, "Ярость: атаки +20%", "Постоянно: весь урон карт усиливается на 20%"),
    (3, "Стартовый щит +10", "Постоянно: каждый бой начинается с 10 щита"),
    (4, "Регенерация +3 HP/ход", "Постоянно: +3 HP в начале каждого хода боя"),
]


def pick_boss_rewards():
    return random.sample([key for key, _, _ in BOSS_REWARDS], 3)


def apply_boss_reward(p, reward_id):
    """Меняет постоянные параметры игрока по выбранной награде."""
    if reward_id == 0:
        p.base_em += 2
        p.player_max_em = p.base_em
        p.player_em = p.player_max_em
        p.base_hand += 1
        return "ЕМ +2 и рука +1 навсегда!"
    elif reward_id == 1:
        p.max_hp += 25
        p.player_hp = p.max_hp
        return "Макс. HP +25, здоровье восстановлено!"
    elif reward_id == 2:
        p.attack_mult += 0.2
        return "Ярость: атаки +20% навсегда!"
    elif reward_id == 3:
        p.start_shield += 10
        return "Каждый бой теперь начинается с +10 щита!"
    elif reward_id == 4:
        p.regen += 3
        return "Регенерация: +3 HP каждый ход боя!"
    raise ValueError("Неизвестная награда босса.")


class BossReward:
    """Выбор постоянной награды за победу над боссом: 3 случайных из пула."""

    def __init__(self, player):
        self.player = player
        self.done = False
        self.message = ""
        self.options = random.sample(BOSS_REWARDS, 3)

    def _take(self, reward_id):
        self.message = apply_boss_reward(self.player, reward_id)
        self.done = True

    def handle_event(self, event):
        import pygame
        if event.type == pygame.KEYDOWN:
            for i in range(len(self.options)):
                if event.key == pygame.K_1 + i:
                    self._take(self.options[i][0])
                    break

    def draw(self, screen, font, small_font):
        screen.fill(COLORS["black"])
        title = font.render("Босс побеждён! Выбери награду:", True, COLORS["gold"])
        screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 80)))
        y = 180
        for i, (_, name, desc) in enumerate(self.options):
            num = font.render(f"{i + 1}", True, COLORS["gold"])
            name_s = font.render(name, True, COLORS["white"])
            desc_s = small_font.render(desc, True, COLORS["lightgray"])
            screen.blit(num, (SCREEN_WIDTH // 2 - 260, y))
            screen.blit(name_s, (SCREEN_WIDTH // 2 - 220, y))
            screen.blit(desc_s, (SCREEN_WIDTH // 2 - 220, y + 28))
            y += 80
        if self.message:
            done = font.render(self.message, True, COLORS["green"])
            screen.blit(done, done.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 60)))
