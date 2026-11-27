# main.py
import pygame
import sys
from config import (SCREEN_WIDTH, SCREEN_HEIGHT, FPS, COLORS, TILE_SIZE,
                    PLAYER_MAX_HP)
from player import Player
from world import World
from combat import CombatState
from card import draw_card_face, pick_reward_cards
from reward_screen import RewardScreen
from deck_editor import DeckEditor

HAND_CARD_W, HAND_CARD_H = 90, 144


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("2D Roguelike: Rune Cards")
        self.font = pygame.font.SysFont("Arial", 24)
        self.small_font = pygame.font.SysFont("Arial", 16)
        self.big_font = pygame.font.SysFont("Arial", 40, bold=True)

        self.state = "explore"   # explore / combat / reward / deck_editor / gameover
        self.new_world()
        self.player = Player(TILE_SIZE, TILE_SIZE)
        self.player.plyer_deck = []  # заполнится ниже
        from card import create_starting_deck
        self.player.plyer_deck = create_starting_deck()
        self.combat = None
        self.reward = None
        self.editor = None
        self.end_turn_btn = pygame.Rect(SCREEN_WIDTH - 180, SCREEN_HEIGHT - 190, 160, 40)

    def new_world(self):
        self.world = World(SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE, (32, 32))

    # ---------- события ----------
    def handle_event(self, event):
        if self.state == "explore":
            self.explore_event(event)
        elif self.state == "combat":
            self.combat_event(event)
        elif self.state == "reward":
            self.reward.handle_event(event)
            if self.reward.done:
                self.state = "explore"
                self.reward = None
        elif self.state == "deck_editor":
            if self.editor.handle_event(event) == "close":
                self.state = "explore"
                self.editor = None
        elif self.state == "gameover":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                from card import create_starting_deck
                self.player = Player(32, 32)
                self.player.plyer_deck = create_starting_deck()
                self.new_world()
                self.state = "explore"

    def explore_event(self, event):
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_e:
            self.editor = DeckEditor(self.player)
            self.state = "deck_editor"
            return
        if event.key == pygame.K_n:
            self.new_world()
            return
        dx, dy = 0, 0
        if event.key == pygame.K_LEFT: dx = -1
        elif event.key == pygame.K_RIGHT: dx = 1
        elif event.key == pygame.K_UP: dy = -1
        elif event.key == pygame.K_DOWN: dy = 1
        if dx or dy:
            self.player.move(dx, dy, self.world.walls)
            hit = pygame.sprite.spritecollideany(self.player, self.world.enemies)
            if hit:
                self.world.enemies.remove(hit)
                self.combat = CombatState(self.player, [hit])
                self.state = "combat"

    def hand_rect(self, i):
        hand = self.combat.hand
        gap = 12
        total = len(hand) * HAND_CARD_W + (len(hand) - 1) * gap
        x0 = (SCREEN_WIDTH - total) // 2
        return pygame.Rect(x0 + i * (HAND_CARD_W + gap),
                           SCREEN_HEIGHT - HAND_CARD_H - 20,
                           HAND_CARD_W, HAND_CARD_H)

    def combat_event(self, event):
        c = self.combat
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5):
                c.play_card(event.key - pygame.K_1)
            elif event.key == pygame.K_SPACE:
                c.end_turn()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, card in enumerate(c.hand):
                if self.hand_rect(i).collidepoint(event.pos):
                    c.play_card(i)
                    break
            else:
                if self.end_turn_btn.collidepoint(event.pos):
                    c.end_turn()
        if not c.is_active:
            c.finish()
            if c.victory:
                self.reward = RewardScreen(self.player, pick_reward_cards(3))
                self.state = "reward"
            else:
                self.state = "gameover"
            self.combat = None

    # ---------- отрисовка ----------
    def draw(self):
        self.screen.fill(COLORS["black"])
        if self.state == "explore":
            self.draw_explore()
        elif self.state == "combat":
            self.draw_combat()
        elif self.state == "reward":
            self.reward.draw(self.screen, self.font, self.small_font)
        elif self.state == "deck_editor":
            self.editor.draw(self.screen, self.font, self.small_font)
        elif self.state == "gameover":
            self.draw_gameover()

    def draw_bar(self, x, y, w, h, value, max_value, color):
        pygame.draw.rect(self.screen, COLORS["red"], (x, y, w, h))
        if max_value > 0:
            pygame.draw.rect(self.screen, color, (x, y, int(w * value / max_value), h))
        pygame.draw.rect(self.screen, COLORS["white"], (x, y, w, h), 1)

    def draw_explore(self):
        self.world.draw(self.screen)
        self.screen.blit(self.player.image, self.player.rect)
        self.screen.blit(self.font.render(
            f"HP: {self.player.player_hp}/{self.player.max_hp}", True, COLORS["white"]), (10, 10))
        self.screen.blit(self.font.render(
            f"ЕМ: {self.player.player_em}/{self.player.player_max_em}", True, COLORS["cyan"]), (10, 40))
        hint = "Столкнись с врагом для боя.  E — колода"
        if not self.world.enemies:
            hint = "Врагов нет.  N — новая комната.  E — колода"
        self.screen.blit(self.small_font.render(hint, True, COLORS["lightgray"]),
                         (10, SCREEN_HEIGHT - 30))

    def draw_combat(self):
        c = self.combat
        pygame.draw.rect(self.screen, (40, 20, 60), (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT // 2))
        pygame.draw.rect(self.screen, (30, 30, 30), (0, SCREEN_HEIGHT // 2, SCREEN_WIDTH, SCREEN_HEIGHT // 2))

        if c.enemies:
            e = c.enemies[0]
            img = pygame.transform.scale(e.image, (96, 96))
            r = img.get_rect(center=(SCREEN_WIDTH // 2, 130))
            self.screen.blit(img, r)
            self.draw_bar(SCREEN_WIDTH // 2 - 100, 40, 200, 18, e.hp, e.max_hp, COLORS["red"])
            self.screen.blit(self.font.render(
                f"Враг  {e.hp}/{e.max_hp}", True, COLORS["white"]),
                (SCREEN_WIDTH // 2 - 60, 62))
            if e.vulnerability > 0:
                self.screen.blit(self.font.render(
                    f"Уязвимость x{e.vulnerability}", True, COLORS["orange"]),
                    (SCREEN_WIDTH // 2 - 90, 190))

        # Игрок
        self.draw_bar(40, SCREEN_HEIGHT // 2 - 50, 200, 18, self.player.player_hp,
                      self.player.max_hp, COLORS["green"])
        self.screen.blit(self.font.render(
            f"HP: {self.player.player_hp}/{self.player.max_hp}", True, COLORS["white"]), (40, SCREEN_HEIGHT // 2 - 80))
        if self.player.shield > 0:
            self.screen.blit(self.font.render(
                f"Щит: {self.player.shield}", True, COLORS["cyan"]), (260, SCREEN_HEIGHT // 2 - 80))

        # ЕМ пипсами
        for i in range(self.player.player_max_em):
            color = COLORS["cyan"] if i < self.player.player_em else COLORS["gray"]
            pygame.draw.circle(self.screen, color, (50 + i * 22, SCREEN_HEIGHT // 2 - 10), 8)
        self.screen.blit(self.small_font.render(
            f"ЕМ {self.player.player_em}/{self.player.player_max_em}", True, COLORS["cyan"]),
            (40, SCREEN_HEIGHT // 2))

        # Карты в руке
        for i, card in enumerate(c.hand):
            r = self.hand_rect(i)
            draw_card_face(self.screen, card, r, self.small_font,
                           dimmed=not c.can_play(card))

        # Кнопка конца хода
        pygame.draw.rect(self.screen, COLORS["white"], self.end_turn_btn, border_radius=6)
        label = self.small_font.render("Конец хода (Space)", True, COLORS["black"])
        self.screen.blit(label, label.get_rect(center=self.end_turn_btn.center))

        # Лог
        y = SCREEN_HEIGHT // 2 + 30
        for line in c.log[-3:]:
            self.screen.blit(self.small_font.render(line, True, COLORS["white"]), (40, y))
            y += 22

    def draw_gameover(self):
        text = self.big_font.render("ВЫ ПОГИБЛИ", True, COLORS["red"])
        self.screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 20)))
        hint = self.font.render("R — начать заново", True, COLORS["white"])
        self.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40)))

    # ---------- цикл ----------
    def run(self):
        clock = pygame.time.Clock()
        running = True
        while running:
            clock.tick(FPS)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    running = False
                else:
                    self.handle_event(event)
            self.draw()
            pygame.display.flip()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    Game().run()
