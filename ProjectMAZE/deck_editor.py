# deck_editor.py
from card import draw_card_face
from config import COLORS, SCREEN_WIDTH, SCREEN_HEIGHT, RARITY_ORDER, to_virtual

CARD_W, CARD_H = 90, 144
COLS = 7


def _layout(n):
    import pygame
    rects = []
    margin_x, top, gap_x, gap_y = 40, 70, 20, 40
    for i in range(n):
        col, row = i % COLS, i // COLS
        rects.append(pygame.Rect(margin_x + col * (CARD_W + gap_x),
                                 top + row * (CARD_H + gap_y), CARD_W, CARD_H))
    return rects


def group_cards(deck):
    counts = {}
    order = []
    for c in deck:
        k = c.key()
        if k not in counts:
            counts[k] = [c, 0]
            order.append(k)
        counts[k][1] += 1
    groups = [(counts[k][0], counts[k][1]) for k in order]
    groups.sort(key=lambda g: RARITY_ORDER.index(g[0].rarity))
    return groups


class DeckEditor:
    def __init__(self, player):
        self.player = player
        self.message = "Клик по карте — убрать одну копию. ESC — выйти."

    def handle_event(self, event):
        import pygame
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "close"
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = to_virtual(event.pos)   # клик из координат окна -> холст
            groups = group_cards(self.player.plyer_deck)
            for (card, cnt), r in zip(groups, _layout(len(groups))):
                if r.collidepoint(pos):
                    if len(self.player.plyer_deck) <= 1:
                        self.message = "Нельзя удалить последнюю карту!"
                    else:
                        self.player.plyer_deck.remove(card)
                        self.message = f"Удалена: {card.label()}"
                    break
        return None

    def draw(self, screen, font, small_font):
        screen.fill(COLORS["black"])
        title = font.render("Редактор колоды", True, COLORS["white"])
        screen.blit(title, (20, 15))
        groups = group_cards(self.player.plyer_deck)
        rects = _layout(len(groups))
        for (card, cnt), r in zip(groups, rects):
            draw_card_face(screen, card, r, small_font, count=cnt)
        info = small_font.render(
            f"Карт в колоде: {len(self.player.plyer_deck)}    {self.message}",
            True, COLORS["lightgray"])
        screen.blit(info, (20, SCREEN_HEIGHT - 30))
