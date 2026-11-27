# reward_screen.py
import pygame
from card import draw_card_face
from config import COLORS, SCREEN_WIDTH, SCREEN_HEIGHT


class RewardScreen:
    def __init__(self, player, cards):
        self.player = player
        self.cards = cards
        self.done = False
        self.chosen = None
        cw, ch, gap = 120, 192, 40
        total = cw * len(cards) + gap * (len(cards) - 1)
        x0 = (SCREEN_WIDTH - total) // 2
        self.rects = [pygame.Rect(x0 + i * (cw + gap), 150, cw, ch)
                      for i in range(len(cards))]

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                self.choose(event.key - pygame.K_1)
            elif event.key == pygame.K_ESCAPE:
                self.done = True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.rects):
                if r.collidepoint(event.pos):
                    self.choose(i)
                    break

    def choose(self, idx):
        if 0 <= idx < len(self.cards):
            self.player.plyer_deck.append(self.cards[idx])
            self.chosen = self.cards[idx]
        self.done = True

    def draw(self, screen, font, small_font):
        screen.fill(COLORS["black"])
        title = font.render("ПОБЕДА! Выбери руну в колоду", True, COLORS["gold"])
        screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 60)))
        for i, card in enumerate(self.cards):
            draw_card_face(screen, card, self.rects[i], small_font)
            num = font.render(str(i + 1), True, COLORS["white"])
            screen.blit(num, num.get_rect(center=(self.rects[i].centerx, self.rects[i].top - 25)))
        hint = small_font.render("Клик или 1/2/3 — взять руну.  ESC — пропустить",
                                 True, COLORS["lightgray"])
        screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 60)))
