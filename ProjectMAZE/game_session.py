"""Игровые действия Android поверх общих правил лабиринта и боя."""
import asyncio
import logging
import random
import weakref

from actors import Boss, Enemy, Player
from card import card_from_key, create_starting_deck, pick_reward_cards
from combat import CombatState
from config import (TILE_SIZE, TOTAL_LEVELS, ENEMY_SCALE_HP, ENEMY_BASE_COUNT,
                    ENEMY_COUNT_PER_LEVEL, ENEMY_MAX_COUNT)
from maze import Maze
from reward_screen import apply_boss_reward, pick_boss_rewards


def encode_card(card):
    """Сохраняет устойчивый ключ карты вместо картинки и объекта Python."""
    return list(card.save_key())


def decode_card(key):
    """Восстанавливает отдельный экземпляр карты из фиксированного каталога."""
    card = card_from_key(key)
    if card is not None:
        return card
    raise ValueError('В сохранении обнаружена неизвестная карта.')


RENT = 210
MOB_PAY = (10, 15, 20)
MOB_SPRITES = ('enemy_imp', 'enemy_bat', 'enemy_ram')


def enemy_data(enemy):
    return {'boss': isinstance(enemy, Boss), 'values': vars(enemy).copy()}


def restore_enemy(data):
    enemy = Boss() if data['boss'] else Enemy()
    enemy.__dict__.update(data['values'])
    return enemy


# Для каждого лабиринта используем свой генератор случайных чисел.
def build_maze(level, seed):
    scale = 1.0 + (level - 1) * ENEMY_SCALE_HP
    count = min(ENEMY_MAX_COUNT, ENEMY_BASE_COUNT + (level - 1) * ENEMY_COUNT_PER_LEVEL)
    return Maze(TILE_SIZE, enemy_scale=scale, enemy_count=count, boss_level=level - 1,
                rng=random.Random(seed))


# Строим лабиринт и ищем выход в отдельном потоке.
async def generate_maze(level, seed):
    return await asyncio.to_thread(build_maze, level, seed)


# Здесь хранится задача подготовки следующего лабиринта.
class NextMaze:
    def __init__(self, level):
        self.level = level
        self.loop = asyncio.new_event_loop()
        try:
            self.task = self.loop.create_task(generate_maze(level, random.getrandbits(64)))
            # Передаём генерацию в пул до возврата на экран наград.
            self.loop.run_until_complete(asyncio.sleep(0))
        except Exception:
            self.loop.close()
            raise
        # Сессия может исчезнуть без команды выхода, например при замене профиля.
        self.cancel = weakref.finalize(self, self._cancel_task, self.loop, self.task)

    def take(self):
        self.cancel.detach()
        try:
            return self.loop.run_until_complete(self.task)
        finally:
            self.loop.close()

    @staticmethod
    def _cancel_task(loop, task):
        # Уже начатое вычисление завершится со своей отдельной картой.
        task.cancel()
        try:
            loop.run_until_complete(task)
        except asyncio.CancelledError:
            pass
        except Exception:
            logging.exception("Ошибка при отмене подготовки лабиринта")
        finally:
            loop.close()


