# game_session.py — единый игровой цикл для Pygame и Android.
import random
from boss import Boss
from card import build_card_pool, create_starting_deck, pick_reward_cards
from combat import CombatState
from config import (TILE_SIZE, TOTAL_LEVELS, ENEMY_SCALE_HP, ENEMY_BASE_COUNT,
                    ENEMY_COUNT_PER_LEVEL, ENEMY_MAX_COUNT, BOSS_MAX_HP,
                    BOSS_SCALE_HP)
from player import Player
from reward_screen import BOSS_REWARDS
from world import Enemy, World


def encode_card(card):
    """Устойчивый ключ карты вместо картинки и объекта Python."""
    return list(card.key())


_POOL = None

def decode_card(key):
    """Восстанавливает карту из фиксированного каталога по её ключу."""
    global _POOL
    if _POOL is None:
        _POOL = {c.key(): c for c in build_card_pool()}
    card = _POOL.get(tuple(key))
    if card is not None:
        return card
    raise ValueError('В сохранении обнаружена неизвестная карта.')


def pick_boss_rewards():
    """Три случайные постоянные награды за босса (ключи из BOSS_REWARDS)."""
    return random.sample([key for key, _, _ in BOSS_REWARDS], 3)


def apply_boss_reward(player, key):
    """Применяет постоянное улучшение — как BossReward._take на десктопе."""
    if key == 0:
        player.base_em += 2
        player.player_max_em = player.base_em
        player.player_em = player.player_max_em
        player.base_hand += 1
    elif key == 1:
        player.max_hp += 25
        player.player_hp = player.max_hp
    elif key == 2:
        player.attack_mult += 0.2
    elif key == 3:
        player.start_shield += 10
    elif key == 4:
        player.regen += 3


def enemy_data(enemy):
    """Только простые значения: Surface и Rect в JSON не сериализуются."""
    values = {k: v for k, v in vars(enemy).items()
              if isinstance(v, (int, float, str, bool, type(None)))}
    values['x'] = enemy.rect.x
    values['y'] = enemy.rect.y
    return {'boss': isinstance(enemy, Boss), 'values': values}


def restore_enemy(data):
    values = dict(data['values'])
    x, y = values.pop('x'), values.pop('y')
    if data['boss']:
        # Boss не хранит level — вычисляем из сохранённого max_hp
        level = max(0, round((values.get('max_hp', BOSS_MAX_HP) / BOSS_MAX_HP - 1)
                             / max(BOSS_SCALE_HP, 1e-9)))
        enemy = Boss(x, y, level=level)
    else:
        enemy = Enemy(x, y, hp=values.get('hp'), attack=values.get('attack'))
    for k, v in values.items():     # hp, атака, слабость, щит, фаза и т.д.
        setattr(enemy, k, v)
    return enemy


