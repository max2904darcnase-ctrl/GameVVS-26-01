"""Адаптер Android: команды и снимки интерфейса передаются в JSON."""
import json
from boss import Boss
from deck_editor import group_cards
from game_session import GameSession, encode_card
from reward_screen import BOSS_REWARDS
from mobile_storage import Storage

IMAGES = {'Хагалаз': 'hagalaz', 'Иса': 'isa', 'Турисаз': 'thurisaz',
          'Тейваз': 'teivaz', 'Уруз': 'uruz', 'Ансуз': 'ansuz'}
BOSS_OPTIONS = {key: (title, description) for key, title, description in BOSS_REWARDS}


class MobileGame(GameSession):
    def __init__(self, database_path):
        self.storage = Storage(database_path)
        self.profile_id = None
        self.username = ''
        self.revision = 0
        self.message = ''
        self.state = 'auth'

    def command_json(self, action, payload='{}'):
        """Выполняет одну команду, сохраняет результат и возвращает экран.

        revision предотвращает розыгрыш другой карты при запоздалом нажатии.
        Ожидаемые ошибки игрока возвращаются сообщением, ошибки программы
        не скрываются и могут быть показаны/записаны Android-приложением.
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
        profile_id, username = method(str(data.get('username', '')), str(data.get('password', '')))
        saved = self.storage.load(profile_id)
        if saved:
            self._restore(saved)
        else:
            self._new_run()
        self.profile_id, self.username = profile_id, username
        self.revision += 1
        self._save()

    def _card_view(self, card, index=None):
        """Создаёт описание карточки для Kotlin без графических объектов."""
        return dict(key=encode_card(card), index=index, title=card.title,
                    description=card.description, cost=card.cost, rarity=card.rarity,
                    image=IMAGES.get(card.rune, ""), inverted=card.inverted,
                    playable=bool(self.combat and self.combat.is_active and self.combat.can_play(card)))

    def _view(self):
        """Снимок экрана: Android только отображает эти значения."""
        result = dict(state=self.state, revision=self.revision, message=self.message, username=self.username)
        if self.state == 'auth':
            return result
        p = self.player
        result.update(hp=p.player_hp, max_hp=p.max_hp, energy=p.player_em, max_energy=p.player_max_em,
                      shield=p.shield, wins=self.battles_won, level=self.bosses_killed,
                      deck_count=len(p.plyer_deck) + len(p.plyer_deck_reset), pending_boss=self.pending_boss)
        if self.state == 'explore':
            result.update(width=self.WIDTH, height=self.HEIGHT, position=self.position,
                          walls=self.walls, enemies=[dict(x=e.x, y=e.y, boss=isinstance(e, Boss)) for e in self.enemies])
        elif self.state == 'combat':
            enemy = self.combat.enemies[0]
            result.update(hand=[self._card_view(c, i) for i, c in enumerate(self.combat.hand)],
                          enemy=dict(hp=enemy.hp, max_hp=enemy.max_hp, boss=isinstance(enemy, Boss),
                                     shield=getattr(enemy, 'shield', 0), vulnerability=enemy.vulnerability,
                                     weakness=getattr(enemy, 'weakness_type', '')),
                          log=self.combat.log[-6:], draw_count=len(p.plyer_deck),
                          discard_count=len(p.plyer_deck_reset))
        elif self.state == 'reward':
            result['cards'] = [self._card_view(c, i) for i, c in enumerate(self.rewards)]
        elif self.state == 'boss_reward':
            result['options'] = [dict(index=i, title=BOSS_OPTIONS[key][0], description=BOSS_OPTIONS[key][1])
                                 for i, key in enumerate(self.boss_options)]
        elif self.state == 'deck':
            result['cards'] = [dict(self._card_view(card), count=count)
                               for card, count in group_cards(p.plyer_deck)]
        return result

    def _save(self):
        """Сохраняет текущий профиль после каждой команды."""
        if self.profile_id is not None:
            self.storage.save(self.profile_id, self._snapshot())
