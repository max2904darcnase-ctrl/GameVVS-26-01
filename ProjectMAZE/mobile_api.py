"""Адаптер Android: команды и снимки интерфейса передаются в JSON."""
import json
from boss import Boss
from deck_editor import _group_cards as group_cards
from config import TOTAL_LEVELS
from game_session import GameSession, encode_card
from reward_screen import BOSS_REWARDS
from mobile_storage import Storage

IMAGES = {'Хагалаз': 'hagalaz', 'Иса': 'isa', 'Турисаз': 'thurisaz',
          'Тейваз': 'teivaz', 'Уруз': 'uruz', 'Ансуз': 'ansuz'}
BOSS_OPTIONS = {key: (title, description) for key, title, description in BOSS_REWARDS}

ENDING_STORY = {
    'ending': [
        "И вот вы добрались до конца. Но...",
        "Перед вами три порта для мастер-ключей.",
        "Вы понимаете, что до сих пор заперты здесь. Но...",
        "Перед вами выскакивает системная подсказка:",
        "На каждом уровне кибертюрьмы есть один ключ.",
        "Найдя их все, вы откроете выход отсюда.",
        "Поэтому, дорогой кибер-надзиратель... Верни свою Власть!",
    ],
    'true_ending': [
        "Все мастер-ключи собраны. Три порта открыты.",
        "Ты — кибер-надзиратель, вернувший свою Власть.",
        "Кибертюрьма больше не держит тебя.",
    ],
}


class MobileGame(GameSession):
    def __init__(self, database_path):
        self.storage = Storage(database_path)
        self.profile_id = None
        self.username = ''
        self.revision = 0
        self.message = ''
        self.state = 'auth'

    def command_json(self, action, payload='{}'):
        """Выполняет команду, сохраняет результат и возвращает экран.

        revision предотвращает розыгрыш другой карты при запоздалом нажатии.
        Ожидаемые ошибки игрока возвращаются сообщением; ошибки программы
        не скрываются — их видно Android-приложению.
        """
        data = json.loads(payload)
        self.message = ''
        try:
            if action in ('login', 'register'):
                self._authenticate(action, data)
            elif action == 'state':
                pass
            elif self.profile_id is None:
                raise ValueError('Сначала войди в профиль.')
            elif data.get('revision') != self.revision:
                raise ValueError('Экран уже обновился. Повтори действие.')
            elif action == 'logout':
                self._save()
                self.profile_id = None
                self.username = ''
                self.state = 'auth'
            else:
                self.act(action, data)
                self.revision += 1
                self._save()
        except ValueError as error:
            self.message = str(error)
        return json.dumps(self._view(), ensure_ascii=False)

    def _authenticate(self, action, data):
        """Входит в локальный аккаунт или создаёт его и загружает прогресс."""
        if self.profile_id is not None:
            raise ValueError('Сначала выйди из текущего профиля.')
        method = self.storage.register if action == 'register' else self.storage.login
        profile_id, username = method(str(data.get('username', '')),
                                      str(data.get('password', '')))
        saved = self.storage.load(profile_id)
        if saved:
            try:
                self._restore(saved)
            except ValueError:
                self._new_run()     # старое (версия 1) или битое сохранение
        else:
            self._new_run()
        self.profile_id, self.username = profile_id, username
        self.revision += 1
        self._save()

    def _card_view(self, card, index=None):
        return dict(key=encode_card(card), index=index, title=card.title,
                    description=card.description, cost=card.cost, rarity=card.rarity,
                    image=IMAGES.get(card.rune, ""), inverted=card.inverted,
                    playable=bool(self.combat and self.combat.is_active
                                  and self.combat.can_play(card)))

    def _view(self):
        """Снимок экрана: Android только отображает эти значения."""
        result = dict(state=self.state, revision=self.revision,
                      message=self.message, username=self.username)
        if self.state == 'auth':
            return result
        p = self.player
        result.update(hp=p.player_hp, max_hp=p.max_hp, energy=p.player_em,
                      max_energy=p.player_max_em, shield=p.shield,
                      wins=self.battles_won, level=self.maze_level,
                      deck_count=len(p.plyer_deck) + len(p.plyer_deck_reset),
                      keys=self.keys, total_levels=TOTAL_LEVELS,
                      first_completed=self.completed_once)
        if self.state == 'explore':
            enemies = []
            for e in self.world.enemies:
                cx, cy = self.world.cell_of_pixel(e.rect.centerx, e.rect.centery)
                enemies.append(dict(x=cx, y=cy, boss=isinstance(e, Boss)))
            result.update(
                cols=self.world.cols, rows=self.world.rows,
                grid_w=self.world.grid_w, grid_h=self.world.grid_h,
                grid=self.world.maze_to_json(),     # 1 = стена, 0 = пол
                position=self.position,
                enemies=enemies,
                key=list(self.world.key_cell) if self.world.key_cell else None,
                seen=[list(c) for c in sorted(self.world.seen_cells())],
                need_key=self.boss_down_no_key)
        elif self.state == 'combat':
            enemy = self.combat.enemies[0]
            result.update(hand=[self._card_view(c, i) for i, c in enumerate(self.combat.hand)],
                          enemy=dict(hp=enemy.hp, max_hp=enemy.max_hp,
                                     boss=isinstance(enemy, Boss),
                                     shield=getattr(enemy, 'shield', 0),
                                     vulnerability=enemy.vulnerability,
                                     weakness=getattr(enemy, 'weakness_type', '')),
                          log=self.combat.log[-6:],
                          draw_count=len(p.plyer_deck),
                          discard_count=len(p.plyer_deck_reset))
        elif self.state == 'reward':
            result['cards'] = [self._card_view(c, i) for i, c in enumerate(self.rewards)]
        elif self.state == 'boss_reward':
            result['options'] = [dict(index=i, title=BOSS_OPTIONS[key][0],
                                      description=BOSS_OPTIONS[key][1])
                                 for i, key in enumerate(self.boss_options)]
        elif self.state == 'deck':
            result['cards'] = [dict(self._card_view(card), count=count)
                               for card, count in group_cards(p.plyer_deck)]
        elif self.state in ('ending', 'true_ending'):
            result['story'] = ENDING_STORY[self.state]
            result['button'] = ('Начать новый цикл' if self.state == 'true_ending'
                                else 'Перезагрузка')
        return result

    def _save(self):
        if self.profile_id is not None:
            self.storage.save(self.profile_id, self._snapshot())
