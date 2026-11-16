# -*- coding: utf-8 -*-
"""
Игровое приложение: аккаунты игроков (SQLite, две связанные таблицы)
+ игра «Лабиринт» на Pygame (с фоном Фон_02.jpg, если файл лежит рядом).

Запуск: python maze_app.py
Библиотеки: pygame (pip install pygame), tkinter входит в стандартную поставку.
"""

import os
import sqlite3
import hashlib
from random import randint

import tkinter as tk
from tkinter import messagebox

import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "players.db")

# ---------- РАЗМЕР ОКНА (задаётся независимо от лабиринта) ----------
WINDOW_W = 1000*1.2     # ширина окна, пикселей
WINDOW_H = 667*1.2     # высота окна, пикселей
PANEL_H = 70       # высота панели статов сверху
FPS = 60

# Цвета клеток и надписей
COLORS = {
    "bg":      (20, 22, 35),      # фон, если нет картинки
    "grid":    (40, 43, 66, 100),      # клетки-пол
    "outline": (15, 16, 26),      # линии сетки
    "player":  (63, 163, 77),     # игрок
    "monster": (192, 57, 43),     # монстр
    "text":    (255, 255, 255),
    "dim":     (0, 0, 0),
}

# ============================ БАЗА ДАННЫХ ============================