class GameSession:
    _next_maze = None

    def __init__(self):
        self.message = ""
        self._new_run()

    # ---------- уровни и лабиринт ----------

    def _new_run(self, keep_progress=False):
        """Начинает игру для нового профиля или по команде сброса из меню."""
        self.player = Player()
        if keep_progress:
            self._close_failed_shift()
        else:
            self.balance = 0
            self.keys = 0
            self.completed_once = False
        self._restart_levels()

    def _discard_next_maze(self):
        if self._next_maze is not None:
            self._next_maze.cancel()
            self._next_maze = None

    # Пока игрок выбирает награду, строим следующий лабиринт.
    def _prepare_next_maze(self):
        self._discard_next_maze()
        if self.maze_level < TOTAL_LEVELS:
            try:
                self._next_maze = NextMaze(self.maze_level + 1)
            except (OSError, RuntimeError):
                logging.exception("Фоновая подготовка недоступна. Создадим карту при переходе.")

    def _load_maze(self, level):
        job = self._next_maze
        self._next_maze = None
        if job is not None:
            if job.level != level:
                job.cancel()
            else:
                try:
                    return job.take()
                except Exception:
                    logging.exception("Не удалось подготовить лабиринт. Создаём заново.")
        return build_maze(level, random.getrandbits(64))

    # Расставляем врагов при входе на уровень.
    def _new_level(self):
        level = self.maze_level
        self.world = self._load_maze(level)
        self.enemies = [Enemy(x, y, hp, attack)
                        for x, y, hp, attack in self.world.enemy_spawns()]
        for enemy in self.enemies:
            enemy.sprite = random.choice(MOB_SPRITES)
        self.enemies.append(Boss(*self.world.exit_cell, level=level - 1))
        self.position = list(self.world.start_cell)
        self.route = [self.position]
        self._reveal()
        self.boss_done = False
        self.boss_down_no_key = False
        if self.completed_once and self.keys < level:
            occupied = {(e.x, e.y) for e in self.enemies}
            self.world.key_cell = self.world.pick_key_cell(occupied=occupied)

    def _restart_levels(self, reboot=False):
        """После смерти остаются колода и ключи. Перезагрузка открывает цикл с ключами."""
        self._discard_next_maze()
        if reboot:
            self.player.plyer_deck = create_starting_deck()
            self.player.plyer_deck_reset = []
            self.completed_once = True
            self.keys = 0
        self.player.player_hp = self.player.max_hp
        self.player.player_max_em = self.player.base_em
        self.player.player_em = self.player.base_em
        self.player.shield = 0
        self.player.attack_debuff_turns = 0
        self.earnings = 0
        self.maze_level = 1
        self.battles_won = 0
        self.fighting_boss = False
        self.combat = None
        self.rewards = []
        self.boss_options = []
        self._new_level()
        self.state = 'explore'

    def fight_pay(self, boss):
        return MOB_PAY[self.maze_level - 1] * (3 if boss else 1)

    @property
    def kept_coins(self):
        return self.earnings * 5 // 100

    # После смерти или сброса оставляем 5% заработка за смену.
    def _close_failed_shift(self):
        self.balance += self.kept_coins

    def _advance_level(self):
        """Переход на следующий уровень либо одна из концовок."""
        if self.maze_level >= TOTAL_LEVELS:
            self.balance += self.earnings - RENT
            self.state = 'true_ending' if self.keys >= TOTAL_LEVELS else 'ending'
            self.completed_once = True
        else:
            self.maze_level += 1
            self._new_level()
            self.state = 'explore'

    # ---------- команды ----------

    def act(self, action, data):
        if action == 'restart':
            if self.state in ('ending', 'true_ending'):
                self._restart_levels(reboot=True)
            elif self.state == 'gameover':
                self._restart_levels()
            else:
                self._new_run(keep_progress=True)
            return
        if self.state in ('ending', 'true_ending'):
            raise ValueError('Нажми кнопку в конце истории.')
        if self.state == 'explore':
            if action == 'move':
                self._move(int(data.get('dx', 0)), int(data.get('dy', 0)))
            elif action == 'deck':
                self.state = 'deck'
            else:
                raise ValueError('Это действие сейчас недоступно.')
        elif self.state == 'combat' and action in ('play', 'end_turn'):
            if action == 'play':
                index = int(data.get('index', -1))
                if not 0 <= index < len(self.combat.hand):
                    raise ValueError('Карта уже разыграна.')
                if not self.combat.can_play(self.combat.hand[index]):
                    raise ValueError('Недостаточно ЕМ.')
                self.combat.play_card(index)
            else:
                self.combat.end_turn()
            self._finish_combat()
        elif self.state == 'reward' and action == 'reward':
            index = int(data.get('index', -1))
            if not 0 <= index < len(self.rewards):
                raise ValueError('Выбери одну из предложенных карт.')
            self.player.plyer_deck.append(self.rewards[index])
            self.rewards = []
            self.state = 'explore'
        elif self.state == 'boss_reward' and action == 'reward':
            self._take_boss_reward(int(data.get('index', -1)))
        elif self.state == 'deck':
            if action == 'back':
                self.state = 'explore'
            elif action == 'remove':
                key = data.get('key')
                if len(self.player.plyer_deck) <= 1:
                    raise ValueError('Нельзя удалить последнюю карту.')
                for index, card in enumerate(self.player.plyer_deck):
                    if encode_card(card) == key:
                        self.player.plyer_deck.pop(index)
                        return
                raise ValueError('Карта уже удалена.')
            else:
                raise ValueError('Это действие сейчас недоступно.')
        else:
            raise ValueError('Это действие сейчас недоступно.')

    # ---------- исследование ----------

    # Между центрами соседних клеток два тайла, один из них задаёт стену или проход.
    view_cells = 5

    def _reveal(self):
        tile = self.world.cell_to_tile(*self.position)
        self.visible = self.world.visible_tiles(*tile, radius=self.view_cells - 1)
        self.world.seen.update(self.visible)

    def _move(self, dx, dy):
        """Шаг на одну клетку через открытый проход между соседними тайлами."""
        if abs(dx) + abs(dy) != 1:
            raise ValueError('Можно перемещаться только на одну соседнюю клетку.')
        if not self.world.can_step(*self.position, dx, dy):
            self.message = 'Здесь стена'
            return
        x, y = self.position
        target = [x + dx, y + dy]
        self.position = target
        if len(self.route) > 1 and self.route[-2] == target:
            self.route.pop()
        else:
            self.route.append(target)
        self._reveal()
        if self._take_key(target):
            return
        for enemy in self.enemies:
            if [enemy.x, enemy.y] == target:
                self.enemies.remove(enemy)
                self.fighting_boss = isinstance(enemy, Boss)
                if self.fighting_boss:
                    self.player.player_hp = self.player.max_hp
                self.combat = CombatState(self.player, [enemy])
                self.state = 'combat'
                return

    def _take_key(self, target):
        """Подбор мастер-ключа. True — если уровень или игра сменились."""
        if self.world.key_cell is None or tuple(target) != self.world.key_cell:
            return False
        self.world.key_cell = None
        self.keys += 1
        self.message = f"Мастер-ключ найден · {self.keys}/{TOTAL_LEVELS}"
        if self.boss_down_no_key:
            self.boss_down_no_key = False
            self._advance_level()
            return True
        return False

    # ---------- бой и награды ----------

    def _finish_combat(self):
        """После боя — награды либо экран поражения."""
        if self.combat.is_active:
            return
        victory = self.combat.victory
        self.combat.finish()
        self.combat = None
        if not victory:
            self._discard_next_maze()
            self._close_failed_shift()
            self.state = 'gameover'
            return
        self.battles_won += 1
        self.earnings += self.fight_pay(self.fighting_boss)
        if self.fighting_boss:
            self.fighting_boss = False
            self.boss_done = True       # босс этого уровня убит — не возрождается
            self.boss_options = pick_boss_rewards()
            self.state = 'boss_reward'
            self._prepare_next_maze()
        else:
            self.rewards = pick_reward_cards(3)
            self.state = 'reward'

    def _take_boss_reward(self, index):
        """Применяет улучшение и решает, куда идти дальше."""
        if not 0 <= index < len(self.boss_options):
            raise ValueError('Выбери одну из наград.')
        apply_boss_reward(self.player, self.boss_options[index])
        self.boss_options = []
        if self.completed_once and self.world.key_cell is not None:
            # ключ уровня ещё не взят — остаёмся искать его
            self.boss_down_no_key = True
            self.state = 'explore'
            return
        self.boss_down_no_key = False
        self._advance_level()

    # ---------- сохранение ----------

    def _snapshot(self):
        """Полное сохранение: лабиринт, карта, бой, ключи и прогресс."""
        player = vars(self.player).copy()
        for name in ('plyer_deck', 'plyer_deck_reset'):
            player[name] = [encode_card(c) for c in player[name]]
        combat = None
        if self.combat:
            combat = {key: value for key, value in vars(self.combat).items()
                      if key not in ('player', 'enemies', 'hand', 'exhausted')}
            combat.update(enemies=[enemy_data(e) for e in self.combat.enemies],
                          hand=[encode_card(c) for c in self.combat.hand],
                          exhausted=[encode_card(c) for c in self.combat.exhausted])
        return dict(version=2, state=self.state, player=player, combat=combat,
                    maze_level=self.maze_level, keys=self.keys,
                    completed_once=self.completed_once,
                    boss_done=self.boss_done, boss_down_no_key=self.boss_down_no_key,
                    battles_won=self.battles_won, balance=self.balance, earnings=self.earnings,
                    maze_json=self.world.maze_to_json(),
                    seen=[list(c) for c in sorted(self.world.seen)],
                    position=self.position, route=self.route,
                    key_cell=list(self.world.key_cell) if self.world.key_cell else None,
                    enemies=[enemy_data(e) for e in self.enemies],
                    rewards=[encode_card(c) for c in self.rewards],
                    boss_options=self.boss_options)

    def _restore(self, saved):
        """Восстанавливает объекты из JSON: тот же лабиринт, та же карта."""
        self._discard_next_maze()
        version = saved.get('version')
        if version not in (1, 2):
            raise ValueError('Версия сохранения не поддерживается.')
        self.player = Player()
        values = saved['player'].copy()
        for name in ('plyer_deck', 'plyer_deck_reset'):
            values[name] = [decode_card(key) for key in values[name]]
        vars(self.player).update(values)
        self.state = saved['state']
        self.battles_won = saved['battles_won']
        self.balance = saved.get('balance', 0)
        self.earnings = saved.get('earnings', 0)
        self.boss_options = saved['boss_options']
        if version == 1:
            # В старой версии были комнаты. Продолжаем забег в новом лабиринте
            # с теми же улучшениями, колодой, текущим боем или выбором награды.
            self.keys = 0
            self.completed_once = False
            earned = saved['bosses_killed'] - int(self.state == 'boss_reward')
            self.maze_level = min(TOTAL_LEVELS, max(1, earned + 1))
            self._new_level()
            if self.state == 'boss_reward' or (saved['fighting_boss'] and saved['combat']):
                self.enemies = [e for e in self.enemies if not isinstance(e, Boss)]
                self.boss_done = self.state == 'boss_reward'
        else:
            for name in ('maze_level', 'keys', 'completed_once', 'boss_done',
                         'boss_down_no_key', 'position'):
                setattr(self, name, saved[name])
            self.world = Maze(TILE_SIZE, key_cell=saved['key_cell'], maze_json=saved['maze_json'])
            self.world.seen = {tuple(c) for c in saved['seen']}
            self.route = saved.get('route', [self.position])
            self._reveal()
            self.enemies = [restore_enemy(e) for e in saved['enemies']]
        self.rewards = [decode_card(key) for key in saved['rewards']]
        self.combat = None
        self.fighting_boss = False
        if saved['combat']:
            # __init__ перетасовал бы колоду: заполняем поля напрямую
            self.combat = CombatState.__new__(CombatState)
            data = saved['combat'].copy()
            data['enemies'] = [restore_enemy(e) for e in data['enemies']]
            for name in ('hand', 'exhausted'):
                data[name] = [decode_card(key) for key in data[name]]
            self.combat.__dict__.update(data)
            self.combat.player = self.player
            self.fighting_boss = isinstance(self.combat.enemies[0], Boss)
        if self.state == 'boss_reward' or (self.boss_down_no_key and self.state != 'gameover'):
            self._prepare_next_maze()
