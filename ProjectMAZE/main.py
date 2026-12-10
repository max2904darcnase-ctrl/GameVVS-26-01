# main.py
import pygame
import sys
import config
from config import (SCREEN_WIDTH, SCREEN_HEIGHT, FPS, COLORS, TILE_SIZE,
                    to_virtual, BOSS_AFTER_BATTLES, ENEMY_SCALE_HP,
                    ENEMY_BASE_COUNT, ENEMY_COUNT_PER_LEVEL, ENEMY_MAX_COUNT)
from player import Player
from world import World
from combat import CombatState
from card import draw_card_face, pick_reward_cards, create_starting_deck
from reward_screen import RewardScreen, BossReward
from deck_editor import DeckEditor
from boss import Boss, WEAKNESS_TEXT
import db

HAND_CARD_W, HAND_CARD_H = 90, 144


class Game:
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

        self.state = "explore"   # explore / combat / reward / boss_reward / deck_editor / gameover
        self.user = user
        self.bosses_killed = db.load_difficulty(user["id"]) if user else 0
        self.battles_won = 0
        self.pending_boss = False
        self.pending_boss_reward = False

        self.new_world()
        self.player = Player(TILE_SIZE, TILE_SIZE)
        from card import create_starting_deck
        saved = db.load_deck(user["id"]) if user else None
        self.player.plyer_deck = saved if saved else create_starting_deck()
        if user:
            stats = db.load_stats(user["id"])
            if stats and stats[0]:
                (base_em, base_hand, attack_mult, start_shield, regen) = stats
                self.player.base_em = base_em
                self.player.base_hand = base_hand
                self.player.attack_mult = attack_mult
                self.player.start_shield = start_shield
                self.player.regen = regen
                self.player.player_max_em = base_em
                self.player.player_em = base_em

        self.combat = None
        self.reward = None
        self.boss_reward = None
        self.editor = None
        self.end_turn_btn = pygame.Rect(SCREEN_WIDTH - 180, SCREEN_HEIGHT - 190, 160, 40)

    def save_profile(self):
        if self.user:
            db.save_deck(self.user["id"], self.player.plyer_deck)
            db.save_stats(self.user["id"], self.player.base_em, self.player.base_hand,
                          self.player.attack_mult, self.player.start_shield,
                          self.player.regen)
            db.save_difficulty(self.user["id"], self.bosses_killed)

    def new_world(self):
        level = self.bosses_killed
        scale = 1.0 + level * ENEMY_SCALE_HP
        count = min(ENEMY_MAX_COUNT, ENEMY_BASE_COUNT + level * ENEMY_COUNT_PER_LEVEL)
        start = (0, 0)   # герой стартует в угловой клетке, на сетке
        self.world = World(SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE, start,
                           enemy_scale=scale, enemy_count=count, boss_level=level)
        if self.pending_boss:
            self.world.spawn_boss(start)
            self.pending_boss = False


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
            if self.reward.done:
                self.state = "explore"
                self.reward = None
                self.save_profile()
        elif self.state == "boss_reward":
            self.boss_reward.handle_event(event)
            if self.boss_reward.done:
                self.state = "explore"
                self.boss_reward = None
                self.save_profile()
        elif self.state == "deck_editor":
            if self.editor.handle_event(event) == "close":
                self.state = "explore"
                self.editor = None
                self.save_profile()
        elif self.state == "gameover":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                from card import create_starting_deck
                self.bosses_killed = 0
                self.battles_won = 0
                self.player = Player(32, 32)
                self.player.plyer_deck = create_starting_deck()
                self.new_world()
                self.state = "explore"
                self.save_profile()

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
                self.pending_boss_reward = isinstance(hit, Boss)
                self.world.enemies.remove(hit)
                if self.pending_boss_reward:
                    self.player.player_hp = self.player.max_hp   # полное ХП перед боссом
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
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                             pygame.K_5, pygame.K_6, pygame.K_7):
                c.play_card(event.key - pygame.K_1)
            elif event.key == pygame.K_SPACE:
                c.end_turn()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.to_virtual(event.pos)   # клик в координатах холста
            for i, card in enumerate(c.hand):
                if self.hand_rect(i).collidepoint(pos):
                    c.play_card(i)
                    break
            else:
                if self.end_turn_btn.collidepoint(pos):
                    c.end_turn()
        if not c.is_active:
            c.finish()
            if c.victory:
                if self.user:
                    db.add_win(self.user["id"])
                self.battles_won += 1
                if self.battles_won % BOSS_AFTER_BATTLES == 0:
                    self.pending_boss = True
                if self.pending_boss_reward:
                    self.pending_boss_reward = False
                    self.bosses_killed += 1   # враги стали сильнее
                    self.boss_reward = BossReward(self.player)
                    self.state = "boss_reward"
                else:
                    self.reward = RewardScreen(self.player, pick_reward_cards(3))
                    self.state = "reward"
            else:
                if self.user:
                    db.add_death(self.user["id"])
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
        elif self.state == "boss_reward":
            self.boss_reward.draw(self.screen, self.font, self.small_font)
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