def db_connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db_connect() as conn:
        # Таблица аккаунтов
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                login         TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)
        # Таблица статистики, связана с users через внешний ключ
        conn.execute("""
            CREATE TABLE IF NOT EXISTS stats (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                maze_best_level INTEGER DEFAULT 0,
                maze_kills      INTEGER DEFAULT 0,
                games           INTEGER DEFAULT 0,
                updated_at      TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def register_user(login, password):
    try:
        with db_connect() as conn:
            cur = conn.execute(
                "INSERT INTO users (login, password_hash) VALUES (?, ?)",
                (login, hash_password(password)),
            )
            user_id = cur.lastrowid
            conn.execute("INSERT INTO stats (user_id) VALUES (?)", (user_id,))
        return True
    except sqlite3.IntegrityError:
        return False  # такой логин уже занят

def check_login(login, password):
    with db_connect() as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE login = ? AND password_hash = ?",
            (login, hash_password(password)),
        ).fetchone()
    return row[0] if row else None

def get_stats(user_id):
    with db_connect() as conn:
        row = conn.execute(
            "SELECT maze_best_level, maze_kills, games "
            "FROM stats WHERE user_id = ?", (user_id,)
        ).fetchone()
    return {"maze_best_level": row[0], "maze_kills": row[1], "games": row[2]}

def save_maze_result(user_id, level, kills):
    with db_connect() as conn:
        conn.execute("""
            UPDATE stats SET maze_best_level = MAX(maze_best_level, ?),
                             maze_kills = maze_kills + ?,
                             games = games + 1,
                             updated_at = datetime('now', 'localtime')
            WHERE user_id = ?
        """, (level, kills, user_id))

# ============================ ИГРА «ЛАБИРИНТ» (PYGAME) ============================

class MazeGame:
    """Лабиринт на Pygame. Управление: W/A/S/D (и стрелки), Esc — выход.

    Окно имеет фиксированный размер (WINDOW_W x WINDOW_H), а карта
    масштабируется под него: размер клетки подбирается автоматически,
    поле центрируется. Размер лабиринта (число строк и столбцов) от
    размера окна не зависит.

    Возвращает (уровень, убито_монстров) при завершении.
    """

    def __init__(self, user_login):
        self.login = user_login
        self.a = randint(7, 10)           # строки (размер лабиринта)
        self.b = randint(7, 10)           # столбцы (размер лабиринта)
        self.level = 1
        self.hp_max = randint(5, 10)
        self.hp = self.hp_max
        self.attack = 1
        self.kills = 0
        self.kills_this_level = 0
        self.x = self.y = 0
        self.result = None                # "win" / "death" / "quit"
        self.flash = 0.0                  # таймер вспышки при ударе

        self.new_map()
        self.update_layout()

        pygame.init()
        pygame.display.set_caption(f"Лабиринт — {user_login}")
        # окно всегда одного размера, независимо от карты
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()

        self.font = pygame.font.SysFont("consolas", 22)
        self.font_big = pygame.font.SysFont("consolas", 34, bold=True)
        self.font_small = pygame.font.SysFont("consolas", 16)

        # Фон из «монеток»: Фон_02.jpg, если лежит рядом с программой.
        # Растягивается один раз под размер окна, при смене уровня
        # масштабировать заново не нужно — окно не меняется.
        self.background = None
        bg_path = os.path.join(BASE_DIR, "Фон_02.jpg")
        if os.path.exists(bg_path):
            bg = pygame.image.load(bg_path).convert()
            self.background = pygame.transform.smoothscale(
                bg, (WINDOW_W, WINDOW_H))

        self.move_cooldown = 0.0   # задержка между шагами, чтобы не лететь мгновенно

    def update_layout(self):
        """Подгоняет размер клетки и отступы под фиксированное окно.

        Размер окна не меняется: клетка вычисляется так, чтобы поле
        заняло максимум места под панелью статов, а само поле
        центрируется по горизонтали и вертикали.
        """
        avail_w = WINDOW_W                      # ширина под поле
        avail_h = WINDOW_H - PANEL_H            # высота под поле
        self.cell = max(10, min(avail_w // self.b, avail_h // self.a))
        field_w = self.cell * self.b
        field_h = self.cell * self.a
        self.field_x = (WINDOW_W - field_w) // 2          # отступ слева
        self.field_y = PANEL_H + (avail_h - field_h) // 2 # отступ сверху

    def new_map(self):
        self.monsters = set()
        count = randint(5 + 3 * self.level, 20)
        for _ in range(count):
            xm, ym = randint(0, self.a - 1), randint(0, self.b - 1)
            if (xm, ym) != (0, 0):
                self.monsters.add((xm, ym))

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            self.flash = max(0.0, self.flash - dt)
            self.move_cooldown = max(0.0, self.move_cooldown - dt)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.result = self.result or "quit"
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.result = self.result or "quit"
                        running = False
                    elif self.move_cooldown == 0 and self.result is None:
                        moved = False
                        if event.key in (pygame.K_w, pygame.K_UP):
                            moved = self.try_step(-1, 0)
                        elif event.key in (pygame.K_s, pygame.K_DOWN):
                            moved = self.try_step(1, 0)
                        elif event.key in (pygame.K_a, pygame.K_LEFT):
                            moved = self.try_step(0, -1)
                        elif event.key in (pygame.K_d, pygame.K_RIGHT):
                            moved = self.try_step(0, 1)
                        if moved:
                            self.move_cooldown = 0.12

            self.draw()
            pygame.display.flip()

            if self.result in ("win", "death"):
                # показываем финальный экран пару секунд, затем выходим
                pygame.time.wait(1800)
                running = False

        pygame.quit()
        return self.level, self.kills

    def try_step(self, dx, dy):
        # тороидальный лабиринт: выходя за край, появляешься с другой стороны
        self.x = (self.x + dx) % self.a
        self.y = (self.y + dy) % self.b

        # бой, если на клетке монстр
        if (self.x, self.y) in self.monsters:
            self.monsters.discard((self.x, self.y))
            self.kills += 1
            self.kills_this_level += 1
            self.hp -= self.attack
            self.flash = 0.25

        if self.hp <= 0:
            self.result = "death"
            return True
        if self.level == 5:
            self.result = "win"
            return True
        if self.kills_this_level >= 3 * self.level:
            # новый уровень: лечение, усиление атаки, новая карта
            self.kills_this_level = 0
            self.hp_max += 2 * randint(3, 8)
            self.hp = self.hp_max
            self.attack += 1
            self.level += 1
            self.x = self.y = 0
            self.new_map()
            # пересчитываем размер клеток под новое число строк/столбцов;
            # окно при этом остаётся прежним
            self.update_layout()
        elif not self.monsters:
            self.new_map()
        return True

    def draw(self):
        if self.background is not None:
            self.screen.blit(self.background, (0, 0))
        else:
            self.screen.fill(COLORS["bg"])

        # затемнение поля, чтобы клетки читались на фоне
        overlay = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        overlay.fill((10, 10, 20, 170))
        self.screen.blit(overlay, (0, 0))

        # сетка поля (центрирована в окне)
        for i in range(self.a):
            for j in range(self.b):
                rect = pygame.Rect(self.field_x + j * self.cell,
                                   self.field_y + i * self.cell,
                                   self.cell, self.cell)
                pygame.draw.rect(self.screen, COLORS["grid"], rect)
                pygame.draw.rect(self.screen, COLORS["outline"], rect, 1)

        # монстры
        for (xm, ym) in self.monsters:
            rect = pygame.Rect(self.field_x + ym * self.cell + 4,
                               self.field_y + xm * self.cell + 4,
                               self.cell - 8, self.cell - 8)
            pygame.draw.rect(self.screen, COLORS["monster"], rect, border_radius=8)

        # игрок
        prect = pygame.Rect(self.field_x + self.y * self.cell + 4,
                            self.field_y + self.x * self.cell + 4,
                            self.cell - 8, self.cell - 8)
        pygame.draw.rect(self.screen, COLORS["player"], prect, border_radius=8)
        label = self.font.render("Y", True, COLORS["text"])
        self.screen.blit(label, label.get_rect(center=prect.center))

        # вспышка при получении урона
        if self.flash > 0:
            warn = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            warn.fill((255, 60, 60, int(90 * self.flash / 0.25)))
            self.screen.blit(warn, (0, 0))

        # панель статов
        stats_text = (f"HP: {self.hp}/{self.hp_max}   Убито: {self.kills}   "
                      f"Уровень: {self.level}   Монстров: {len(self.monsters)}")
        st = self.font.render(stats_text, True, COLORS["text"])
        self.screen.blit(st, (10, 10))
        hint = self.font_small.render(
            "W/A/S/D или стрелки — шаг, Esc — выход", True, (170, 175, 200))
        self.screen.blit(hint, (10, 42))

        # финальные экраны
        if self.result == "win":
            self.draw_center("ПОБЕДА! Все 5 уровней пройдены.")
        elif self.result == "death":
            self.draw_center("Вы погибли...")

    def draw_center(self, text):
        box = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        box.fill((0, 0, 0, 170))
        self.screen.blit(box, (0, 0))
        label = self.font_big.render(text, True, COLORS["text"])
        self.screen.blit(label, label.get_rect(
            center=(WINDOW_W // 2, WINDOW_H // 2)))

# ============================ ИНТЕРФЕЙС (TKINTER) ============================

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Игровой портал")
        self.root.configure(bg="#1b1c28")
        self.user_id = None
        self.login = None
        self.show_auth()

    # ----- окно авторизации -----
    def show_auth(self):
        self.auth = tk.Frame(self.root, bg="#1b1c28", padx=30, pady=30)
        self.auth.pack()

        tk.Label(self.auth, text="Вход в игру", font=("Consolas", 18, "bold"),
                 bg="#1b1c28", fg="white").grid(row=0, column=0, columnspan=2,
                                                pady=(0, 15))

        tk.Label(self.auth, text="Логин:", bg="#1b1c28", fg="white",
                 font=("Consolas", 12)).grid(row=1, column=0, sticky="e", pady=4)
        self.login_entry = tk.Entry(self.auth, font=("Consolas", 12), width=22)
        self.login_entry.grid(row=1, column=1, pady=4)

        tk.Label(self.auth, text="Пароль:", bg="#1b1c28", fg="white",
                 font=("Consolas", 12)).grid(row=2, column=0, sticky="e", pady=4)
        self.pass_entry = tk.Entry(self.auth, show="*", font=("Consolas", 12),
                                   width=22)
        self.pass_entry.grid(row=2, column=1, pady=4)

        btn_style = {"font": ("Consolas", 12), "width": 14, "cursor": "hand2"}
        tk.Button(self.auth, text="Войти", command=self.do_login,
                  **btn_style).grid(row=3, column=0, pady=(15, 5))
        tk.Button(self.auth, text="Регистрация", command=self.do_register,
                  **btn_style).grid(row=3, column=1, pady=(15, 5))

    def do_register(self):
        login = self.login_entry.get().strip()
        password = self.pass_entry.get()
        if len(login) < 3 or len(password) < 3:
            messagebox.showwarning("Регистрация",
                                   "Логин и пароль — минимум 3 символа.")
            return
        if register_user(login, password):
            messagebox.showinfo("Регистрация", f"Аккаунт «{login}» создан!")
            self.do_login()
        else:
            messagebox.showerror("Регистрация", "Такой логин уже занят.")

    def do_login(self):
        login = self.login_entry.get().strip()
        user_id = check_login(login, self.pass_entry.get())
        if user_id is None:
            messagebox.showerror("Вход", "Неверный логин или пароль.")
            return
        self.user_id, self.login = user_id, login
        self.auth.destroy()
        self.show_menu()

    # ----- главное меню -----
    def show_menu(self):
        self.menu = tk.Frame(self.root, bg="#1b1c28", padx=40, pady=30)
        self.menu.pack()
        stats = get_stats(self.user_id)

        tk.Label(self.menu, text=f"Привет, {self.login}!",
                 font=("Consolas", 18, "bold"),
                 bg="#1b1c28", fg="white").pack(pady=(0, 5))
        tk.Label(self.menu,
                 text=(f"Лучший уровень: {stats['maze_best_level']}   |   "
                       f"Убито монстров: {stats['maze_kills']}\n"
                       f"Игр сыграно: {stats['games']}"),
                 font=("Consolas", 11), bg="#1b1c28", fg="#a9b2d0",
                 justify="center").pack(pady=(0, 15))

        btn_style = {"font": ("Consolas", 13), "width": 24, "cursor": "hand2"}
        tk.Button(self.menu, text="Лабиринт",
                  command=self.launch_maze, **btn_style).pack(pady=5)
        tk.Button(self.menu, text="Сменить аккаунт",
                  command=self.logout, **btn_style).pack(pady=5)
        tk.Button(self.menu, text="Выход",
                  command=self.root.destroy, **btn_style).pack(pady=5)

    def refresh_menu(self):
        self.menu.destroy()
        self.show_menu()

    def launch_maze(self):
        self.root.withdraw()   # прячем меню на время игры
        try:
            game = MazeGame(self.login)
            level, kills = game.run()
            if game.result != "quit":
                save_maze_result(self.user_id, level, kills)
        finally:
            self.root.deiconify()
            self.refresh_menu()

    def logout(self):
        self.user_id, self.login = None, None
        self.menu.destroy()
        self.show_auth()

# ============================ ЗАПУСК ============================

if __name__ == "__main__":
    init_db()
    root = tk.Tk()
    App(root)
    root.mainloop()
