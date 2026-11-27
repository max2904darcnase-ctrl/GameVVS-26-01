import random
from config import HAND_DRAW_COUNT, BASE_EM


class CombatState:
    def __init__(self, player, enemies):
        self.player = player
        self.enemies = list(enemies)
        self.draw_bonus = 0
        self.extra_turn_pending = False
        self.base_max_em = player.player_max_em
        self.log = ["Бой начался!"]
        self.is_active = True
        self.victory = False
        self.hand = []

        player.plyer_deck = player.plyer_deck + player.plyer_deck_reset
        player.plyer_deck_reset = []
        random.shuffle(player.plyer_deck)
        player.player_em = player.player_max_em
        self._start_turn(first=True)

    def _rebuild_deck_if_empty(self):
        if not self.player.plyer_deck:
            self.player.plyer_deck = self.player.plyer_deck_reset[:]
            self.player.plyer_deck_reset = []
            random.shuffle(self.player.plyer_deck)

    def _start_turn(self, first=False):
        if not first:
            self.player.restore_resources() 


        need = HAND_DRAW_COUNT + self.draw_bonus
        if len(self.player.plyer_deck) < need and self.player.plyer_deck_reset:
            self.player.plyer_deck.extend(self.player.plyer_deck_reset)
            self.player.plyer_deck_reset = []
            random.shuffle(self.player.plyer_deck)

        self._rebuild_deck_if_empty()
        count = min(need, len(self.player.plyer_deck))
        self.hand = [self.player.plyer_deck.pop() for _ in range(count)]

    def can_play(self, card):
        return card.cost <= self.player.player_em

    def play_card(self, index):
        if not (0 <= index < len(self.hand)):
            return "Нет такой карты"
        card = self.hand[index]
        if card.cost > self.player.player_em:
            self.log.append("Недостаточно ЕМ")
            return "Недостаточно ЕМ"
        enemy = self.enemies[0] if self.enemies else None
        msg = card.apply(self.player, enemy, self)
        self.player.player_em -= card.cost
        self.hand.pop(index)
        self.player.plyer_deck_reset.append(card)
        self.log.append(msg)
        self._check_end()
        return msg

    def end_turn(self):
        if self.extra_turn_pending:
            self.extra_turn_pending = False
            self.player.plyer_deck_reset.extend(self.hand)
            self.hand = []
            self._start_turn() 
            self.log.append("Руна Тейваз: дополнительный ход!")
            return
        for e in self.enemies:
            self.player.take_damage(e.attack)
            self.log.append(f"Враг наносит {e.attack} урона (щит поглотил часть)")
        self.player.plyer_deck_reset.extend(self.hand)
        self.hand = []
        for e in self.enemies:
            if e.vulnerability > 0:
                e.vulnerability -= 1
        self._check_end()
        if self.is_active:
            self._start_turn()

    def _check_end(self):
        self.enemies = [e for e in self.enemies if e.hp > 0]
        if not self.enemies:
            self.is_active = False
            self.victory = True
        elif self.player.player_hp <= 0:
            self.is_active = False
            self.victory = False

    def finish(self):
        """Возврат ресурсов и карт после боя."""

        self.player.plyer_deck_reset.extend(self.hand)
        self.hand = []

        if self.player.plyer_deck_reset:
            self.player.plyer_deck.extend(self.player.plyer_deck_reset)
            self.player.plyer_deck_reset = []
        random.shuffle(self.player.plyer_deck)

        self.player.player_max_em = self.base_max_em
        self.player.player_em = min(self.player.player_em, self.player.player_max_em)
        self.player.shield = 0
