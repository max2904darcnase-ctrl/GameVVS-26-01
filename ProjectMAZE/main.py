# main.py
import pygame
import sys
import config
from config import SCREEN_WIDTH, SCREEN_HEIGHT, FPS, COLORS, TILE_SIZE, to_virtual
from player import load_player_image
from world import World, ROOM_WIDTH, load_enemy_image
from card import draw_card_face
from reward_screen import RewardScreen, BossReward
from deck_editor import DeckEditor
from boss import Boss, WEAKNESS_TEXT, load_boss_image
from game_session import GameSession, encode_card
import db

HAND_CARD_W, HAND_CARD_H = 90, 144


class Game(GameSession):
    def __init__(self, user=None):
        pygame.init()
        # Реальное окно (можно тянуть) и виртуальный холст игры 1280x768
        self.window = pygame.display.set_mode(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
        self.screen = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.letter_scale = 1.0
        self.offset_x, self.offset_y = 0, 0
        pygame.display.set_caption("2D Roguelike: Rune Cards")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Arial", 24)
        self.small_font = pygame.font.SysFont("Arial", 16)
        self.big_font = pygame.font.SysFont("Arial", 40, bold=True)

        super().__init__()
        self.user = user
        if user:
            self.load_profile()
        self.hero_image = load_player_image()
        self.enemy_image = load_enemy_image()
        self.boss_image = load_boss_image()
        self.world = World(((SCREEN_WIDTH - ROOM_WIDTH * TILE_SIZE) // 2, 96),
                           self.enemy_image, self.boss_image)
        self.editor = None
        self.end_turn_btn = pygame.Rect(SCREEN_WIDTH - 180, SCREEN_HEIGHT - 190, 160, 40)
        self._refresh_screen()

    def load_profile(self):
        user_id = self.user["id"]
        saved = db.load_run(user_id)
        if saved:
            self._restore(saved)
            return

        # Профили из ветки 1 хранили колоду и улучшения, а не весь забег.
        self.bosses_killed = db.load_difficulty(user_id)
        self._new_room()
        deck = db.load_deck(user_id)
        if deck:
            self.player.plyer_deck = deck
        stats = db.load_stats(user_id)
        if stats and stats[0]:
            (self.player.base_em, self.player.base_hand, self.player.attack_mult,
             self.player.start_shield, self.player.regen) = stats
            self.player.player_max_em = self.player.base_em
            self.player.restore_resources()

    def save_profile(self, victory=False, defeat=False):
        if self.user:
            db.save_run(self.user["id"], self._snapshot(), victory, defeat)

    def _refresh_screen(self):
        self.reward = RewardScreen(self.rewards, self.choose_reward) if self.state == "reward" else None
        self.boss_reward = BossReward(self.boss_options, self.choose_reward) if self.state == "boss_reward" else None
        if self.state == "deck":
            if self.editor is None:
                self.editor = DeckEditor(self.player, self.remove_card)
        else:
            self.editor = None

    def perform(self, action, **data):
        previous = self.state
        wins = self.battles_won
        self.act(action, data)
        self._refresh_screen()
        self.save_profile(victory=self.battles_won > wins,
                          defeat=previous == "combat" and self.state == "gameover")

    def choose_reward(self, index):
        self.perform("reward", index=index)

    def remove_card(self, card):
        try:
            self.perform("remove", key=encode_card(card))
        except ValueError as error:
            return str(error)
        return f"Удалена: {card.label()}"

    # ---------- масштабирование ----------
    def to_virtual(self, pos):
        return to_virtual(pos)

    def _apply_letterbox(self):
        w, h = self.window.get_size()
        # масштаб по меньшей стороне — картинка целиком влезает, полосы по краям
        self.letter_scale = min(w / SCREEN_WIDTH, h / SCREEN_HEIGHT)
        self.offset_x = (w - int(SCREEN_WIDTH * self.letter_scale)) // 2
        self.offset_y = (h - int(SCREEN_HEIGHT * self.letter_scale)) // 2
        config.SCALE_X = config.SCALE_Y = 1.0 / self.letter_scale
        config.OFFSET_X = self.offset_x
        config.OFFSET_Y = self.offset_y

    def _present(self):
        w, h = self.window.get_size()
        self.window.fill((0, 0, 0))                      # чёрные полосы по краям
        lw = int(SCREEN_WIDTH * self.letter_scale)
        lh = int(SCREEN_HEIGHT * self.letter_scale)
        scaled = pygame.transform.scale(self.screen, (lw, lh))
        self.window.blit(scaled, (self.offset_x, self.offset_y))
        pygame.display.flip()

    # ---------- события ----------
    def handle_event(self, event):
        if self.state == "explore":
            self.explore_event(event)
        elif self.state == "combat":
            self.combat_event(event)
        elif self.state == "reward":
            self.reward.handle_event(event)
        elif self.state == "boss_reward":
            self.boss_reward.handle_event(event)
        elif self.state == "deck":
            if self.editor.handle_event(event) == "close":
                self.perform("back")
        elif self.state == "gameover":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.perform("restart")

    def explore_event(self, event):
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_e:
            self.perform("deck")
        elif event.key == pygame.K_n:
            self.perform("room")
        else:
            directions = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
                          pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
            if event.key in directions:
                dx, dy = directions[event.key]
                self.perform("move", dx=dx, dy=dy)

    def hand_rect(self, i):
        hand = self.combat.hand
        gap = 12
        width = min(HAND_CARD_W, max(20, (SCREEN_WIDTH - gap * (len(hand) + 1)) // len(hand)))
        total = len(hand) * width + (len(hand) - 1) * gap
        x0 = (SCREEN_WIDTH - total) // 2
        return pygame.Rect(x0 + i * (width + gap),
                           SCREEN_HEIGHT - HAND_CARD_H - 20, width, HAND_CARD_H)

    def combat_event(self, event):
        if event.type == pygame.KEYDOWN:
            if pygame.K_1 <= event.key <= pygame.K_7:
                self.perform("play", index=event.key - pygame.K_1)
            elif event.key == pygame.K_SPACE:
                self.perform("end_turn")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.to_virtual(event.pos)
            if self.end_turn_btn.collidepoint(pos):
                self.perform("end_turn")
                return
            for i in range(len(self.combat.hand)):
                if self.hand_rect(i).collidepoint(pos):
                    self.perform("play", index=i)
                    return

    # ---------- отрисовка ----------
    def draw(self):
        self.screen.fill(COLORS["black"])
        if self.state == "explore":
            self.draw_explore()
        elif self.state == "combat":
            self.draw_combat()
        elif self.state == "reward":
            self.reward.draw(self.screen, self.font, self.small_font)
        elif self.state == "boss_reward":
            self.boss_reward.draw(self.screen, self.font, self.small_font)
        elif self.state == "deck":
            self.editor.draw(self.screen, self.font, self.small_font)
        elif self.state == "gameover":
            self.draw_gameover()

    def draw_bar(self, x, y, w, h, value, max_value, color):
        pygame.draw.rect(self.screen, COLORS["red"], (x, y, w, h))
        if max_value > 0:
            pygame.draw.rect(self.screen, color, (x, y, int(w * value / max_value), h))
        pygame.draw.rect(self.screen, COLORS["white"], (x, y, w, h), 1)

    def draw_explore(self):
        self.world.draw(self.screen, self.walls, self.enemies)
        self.screen.blit(self.hero_image, self.world.cell_position(*self.position))
        self.screen.blit(self.font.render(
            f"HP: {self.player.player_hp}/{self.player.max_hp}", True, COLORS["white"]), (10, 10))
        self.screen.blit(self.font.render(
            f"ЕМ: {self.player.player_em}/{self.player.player_max_em}", True, COLORS["cyan"]), (10, 40))
        hint = "Стрелки — движение.  E — колода.  N — новая комната."
        self.screen.blit(self.small_font.render(hint, True, COLORS["lightgray"]),
                         (10, SCREEN_HEIGHT - 30))

    def draw_combat(self):
        c = self.combat
        pygame.draw.rect(self.screen, (40, 20, 60), (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT // 2))
        pygame.draw.rect(self.screen, (30, 30, 30), (0, SCREEN_HEIGHT // 2, SCREEN_WIDTH, SCREEN_HEIGHT // 2))

        if c.enemies:
            e = c.enemies[0]
            sprite = self.boss_image if isinstance(e, Boss) else self.enemy_image
            img = pygame.transform.scale(sprite, (96, 96))
            r = img.get_rect(center=(SCREEN_WIDTH // 2, 130))
            self.screen.blit(img, r)
            self.draw_bar(SCREEN_WIDTH // 2 - 100, 40, 200, 18, e.hp, e.max_hp, COLORS["red"])
            self.screen.blit(self.font.render(
                f"Враг  {e.hp}/{e.max_hp}", True, COLORS["white"]),
                (SCREEN_WIDTH // 2 - 60, 62))
            if isinstance(e, Boss):
                weak = self.small_font.render(
                    f"Слабость: {WEAKNESS_TEXT[e.weakness_type]} урону",
                    True, COLORS["yellow"])
                self.screen.blit(weak, (SCREEN_WIDTH // 2 - 100, 82))
                if e.shield:
                    sh = self.small_font.render(
                        f"Щит босса: {e.shield}", True, COLORS["cyan"])
                    self.screen.blit(sh, (SCREEN_WIDTH // 2 - 100, 100))
                if e.phase2:
                    ph = self.big_font.render("ФАЗА 2", True, COLORS["red"])
                    self.screen.blit(ph, (SCREEN_WIDTH - 200, 20))
            if e.vulnerability > 0:
                self.screen.blit(self.font.render(
                    f"Уязвимость x{e.vulnerability}", True, COLORS["orange"]),
                    (SCREEN_WIDTH // 2 - 90, 190))

        # Игрок
        self.draw_bar(40, SCREEN_HEIGHT // 2 - 50, 200, 18, self.player.player_hp,
                      self.player.max_hp, COLORS["green"])
        self.screen.blit(self.font.render(
            f"HP: {self.player.player_hp}/{self.player.max_hp}", True, COLORS["white"]),
            (40, SCREEN_HEIGHT // 2 - 80))
        if self.player.shield > 0:
            self.screen.blit(self.font.render(
                f"Щит: {self.player.shield}", True, COLORS["cyan"]),
                (260, SCREEN_HEIGHT // 2 - 80))
        if self.player.attack_debuff_turns > 0:
            self.screen.blit(self.font.render(
                f"Атаки -10% ({self.player.attack_debuff_turns})", True, COLORS["purple"]),
                (260, SCREEN_HEIGHT // 2 - 56))

        # ЕМ пипсами
        for i in range(self.player.player_max_em):
            color = COLORS["cyan"] if i < self.player.player_em else COLORS["gray"]
            pygame.draw.circle(self.screen, color,
                               (280 + i * 24, SCREEN_HEIGHT // 2 - 45), 8)

        # рука карт
        for i, card in enumerate(c.hand):
            r = self.hand_rect(i)
            draw_card_face(self.screen, card, r, self.small_font,
                           dimmed=not c.can_play(card))

        # кнопка конца хода
        pygame.draw.rect(self.screen, COLORS["gray"], self.end_turn_btn)
        label = self.font.render("Конец хода", True, COLORS["white"])
        self.screen.blit(label, label.get_rect(center=self.end_turn_btn.center))

        # лог боя (последние строки)
        y = 200
        for line in c.log[-6:]:
            self.screen.blit(self.small_font.render(line, True, COLORS["lightgray"]), (20, y))
            y += 22

    def draw_gameover(self):
        self.screen.fill(COLORS["black"])
        title = self.big_font.render("ВЫ ПОГИБЛИ", True, COLORS["red"])
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 40)))
        hint = self.font.render("R — начать заново", True, COLORS["white"])
        self.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40)))

    # ---------- главный цикл ----------
    def run(self):
        self._apply_letterbox()   # начальные полосы, пока окно не тягали
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.save_profile()
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.VIDEORESIZE:
                    self._apply_letterbox()
                self.handle_event(event)
            self.draw()
            self._present()
            self.clock.tick(FPS)


if __name__ == "__main__":
    from login_window import run_auth
    user = run_auth()
    if user:
        Game(user=user).run()
