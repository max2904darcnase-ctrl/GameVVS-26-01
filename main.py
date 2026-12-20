# main.py
import bisect
import pygame
import sys
import os
import config
from config import (SCREEN_WIDTH, SCREEN_HEIGHT, FPS, COLORS, TILE_SIZE,
                    to_virtual, ENEMY_SCALE_HP, ENEMY_BASE_COUNT,
                    ENEMY_COUNT_PER_LEVEL, ENEMY_MAX_COUNT,
                    MAZE_COLS, MINIMAP_CELL, BIGMAP_CELL, VIEW_TILES,
                    TOTAL_LEVELS)
from player import Player
from world import World
from combat import CombatState
from card import draw_card_face, pick_reward_cards, create_starting_deck
from reward_screen import RewardScreen, BossReward
from deck_editor import DeckEditor
from boss import Boss, WEAKNESS_TEXT
import db
import json

HAND_CARD_W, HAND_CARD_H = 90, 144


class Game:
    def __init__(self, user=None):
        pygame.init()
        # Автоматически разворачиваемся на весь экран
        self.fullscreen = True
        self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        # Прозрачный слой интерфейса: HP, карты, кнопки — как раньше
        self.screen = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        # Непрозрачный слой мира: пол и стены — растягиваем каждый кадр в _present
        self.world_layer = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("2D Roguelike: Rune Cards")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Arial", 24)
        self.small_font = pygame.font.SysFont("Arial", 16)
        self.big_font = pygame.font.SysFont("Arial", 40, bold=True)

        # letterbox: масштаб окна и чёрные полосы по краям
        self.letter_scale = 1.0
        self.offset_x, self.offset_y = 0, 0
        # кэши картинок: (id исходника, размер) -> готовая Surface
        self._world_sprite_cache = {}
        self._icon_cache = {}
        self._world_sprites = []           # спрайты поля текущего кадра
        self._combat_icons = []            # иконки боя текущего кадра

        # подтверждение выхода
        self.prev_state = None
        self.exit_yes_rect = pygame.Rect(0, 0, 0, 0)
        self.exit_no_rect = pygame.Rect(0, 0, 0, 0)

        # миникарта и карта маршрута
        mm_w = MINIMAP_CELL * MAZE_COLS + 12
        self.minimap_rect = pygame.Rect(SCREEN_WIDTH - mm_w - 10, 10, mm_w, mm_w)
        self.map_open = False
        self.route = []

        # ------- состояния и прогресс забега -------
        self.state = "explore"   # explore / combat / reward / boss_reward /
                                 # deck_editor / gameover / ending / true_ending
        self.user = user
        self.bosses_killed = db.load_difficulty(user["id"]) if user else 0
        self.battles_won = 0
        self.pending_boss_reward = False
        self.reboot_btn = pygame.Rect(0, 0, 0, 0)
        self._ending_ready = False  

        # уровень лабиринта, ключи, флаг первого полного прохождения
        self.maze_level = self.bosses_killed + 1
        self.keys = db.load_keys(user["id"]) if user else 0
        self.completed_once = db.load_completed(user["id"]) if user else False
        # что восстановить из сохранения
        self.saved_start_cell = None
        self.saved_enemies_left = None
        self.saved_key_cell = None
        self.boss_done = False          # босс текущего уровня уже убит
        self.boss_down_no_key = False   # босс убит, но ключ не взят — ищем его
        self.saved_maze_json = None
        self.saved_seen = None
        if user:
            prog = db.load_progress(user["id"])
            if prog:
                self.maze_level = prog[0]
                self.bosses_killed = prog[0] - 1
                if prog[1] >= 0 and prog[2] >= 0:
                    self.saved_start_cell = (prog[1], prog[2])
                if prog[3] >= 0:
                    self.saved_enemies_left = prog[3]
                if prog[4] >= 0 and prog[5] >= 0:
                    self.saved_key_cell = (prog[4], prog[5])
                if len(prog) > 6 and prog[6]:
                    self.boss_done = True
            maze_json, seen_json = db.load_map(user["id"])
            if maze_json:
                self.saved_maze_json = maze_json
            try:
                cells = json.loads(seen_json) if seen_json else []
                self.saved_seen = {tuple(c) for c in cells}
            except ValueError:
                self.saved_seen = None

        self.new_world()
        self.player = Player(*self.world.player_start_px())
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

        # восстановление позиции и числа врагов
        if self.saved_start_cell is not None:
            self.player.rect.topleft = self.world.cell_px(*self.saved_start_cell)
        if self.saved_enemies_left is not None:
            self._restore_enemies(self.saved_enemies_left)
            self.saved_enemies_left = None
        # показать окрестности сохранённой точки (туман войны не сохраняем)
        self.world.seen |= self.world.visible_tiles(
            self.player.rect.centerx // TILE_SIZE,
            self.player.rect.centery // TILE_SIZE)

        self.combat = None
        self.reward = None
        self.boss_reward = None
        self.editor = None
        self.end_turn_btn = pygame.Rect(SCREEN_WIDTH - 180, SCREEN_HEIGHT - 190, 160, 40)

        self._apply_letterbox()

    # ---------- сохранение и восстановление ----------
    def save_profile(self):
        if self.user:
            db.save_deck(self.user["id"], self.player.plyer_deck)
            db.save_stats(self.user["id"], self.player.base_em, self.player.base_hand,
                          self.player.attack_mult, self.player.start_shield,
                          self.player.regen)
            db.save_difficulty(self.user["id"], self.bosses_killed)
            if self.world is not None:
                cell = self.world.cell_of_pixel(self.player.rect.centerx,
                                                self.player.rect.centery)
                enemies_left = len([e for e in self.world.enemies
                                    if not isinstance(e, Boss)])
                kx, ky = self.world.key_cell if self.world.key_cell else (-1, -1)
                db.save_progress(self.user["id"], self.maze_level,
                                 cell[0], cell[1], enemies_left, kx, ky,
                                 1 if self.boss_done else 0)
                db.save_map(self.user["id"], self.world.maze_to_json(),
                            json.dumps(sorted(self.world.seen)))
            db.save_keys(self.user["id"], self.keys)
            db.save_completed(self.user["id"], self.completed_once)

    def _restore_enemies(self, enemies_left):
        """Оставляем enemies_left обычных врагов (босс не в счёт)."""
        if enemies_left is None or enemies_left < 0:
            return
        regular = [e for e in self.world.enemies if not isinstance(e, Boss)]
        for e in regular[:max(0, len(regular) - enemies_left)]:
            self.world.enemies.remove(e)

    def new_world(self):
        level = self.maze_level
        scale = 1.0 + (level - 1) * ENEMY_SCALE_HP
        count = min(ENEMY_MAX_COUNT,
                    ENEMY_BASE_COUNT + (level - 1) * ENEMY_COUNT_PER_LEVEL)
        if self.saved_enemies_left is not None:
            count = self.saved_enemies_left
            self.saved_enemies_left = None
        start = self.saved_start_cell if self.saved_start_cell else (0, 0)
        self.saved_start_cell = None
        key_cell = None
        if self.completed_once and self.keys < TOTAL_LEVELS:
            key_cell = self.saved_key_cell
        self.saved_key_cell = None
        self.world = World(TILE_SIZE, player_start_cell=start,
                           enemy_scale=scale, enemy_count=count,
                           boss_level=level - 1, key_cell=key_cell,
                           maze_json=self.saved_maze_json,
                           boss_done=self.boss_done)
        self.saved_maze_json = None      # лабиринт восстановлен — больше не нужен
        if self.saved_seen:
            self.world.seen = set(self.saved_seen)   # карта как была
        self.saved_seen = None
        if self.completed_once and self.keys < TOTAL_LEVELS \
                and self.world.key_cell is None:
            self.world.key_cell = self.world.pick_key_cell()
        self.map_open = False
        self.route = [self.world.start_cell]
        if getattr(self, "player", None) is not None:
            self.player.rect.topleft = self.world.player_start_px()

    # ---------- масштабирование ----------
    def to_virtual(self, pos):
        return to_virtual(pos)

    def _apply_letterbox(self):
        """Вписываем игровую область 1280x768 в окно, полосы — по краям."""
        w, h = self.window.get_size()
        self.letter_scale = min(w / SCREEN_WIDTH, h / SCREEN_HEIGHT)
        self.offset_x = (w - int(SCREEN_WIDTH * self.letter_scale)) // 2
        self.offset_y = (h - int(SCREEN_HEIGHT * self.letter_scale)) // 2
        config.SCALE_X = config.SCALE_Y = 1.0 / self.letter_scale
        config.OFFSET_X = self.offset_x
        config.OFFSET_Y = self.offset_y
        self._world_sprite_cache.clear()
        self._icon_cache.clear()

    def _draw_world_sprite(self, img, cx, cy):
        """Спрайт поля: из исходника, размером под реальный масштаб окна."""
        S = self.letter_scale
        size = max(16, int(round(TILE_SIZE * S)))
        key = (id(img), size)
        if key not in self._world_sprite_cache:
            self._world_sprite_cache[key] = pygame.transform.smoothscale(img, (size, size))
        spr = self._world_sprite_cache[key]
        pos = (int(cx * S) + self.offset_x, int(cy * S) + self.offset_y)
        self.window.blit(spr, spr.get_rect(center=pos))

    def _draw_combat_icon(self, img, cx, cy, base_size):
        """Иконка боя: из исходника, размером под реальный масштаб окна."""
        S = self.letter_scale
        size = max(16, int(round(base_size * S)))
        key = (id(img), size)
        if key not in self._icon_cache:
            self._icon_cache[key] = pygame.transform.smoothscale(img, (size, size))
        icon = self._icon_cache[key]
        pos = (int(cx * S) + self.offset_x, int(cy * S) + self.offset_y)
        self.window.blit(icon, icon.get_rect(center=pos))
        return pygame.Rect(0, 0, size + 8, size + 8).move(
            pos[0] - (size + 8) // 2, pos[1] - (size + 8) // 2)

    def _present(self):
        """Сборка кадра в разрешении окна: мир -> спрайты -> интерфейс -> иконки."""
        S, ox, oy = self.letter_scale, self.offset_x, self.offset_y
        lw = int(SCREEN_WIDTH * S)
        lh = int(SCREEN_HEIGHT * S)
        self.window.fill((0, 0, 0))          # чёрные полосы по краям

        state = self.prev_state if self.state == "exit_confirm" else self.state
        if state == "explore":
            # слой мира растягиваем каждый кадр — камера смещается вместе с игроком
            world = pygame.transform.smoothscale(self.world_layer, (lw, lh))
            self.window.blit(world, (ox, oy))
            for img, (cx, cy) in self._world_sprites:
                self._draw_world_sprite(img, cx, cy)

        ui = pygame.transform.smoothscale(self.screen, (lw, lh))
        self.window.blit(ui, (ox, oy))

        for img, cx, cy, size, frame in self._combat_icons:
            r = self._draw_combat_icon(img, cx, cy, size)
            if frame:
                pygame.draw.rect(self.window, frame, r, 2, border_radius=8)

        pygame.display.flip()

    # ---------- события ----------
    def handle_event(self, event):
        if self.state == "exit_confirm":
            self.exit_confirm_event(event)
            return
        # ESC в редакторе колоды сначала закрывает редактор,
        # и только следующий ESC попросит подтверждение выхода
        if self.state == "deck_editor" and event.type == pygame.KEYDOWN \
                and event.key == pygame.K_ESCAPE:
            self.state = "explore"
            self.editor = None
            self.save_profile()
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.prev_state = self.state
            self.state = "exit_confirm"
            return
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
                self.boss_reward = None
                if self.completed_once and self.world.key_cell is not None:
                    # ключ уровня ещё не взят — остаёмся искать его
                    self.boss_down_no_key = True
                    self.state = "explore"
                elif self.completed_once and self.keys >= TOTAL_LEVELS:
                    self.state = "true_ending"
                elif self.maze_level >= TOTAL_LEVELS:
                    self.state = "ending"
                else:
                    self.maze_level += 1
                    self.bosses_killed = self.maze_level - 1
                    self.boss_done = False
                    self.new_world()
                    self.state = "explore"
                self.save_profile()
        elif self.state in ("ending", "true_ending"):
            self.ending_event(event)
        elif self.state == "deck_editor":
            if self.editor.handle_event(event) == "close":
                self.state = "explore"
                self.editor = None
                self.save_profile()
        elif self.state == "gameover":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.bosses_killed = 0
                self.maze_level = 1
                self.battles_won = 0
                self.saved_start_cell = None
                self.saved_enemies_left = None
                self.boss_done = False          # <-- добавить
                self.boss_down_no_key = False   # <-- добавить
                self.player.player_hp = self.player.max_hp
                self.new_world()
                self.state = "explore"
                self.save_profile()

    def explore_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.to_virtual(event.pos)
            if self.map_open:
                self.map_open = False            # клик по большой карте закрывает её
            elif self.minimap_rect.collidepoint(pos):
                self.map_open = True             # клик по миникарте открывает маршрут
            return
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_e:
            self.editor = DeckEditor(self.player)
            self.state = "deck_editor"
            return
        if event.key == pygame.K_m:
            self.map_open = not self.map_open
            return
        dx, dy = 0, 0
        if event.key == pygame.K_LEFT: dx = -1
        elif event.key == pygame.K_RIGHT: dx = 1
        elif event.key == pygame.K_UP: dy = -1
        elif event.key == pygame.K_DOWN: dy = 1
        if dx or dy:
            old = self.player.rect.topleft
            self.player.move(dx, dy, self.world.walls,
                             (self.world.width, self.world.height))
            if self.player.rect.topleft != old:      # шаг удался — записываем клетку
                cell = self.world.cell_of_pixel(self.player.rect.centerx,
                                                self.player.rect.centery)
                if not self.route or self.route[-1] != cell:
                    self.route.append(cell)
                # подбор мастер-ключа
                if self.world.key_cell and cell == self.world.key_cell:
                    self.world.key_cell = None
                    self.keys += 1
                    self.save_profile()
                    if self.boss_down_no_key:
                        # босс уровня уже убит, ключ собран — идём дальше
                        self.boss_down_no_key = False
                        if self.keys >= TOTAL_LEVELS:
                            self.state = "true_ending"
                        elif self.maze_level >= TOTAL_LEVELS:
                            self.state = "ending"
                        else:
                            self.maze_level += 1
                            self.bosses_killed = self.maze_level - 1
                            self.boss_done = False
                            self.new_world()
                        return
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
            pos = self.to_virtual(event.pos)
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
                if self.pending_boss_reward:
                    self.pending_boss_reward = False
                    self.bosses_killed += 1
                    self.boss_done = True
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
            self.save_profile()

    # ---------- выход с подтверждением ----------
    def exit_confirm_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_y:
                self._quit_game()
            elif event.key in (pygame.K_n, pygame.K_ESCAPE):
                self.state = self.prev_state
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.to_virtual(event.pos)
            if self.exit_yes_rect.collidepoint(pos):
                self._quit_game()
            elif self.exit_no_rect.collidepoint(pos):
                self.state = self.prev_state

    def _quit_game(self):
        self.save_profile()
        pygame.quit()
        sys.exit()

    def draw_exit_confirm(self):
        fog = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        fog.fill((0, 0, 0, 180))
        self.screen.blit(fog, (0, 0))
        box = pygame.Rect(0, 0, 420, 190)
        box.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        pygame.draw.rect(self.screen, (30, 30, 40), box, border_radius=12)
        pygame.draw.rect(self.screen, COLORS["lightgray"], box, 2, border_radius=12)
        title = self.font.render("Выйти из игры?", True, COLORS["white"])
        self.screen.blit(title, title.get_rect(center=(box.centerx, box.y + 42)))
        sub = self.small_font.render("Прогресс сохранится автоматически",
                                     True, COLORS["lightgray"])
        self.screen.blit(sub, sub.get_rect(center=(box.centerx, box.y + 70)))
        self.exit_yes_rect = pygame.Rect(box.x + 50, box.y + 110, 140, 45)
        self.exit_no_rect = pygame.Rect(box.right - 190, box.y + 110, 140, 45)
        pygame.draw.rect(self.screen, COLORS["red"], self.exit_yes_rect, border_radius=8)
        pygame.draw.rect(self.screen, COLORS["green"], self.exit_no_rect, border_radius=8)
        yes = self.font.render("Да (Y)", True, COLORS["white"])
        no = self.font.render("Нет (N)", True, COLORS["white"])
        self.screen.blit(yes, yes.get_rect(center=self.exit_yes_rect.center))
        self.screen.blit(no, no.get_rect(center=self.exit_no_rect.center))

    # ---------- концовки и перезагрузка ----------
    def ending_event(self, event):
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = self.to_virtual(event.pos)
        if not self._ending_done:
            self._ending_done = True
            return
        if self.reboot_btn.collidepoint(pos):
            self.do_reboot()

    def do_reboot(self):
        """Кнопка «Перезагрузка»: колода — стартовая, уровень и ключи — в начало."""
        self.maze_level = 1
        self.bosses_killed = 0
        self.battles_won = 0
        self.keys = 0
        self.completed_once = True
        self.player.plyer_deck = create_starting_deck()
        self.player.player_hp = self.player.max_hp
        self.saved_start_cell = None
        self.saved_enemies_left = None
        self.saved_key_cell = None
        self.boss_done = False          # <-- добавить
        self.boss_down_no_key = False   # <-- добавить
        self.new_world()
        self.state = "explore"
        self.save_profile()
        self._ending_ready = False

    def draw_ending(self):
        true = (self.state == "true_ending")

        # инициализация печаталки — один раз на входе в экран
        if not self._ending_ready:
            self._ending_start = pygame.time.get_ticks()
            self._ending_done = False
            if true:
                self._ending_lines = [
                    "Все мастер-ключи собраны. Три порта открыты.",
                    "Ты — кибер-надзиратель, вернувший свою Власть.",
                    "Кибертюрьма больше не держит тебя.",
                ]
            else:
                self._ending_lines = [
                    "И вот вы добрались до конца. Но...",
                    "Перед вами три порта для мастер-ключей.",
                    "Вы понимаете, что до сих пор заперты здесь. Но...",
                    "Перед вами выскакивает системная подсказка:",
                    "",
                    "На каждом уровне кибертюрьмы есть один ключ.",
                    "Найдя их все, вы откроете выход отсюда.",
                    "Поэтому, дорогой кибер-надзиратель... Верни свою Власть!",
                ]
            self._ending_char_times = []
            t = 0.0
            for line in self._ending_lines:
                line_times = []
                for ch in line:
                    line_times.append(t)
                    t += 0.05
                if line.rstrip().endswith("..."):
                    t += 0.5
                self._ending_char_times.append(line_times)
            self._ending_total = t
            self._ending_ready = True

        elapsed = (pygame.time.get_ticks() - self._ending_start) / 1000.0
        self._ending_done = elapsed >= self._ending_total

        self.screen.fill(COLORS["black"])

        # заголовок — поменьше прежнего
        title = self.font.render("ВЛАСТЬ И СВОБОДА" if true else "КОНЕЦ ПРОХОЖДЕНИЯ",
                                 True, COLORS["gold"] if true else COLORS["yellow"])
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 70)))

        # печатаемая часть текста
        y = 130
        for line, times in zip(self._ending_lines, self._ending_char_times):
            n = 0
            if times:
                # сколько символов этой строки уже должно быть видно
                n = bisect.bisect_right(times, elapsed)
            if n > 0:
                shown = self.small_font.render(line[:n], True, COLORS["white"])
                self.screen.blit(shown, shown.get_rect(
                    center=(SCREEN_WIDTH // 2, y)))
            y += 26
        # мигающий курсор, пока текст печатается
        if not self._ending_done and (elapsed * 2) % 2 < 1:
            pygame.draw.rect(self.screen, COLORS["white"],
                             (SCREEN_WIDTH // 2 + self.font.size("")[0], y - 22, 10, 3))

        # кнопка и подсказка — только после полной печати
        if self._ending_done:
            self.reboot_btn = pygame.Rect(0, 0, 200, 44)
            self.reboot_btn.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 70)
            pygame.draw.rect(self.screen, COLORS["cyan"], self.reboot_btn,
                             border_radius=8)
            label = self.small_font.render(
                "Перезагрузка" if not true else "Начать новый цикл",
                True, COLORS["black"])
            self.screen.blit(label, label.get_rect(center=self.reboot_btn.center))
            hint = self.small_font.render(
                "Нажать на неё?" if not true else "Начать новый цикл",
                True, COLORS["lightgray"])
            self.screen.blit(hint, hint.get_rect(
                center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 30)))
        else:
            self.reboot_btn = pygame.Rect(0, 0, 0, 0)   # пока некликабельна

    # ---------- отрисовка ----------
    def draw(self):
        self.screen.fill((0, 0, 0, 0))       # интерфейсный слой — прозрачный
        self._world_sprites = []
        self._combat_icons = []
        state = self.prev_state if self.state == "exit_confirm" else self.state
        if state == "explore":
            self.draw_explore()
            self.draw_minimap()
            if self.map_open:
                self.draw_bigmap()
        elif state == "combat":
            self.draw_combat()
        elif state == "reward":
            self.reward.draw(self.screen, self.font, self.small_font)
        elif state == "boss_reward":
            self.boss_reward.draw(self.screen, self.font, self.small_font)
        elif state == "deck_editor":
            self.editor.draw(self.screen, self.font, self.small_font)
        elif state == "gameover":
            self.draw_gameover()
        elif state in ("ending", "true_ending"):
            self.draw_ending()
        if self.state == "exit_confirm":
            self.draw_exit_confirm()

    def draw_bar(self, x, y, w, h, value, max_value, color):
        pygame.draw.rect(self.screen, COLORS["red"], (x, y, w, h))
        if max_value > 0:
            pygame.draw.rect(self.screen, color, (x, y, int(w * value / max_value), h))
        pygame.draw.rect(self.screen, COLORS["white"], (x, y, w, h), 1)

    def draw_explore(self):
        T = TILE_SIZE
        view_w = VIEW_TILES * T              # окно обзора: 5x5 клеток
        view_off_x = (SCREEN_WIDTH - view_w) // 2
        view_off_y = (SCREEN_HEIGHT - view_w) // 2

        # камера жёстко привязана к игроку (с упором в границы мира)
        ptx = self.player.rect.centerx // T
        pty = self.player.rect.centery // T
        visible = self.world.visible_tiles(ptx, pty)
        self.world.seen |= visible           # туман войны: запоминаем исследованное
        cam_x = ptx * T + T // 2 - view_w // 2
        cam_y = pty * T + T // 2 - view_w // 2
        cam_x = max(0, min(cam_x, self.world.width - view_w))
        cam_y = max(0, min(cam_y, self.world.height - view_w))

        # неисследованное — чёрный туман, исследованное вне обзора — затемнено
        self.world_layer.fill((0, 0, 0))
        self.world.draw(self.world_layer, cam=(cam_x, cam_y),
                        visible=visible, view_off=(view_off_x, view_off_y))

        # спрайты поля — только те, что в зоне обзора; координаты — экранные
        def to_screen(wx, wy):
            return (wx - cam_x + view_off_x, wy - cam_y + view_off_y)

        # ключ уровня (в слое мира — честно скрывается туманом войны)
        if self.world.key_cell:
            kx, ky = self.world.cell_px(*self.world.key_cell)
            if (kx // T, ky // T) in visible:
                self._world_sprites.append((self.world.key_image(),
                                            to_screen(kx + T // 2, ky + T // 2)))

        for e in self.world.enemies:
            if (e.rect.centerx // T, e.rect.centery // T) in visible:
                img = getattr(e, "original_image", None) or e.image
                self._world_sprites.append((img, to_screen(e.rect.centerx, e.rect.centery)))
        img = getattr(self.player, "original_image", None) or self.player.image
        self._world_sprites.append(
            (img, to_screen(self.player.rect.centerx, self.player.rect.centery)))

        # интерфейс поверх мира
        self.screen.blit(self.font.render(
            f"HP: {self.player.player_hp}/{self.player.max_hp}", True, COLORS["white"]), (10, 10))
        self.screen.blit(self.font.render(
            f"ЕМ: {self.player.player_em}/{self.player.player_max_em}", True, COLORS["cyan"]), (10, 40))
        if self.completed_once:
            self.screen.blit(self.small_font.render(
                f"Мастер-ключи: {self.keys}/{TOTAL_LEVELS}", True, COLORS["gold"]),
                (10, 70))
        if self.boss_down_no_key:
            self.screen.blit(self.small_font.render(
                "Ключ уровня не найден — обыщите лабиринт!", True, COLORS["gold"]),
                (10, 90))
        hint = "Столкнись с врагом для боя.  E — колода, M — карта"
        if not self.world.enemies:
            hint = "E — колода, M — карта маршрута, ESC — выход"
        self.screen.blit(self.small_font.render(hint, True, COLORS["lightgray"]),
                         (10, SCREEN_HEIGHT - 30))

    def draw_minimap(self):
        mm = self.minimap_rect
        pygame.draw.rect(self.screen, (0, 0, 0), mm)
        pygame.draw.rect(self.screen, COLORS["lightgray"], mm, 1)
        c = MINIMAP_CELL
        x0, y0 = mm.x + 6, mm.y + 6
        seen = self.world.seen_cells()
        for (cx, cy) in seen:
            pygame.draw.rect(self.screen, COLORS["gray"],
                             (x0 + cx * c, y0 + cy * c, c, c))
        boss = next((e for e in self.world.enemies if isinstance(e, Boss)), None)
        if boss:
            bc = self.world.cell_of_pixel(boss.rect.centerx, boss.rect.centery)
            if bc in seen:
                pygame.draw.rect(self.screen, COLORS["red"],
                                 (x0 + bc[0] * c, y0 + bc[1] * c, c, c))
        if self.world.key_cell and self.world.key_cell in seen:
            kc = self.world.key_cell
            pygame.draw.rect(self.screen, COLORS["gold"],
                             (x0 + kc[0] * c, y0 + kc[1] * c, c, c))
        pc = self.world.cell_of_pixel(self.player.rect.centerx, self.player.rect.centery)
        pygame.draw.rect(self.screen, COLORS["green"],
                         (x0 + pc[0] * c, y0 + pc[1] * c, c, c))

    def draw_bigmap(self):
        fog = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        fog.fill((0, 0, 0, 220))
        self.screen.blit(fog, (0, 0))
        c = BIGMAP_CELL
        mw = self.world.cols * c
        mh = self.world.rows * c
        x0 = (SCREEN_WIDTH - mw) // 2
        y0 = (SCREEN_HEIGHT - mh) // 2
        pygame.draw.rect(self.screen, (10, 25, 20),
                         (x0 - 10, y0 - 10, mw + 20, mh + 20), border_radius=10)
        seen = self.world.seen_cells()
        for (cx, cy) in seen:
            pygame.draw.rect(self.screen, COLORS["gray"],
                             (x0 + cx * c, y0 + cy * c, c, c))
        boss = next((e for e in self.world.enemies if isinstance(e, Boss)), None)
        if boss:
            bc = self.world.cell_of_pixel(boss.rect.centerx, boss.rect.centery)
            if bc in seen:
                pygame.draw.rect(self.screen, COLORS["red"],
                                 (x0 + bc[0] * c, y0 + bc[1] * c, c, c))
        if self.world.key_cell and self.world.key_cell in seen:
            kc = self.world.key_cell
            pygame.draw.rect(self.screen, COLORS["gold"],
                             (x0 + kc[0] * c, y0 + kc[1] * c, c, c))
        # маршрут игрока — жёлтая ломаная по центрам клеток
        if len(self.route) > 1:
            pts = [(x0 + cx * c + c // 2, y0 + cy * c + c // 2)
                   for cx, cy in self.route]
            pygame.draw.lines(self.screen, COLORS["yellow"], False, pts, 2)
        pc = self.world.cell_of_pixel(self.player.rect.centerx, self.player.rect.centery)
        pygame.draw.rect(self.screen, COLORS["green"],
                         (x0 + pc[0] * c, y0 + pc[1] * c, c, c))
        label = self.small_font.render(
            "Маршрут игрока.  Клик или M — закрыть", True, COLORS["lightgray"])
        self.screen.blit(label, label.get_rect(center=(SCREEN_WIDTH // 2, y0 + mh + 34)))

    def draw_combat(self):
        c = self.combat
        is_boss_fight = bool(c.enemies) and isinstance(c.enemies[0], Boss)
        if is_boss_fight:
            # мрачный зелёный фон арены босса
            self.screen.fill((5, 40, 30))
        else:
            pygame.draw.rect(self.screen, (40, 20, 60), (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT // 2))
            pygame.draw.rect(self.screen, (30, 30, 30), (0, SCREEN_HEIGHT // 2, SCREEN_WIDTH, SCREEN_HEIGHT // 2))

        if c.enemies:
            e = c.enemies[0]
            self._combat_icons.append(
                (getattr(e, "original_image", None) or e.image,
                 SCREEN_WIDTH // 2, 200, 128 if isinstance(e, Boss) else 96, None))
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
                    (SCREEN_WIDTH // 2 - 90, 290))

        # Игрок
        self.draw_bar(40, SCREEN_HEIGHT // 2 - 50, 200, 18, self.player.player_hp,
                      self.player.max_hp, COLORS["green"])
        frame = COLORS["cyan"] if self.player.shield > 0 else None
        self._combat_icons.append(
            (getattr(self.player, "original_image", None) or self.player.image,
             140, SCREEN_HEIGHT // 2 + 100, 200, frame))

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

        # история боя — панель справа
        panel = pygame.Rect(SCREEN_WIDTH - 340, 180, 320, 300)
        overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, panel.topleft)
        pygame.draw.rect(self.screen, COLORS["gray"], panel, 1, border_radius=8)
        self.screen.blit(self.font.render("Бой", True, COLORS["yellow"]),
                         (panel.x + 12, panel.y + 8))

        y = panel.y + 44
        lines = []
        for entry in c.log[-12:]:
            words = entry.split()
            cur = ""
            for w in words:
                if self.small_font.size(cur + w)[0] > panel.width - 24:
                    lines.append(cur)
                    cur = w + " "
                else:
                    cur += w + " "
            lines.append(cur)
        for line in lines[-11:]:
            self.screen.blit(self.small_font.render(line.strip(), True, COLORS["lightgray"]),
                             (panel.x + 12, y))
            y += 20
        if y > panel.bottom - 20:
            self.screen.blit(self.small_font.render("...", True, COLORS["gray"]),
                             (panel.x + panel.width - 30, panel.bottom - 22))

    def draw_gameover(self):
        self.screen.fill(COLORS["black"])
        title = self.big_font.render("ВЫ ПОГИБЛИ", True, COLORS["red"])
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 40)))
        hint = self.font.render("R — начать заново", True, COLORS["white"])
        self.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40)))

    # ---------- главный цикл ----------
    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    if self.state == "exit_confirm":
                        self._quit_game()
                    else:
                        self.prev_state = self.state
                        self.state = "exit_confirm"
                    continue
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