class GameSession:
    def __init__(self):
        self._new_run()

    # ---------- уровни и лабиринт ----------

    def _new_run(self, keep_progress=False):
        """Новый забег. Ключи и флаг первого прохождения переживают смерть."""
        self.player = Player(0, 0)
        self.bosses_killed = 0
        self.battles_won = 0
        self.maze_level = 1
        self.combat = None
        self.rewards = []
        self.boss_options = []
        self.state = 'explore'
        self.boss_done = False          # босс текущего уровня уже убит
        self.boss_down_no_key = False   # босс убит, но ключ не взят — ищем
        self.fighting_boss = False
        if not keep_progress:
            self.keys = 0
            self.completed_once = False
        self._new_level()

    def _new_level(self):
        """Лабиринт уровня: один босс на выходе, ключ — после первого прохождения."""
        level = self.maze_level
        scale = 1.0 + (level - 1) * ENEMY_SCALE_HP
        count = min(ENEMY_MAX_COUNT,
                    ENEMY_BASE_COUNT + (level - 1) * ENEMY_COUNT_PER_LEVEL)
        self.world = World(TILE_SIZE, player_start_cell=(0, 0), enemy_scale=scale,
                           enemy_count=count, boss_level=level - 1)
        self.position = [0, 0]
        if self.completed_once and self.keys < TOTAL_LEVELS:
            self.world.key_cell = self.world.pick_key_cell()

    def _reboot(self):
        """Кнопка «Перезагрузка»: колода — стартовая, уровень и ключи — в ноль."""
        self.player.plyer_deck = create_starting_deck()
        self.player.plyer_deck_reset = []
        self.player.player_hp = self.player.max_hp
        self.player.player_em = self.player.player_max_em
        self.maze_level = 1
        self.bosses_killed = 0
        self.battles_won = 0
        self.keys = 0
        self.completed_once = True      # с этого момента появляются ключи
        self.boss_done = False
        self.boss_down_no_key = False
        self._new_level()
        self.state = 'explore'

    def _advance_level(self):
        """Переход на следующий уровень либо одна из концовок."""
        if self.keys >= TOTAL_LEVELS:
            self.state = 'true_ending'
        elif self.maze_level >= TOTAL_LEVELS:
            self.state = 'ending'
            self.completed_once = True
        else:
            self.maze_level += 1
            self.bosses_killed = self.maze_level - 1
            self.boss_done = False
            self._new_level()
            self.state = 'explore'

    # ---------- команды ----------

    def act(self, action, data):
        if action == 'restart':
            # из концовок — «Перезагрузка» (колода сбрасывается),
            # после смерти — новый забег с сохранением ключей
            if self.state in ('ending', 'true_ending'):
                self._reboot()
            else:
                self._new_run(keep_progress=True)
            return
        if self.state in ('ending', 'true_ending'):
            raise ValueError('Нажми «Перезагрузка».')
        if self.state == 'explore':
            if action == 'move':
                self._move(int(data.get('dx', 0)), int(data.get('dy', 0)))
            elif action == 'deck':
                self.state = 'deck'
            else:
                raise ValueError('Это действие сейчас недоступно.')
        elif self.state == 'combat' and action in ('play', 'end_turn'):
            if action == 'play':
                self.combat.play_card(int(data.get('index', -1)))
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

    def _cell_walkable(self, cx, cy):
        if not (0 <= cx < self.world.cols and 0 <= cy < self.world.rows):
            return False
        return self.world.cell_to_tile(cx, cy) in self.world.walkable

    def _move(self, dx, dy):
        """Перемещает на клетку лабиринта; встреченный враг запускает бой."""
        if abs(dx) + abs(dy) != 1:
            raise ValueError('Можно перемещаться только на одну соседнюю клетку.')
        target = [self.position[0] + dx, self.position[1] + dy]
        if not self._cell_walkable(*target):
            return
        self.position = target
        if self._take_key(target):
            return                      # подбор ключа мог сменить уровень
        for enemy in list(self.world.enemies):
            if self.world.cell_of_pixel(enemy.rect.centerx,
                                        enemy.rect.centery) == tuple(target):
                self.world.enemies.remove(enemy)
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
            self.state = 'gameover'
            return
        self.battles_won += 1
        if self.fighting_boss:
            self.fighting_boss = False
            self.bosses_killed += 1
            self.boss_done = True       # босс этого уровня убит — не возрождается
            self.boss_options = pick_boss_rewards()
            self.state = 'boss_reward'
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
        player = {k: v for k, v in vars(self.player).items()
                  if isinstance(v, (int, float, str, bool, type(None)))}
        for name in ('plyer_deck', 'plyer_deck_reset'):
            player[name] = [encode_card(c) for c in getattr(self.player, name)]
        combat = None
        if self.combat:
            combat = {k: v for k, v in vars(self.combat).items()
                      if isinstance(v, (int, float, str, bool, type(None)))}
            combat.update(enemies=[enemy_data(e) for e in self.combat.enemies],
                          hand=[encode_card(c) for c in self.combat.hand],
                          exhausted=[encode_card(c) for c in self.combat.exhausted],
                          log=list(self.combat.log))
        return dict(version=2, state=self.state, player=player, combat=combat,
                    maze_level=self.maze_level, keys=self.keys,
                    completed_once=self.completed_once,
                    boss_done=self.boss_done, boss_down_no_key=self.boss_down_no_key,
                    battles_won=self.battles_won,
                    maze_json=self.world.maze_to_json(),
                    seen=[list(c) for c in sorted(self.world.seen)],
                    position=self.position,
                    key_cell=list(self.world.key_cell) if self.world.key_cell else None,
                    enemies=[enemy_data(e) for e in self.world.enemies],
                    rewards=[encode_card(c) for c in self.rewards],
                    boss_options=self.boss_options)

    def _restore(self, saved):
        """Восстанавливает объекты из JSON: тот же лабиринт, та же карта."""
        if saved.get('version') != 2:
            raise ValueError('Версия сохранения не поддерживается.')
        self.player = Player(0, 0)
        for key, value in saved['player'].items():
            if key in ('plyer_deck', 'plyer_deck_reset'):
                continue
            setattr(self.player, key, value)
        for name in ('plyer_deck', 'plyer_deck_reset'):
            setattr(self.player, name,
                    [decode_card(key) for key in saved['player'][name]])
        for key in ('state', 'maze_level', 'keys', 'completed_once', 'boss_done',
                    'boss_down_no_key', 'battles_won', 'boss_options', 'position'):
            setattr(self, key, saved[key])
        self.bosses_killed = self.maze_level - 1
        scale = 1.0 + (self.maze_level - 1) * ENEMY_SCALE_HP
        self.world = World(TILE_SIZE, player_start_cell=tuple(self.position),
                           enemy_scale=scale, enemy_count=0,
                           boss_level=self.maze_level - 1,
                           key_cell=saved.get('key_cell'),
                           maze_json=saved.get('maze_json'),
                           boss_done=saved['boss_done'])
        self.world.seen = {tuple(c) for c in saved.get('seen', [])}
        self.world.enemies = Enemy.restore_group(saved['enemies']) \
            if hasattr(Enemy, 'restore_group') else _restore_enemies(saved['enemies'])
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
