#Единый игровой цикл для Pygame и Android.
from boss import Boss
from card import card_from_key, pick_reward_cards
from combat import CombatState
from config import BOSS_AFTER_BATTLES
from player import Player
from reward_screen import apply_boss_reward, pick_boss_rewards
from world import Enemy, ROOM_WIDTH, ROOM_HEIGHT, START_CELL, generate_room


def encode_card(card):
    """Сохраняет устойчивый ключ карты вместо картинки и объекта Python."""
    return list(card.save_key())


def decode_card(key):
    """Восстанавливает отдельный экземпляр карты из фиксированного каталога."""
    card = card_from_key(key)
    if card is not None:
        return card
    raise ValueError('В сохранении обнаружена неизвестная карта.')


def enemy_data(enemy):
    return {'boss': isinstance(enemy, Boss), 'values': vars(enemy).copy()}


def restore_enemy(data):
    enemy = Boss() if data['boss'] else Enemy()
    enemy.__dict__.update(data['values'])
    return enemy


class GameSession:
    WIDTH, HEIGHT = ROOM_WIDTH, ROOM_HEIGHT

    def __init__(self):
        self._new_run()

    def _new_run(self):
        """Создаёт новый забег. Профиль и его пароль остаются прежними."""
        self.player = Player()
        self.bosses_killed = 0
        self.battles_won = 0
        self.pending_boss = False
        self.fighting_boss = False
        self.combat = None
        self.rewards = []
        self.boss_options = []
        self.state = 'explore'
        self.enemies = []
        self._new_room()

    def _new_room(self):
        with_boss = self.pending_boss or any(isinstance(enemy, Boss) for enemy in self.enemies)
        self.walls, self.enemies = generate_room(self.bosses_killed, with_boss)
        self.position = list(START_CELL)
        self.pending_boss = False

    def act(self, action, data):
        """Проверяет допустимость команды для текущего экрана."""
        if action == 'restart':
            self._new_run()
        elif self.state == 'explore':
            if action == 'move':
                self._move(int(data.get('dx', 0)), int(data.get('dy', 0)))
            elif action == 'deck':
                self.state = 'deck'
            elif action == 'room':
                self._new_room()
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

    def _move(self, dx, dy):
        """Перемещает на соседнюю клетку и запускает бой при встрече с врагом."""
        if abs(dx) + abs(dy) != 1:
            raise ValueError('Можно перемещаться только на одну соседнюю клетку.')
        target = [self.position[0] + dx, self.position[1] + dy]
        if not (0 <= target[0] < self.WIDTH and 0 <= target[1] < self.HEIGHT) or target in self.walls:
            return
        self.position = target
        for enemy in self.enemies:
            if [enemy.x, enemy.y] == target:
                self.enemies.remove(enemy)
                self.fighting_boss = isinstance(enemy, Boss)
                if self.fighting_boss:
                    self.player.player_hp = self.player.max_hp
                self.combat = CombatState(self.player, [enemy])
                self.state = 'combat'
                return

    def _finish_combat(self):
        """После боя возвращает карты и открывает награды либо экран поражения."""
        if self.combat.is_active:
            return
        victory = self.combat.victory
        self.combat.finish()
        self.combat = None
        if not victory:
            self.state = 'gameover'
            return
        self.battles_won += 1
        if self.battles_won % BOSS_AFTER_BATTLES == 0:
            self.pending_boss = True
        if self.fighting_boss:
            self.bosses_killed += 1
            self.boss_options = pick_boss_rewards()
            self.state = 'boss_reward'
        else:
            self.rewards = pick_reward_cards(3)
            self.state = 'reward'

    def _take_boss_reward(self, index):
        """Применяет выбранное постоянное улучшение."""
        if not 0 <= index < len(self.boss_options):
            raise ValueError('Выбери одну из наград.')
        apply_boss_reward(self.player, self.boss_options[index])
        self.boss_options = []
        self.state = 'explore'

    def _snapshot(self):
        """Полное сохранение, включая незаконченный бой и уже выпавшие награды."""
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
        return dict(version=1, state=self.state, player=player, combat=combat,
                    bosses_killed=self.bosses_killed, battles_won=self.battles_won,
                    pending_boss=self.pending_boss, fighting_boss=self.fighting_boss,
                    walls=self.walls, position=self.position, enemies=[enemy_data(e) for e in self.enemies],
                    rewards=[encode_card(c) for c in self.rewards], boss_options=self.boss_options)

    def _restore(self, saved):
        """Восстанавливает Python-объекты из JSON без начала нового боя."""
        if saved.get('version') != 1:
            raise ValueError('Версия сохранения не поддерживается.')
        self.player = Player()
        values = saved['player'].copy()
        for name in ('plyer_deck', 'plyer_deck_reset'):
            values[name] = [decode_card(key) for key in values[name]]
        self.player.__dict__.update(values)
        for key in ('state', 'bosses_killed', 'battles_won', 'pending_boss', 'fighting_boss',
                    'walls', 'position', 'boss_options'):
            setattr(self, key, saved[key])
        self.enemies = [restore_enemy(e) for e in saved['enemies']]
        self.rewards = [decode_card(key) for key in saved['rewards']]
        self.combat = None
        if saved['combat']:
            # __init__ перетасовал бы колоду: при загрузке заполняем поля напрямую.
            self.combat = CombatState.__new__(CombatState)
            data = saved['combat'].copy()
            data['enemies'] = [restore_enemy(e) for e in data['enemies']]
            for name in ('hand', 'exhausted'):
                data[name] = [decode_card(key) for key in data[name]]
            self.combat.__dict__.update(data)
            self.combat.player = self.player
