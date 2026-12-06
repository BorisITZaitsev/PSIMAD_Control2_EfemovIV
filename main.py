"""Чёрный квадрат Малевича (tkinter) + метрики Prometheus + журнал сессий в SQLite.

GUI:      python src/main.py [--user имя]
Headless: python src/main.py --headless      (точка входа для Docker)
"""
import argparse
import getpass
import hashlib
import math
import os
import random
import socket
import sqlite3
import threading
import time
from pathlib import Path

from prometheus_client import Counter, Gauge, Histogram, start_http_server

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
DB_PATH = DATA_DIR / "blacksquare.db"
USER_POOL = 15  # число "виртуальных" пользователей для seed и headless-бота


# ---------------------------- БД ----------------------------
class Db:
    """Таблица sessions: одна строка = один запуск приложения."""

    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS sessions ("
            "id INTEGER PRIMARY KEY, user TEXT NOT NULL, started INTEGER NOT NULL,"
            "ended INTEGER NOT NULL, clicks INTEGER NOT NULL DEFAULT 0,"
            "misses INTEGER NOT NULL DEFAULT 0)"
        )
        self.conn.commit()

    def run(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur.lastrowid

    def many(self, sql, rows):
        with self.lock:
            self.conn.executemany(sql, rows)
            self.conn.commit()

    def one(self, sql, args=()):
        with self.lock:
            return self.conn.execute(sql, args).fetchone()[0] or 0


# ---------------------------- метрики ----------------------------
# Живые счётчики (сбрасываются при перезапуске, для rate()/increase())
SESSIONS = Counter("bsq_sessions_total", "Количество сессий (запусков приложения)")
CLICKS = Counter("bsq_clicks_total", "Клики по чёрному квадрату")
MISSES = Counter("bsq_misses_total", "Клики мимо квадрата")
CLICK_INTERVAL = Histogram(
    "bsq_click_interval_seconds", "Интервал между кликами по квадрату",
    buckets=(0.1, 0.2, 0.3, 0.5, 1, 2, 5, 10),
)
SESSION_DURATION = Gauge("bsq_session_duration_seconds", "Длительность текущей сессии")

# Метрики из БД (включают seed-историю, переживают перезапуск)
DAU = Gauge("bsq_dau", "DAU: уникальные пользователи за сегодня")
SESSIONS_TODAY = Gauge("bsq_sessions_today", "Сессий за сегодня")
CLICKS_TODAY = Gauge("bsq_clicks_today", "Кликов по квадрату за сегодня")
DAU_AVG = Gauge("bsq_dau_avg_30d", "Среднее DAU за 30 дней")
SESSIONS_AVG = Gauge("bsq_sessions_avg_daily_30d", "Среднесуточное число сессий за 30 дней")
CLICKS_AVG = Gauge("bsq_clicks_avg_daily_30d", "Среднесуточное число кликов за 30 дней")

TODAY = "date(started,'unixepoch','localtime') = date('now','localtime')"
SINCE = "started >= CAST(strftime('%s','now','-30 days') AS INTEGER)"

state = {"start": time.time(), "last_click": None, "sid": None}
SESSION_DURATION.set_function(lambda: time.time() - state["start"])


def bind_db_gauges(db):
    DAU.set_function(lambda: db.one(f"SELECT COUNT(DISTINCT user) FROM sessions WHERE {TODAY}"))
    SESSIONS_TODAY.set_function(lambda: db.one(f"SELECT COUNT(*) FROM sessions WHERE {TODAY}"))
    CLICKS_TODAY.set_function(lambda: db.one(f"SELECT SUM(clicks) FROM sessions WHERE {TODAY}"))
    DAU_AVG.set_function(lambda: round(db.one(
        "SELECT COUNT(*) FROM (SELECT DISTINCT date(started,'unixepoch','localtime'), user "
        f"FROM sessions WHERE {SINCE})") / 30, 2))
    SESSIONS_AVG.set_function(lambda: round(db.one(f"SELECT COUNT(*) FROM sessions WHERE {SINCE}") / 30, 2))
    CLICKS_AVG.set_function(lambda: round(db.one(f"SELECT SUM(clicks) FROM sessions WHERE {SINCE}") / 30, 2))


# ---------------------------- события ----------------------------
def begin_session(db, user):
    now = int(time.time())
    SESSIONS.inc()
    state.update(start=time.time(), last_click=None,
                 sid=db.run("INSERT INTO sessions(user, started, ended) VALUES (?,?,?)", (user, now, now)))


def end_session(db):
    db.run("UPDATE sessions SET ended=? WHERE id=?", (int(time.time()), state["sid"]))


def record_click(db):
    now = time.monotonic()
    if state["last_click"] is not None:
        CLICK_INTERVAL.observe(now - state["last_click"])
    state["last_click"] = now
    CLICKS.inc()
    db.run("UPDATE sessions SET clicks=clicks+1, ended=? WHERE id=?", (int(time.time()), state["sid"]))


def record_miss(db):
    MISSES.inc()
    db.run("UPDATE sessions SET misses=misses+1, ended=? WHERE id=?", (int(time.time()), state["sid"]))


# ---------------------------- GUI ----------------------------
def run_gui(db):
    import tkinter as tk

    root = tk.Tk()
    root.title("Чёрный квадрат")
    root.geometry("500x500")
    root.configure(bg="white")
    canvas = tk.Canvas(root, bg="white", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    anim = {"id": None, "scale": 1.0}

    def bounds(scale):
        w, h = canvas.winfo_width(), canvas.winfo_height()
        side = min(w, h) * 0.6 * scale
        return w / 2 - side / 2, h / 2 - side / 2, w / 2 + side / 2, h / 2 + side / 2

    def redraw(_event=None):
        canvas.delete("all")
        canvas.create_rectangle(*bounds(anim["scale"]), fill="black", outline="black")

    def animate(step=0, steps=8):
        anim["scale"] = 1 - 0.15 * math.sin(math.pi * step / steps)  # 1 -> 0.85 -> 1
        redraw()
        if step < steps:
            anim["id"] = root.after(15, animate, step + 1)

    def on_click(event):
        x0, y0, x1, y1 = bounds(1.0)  # попадание считаем по полному размеру
        if x0 <= event.x <= x1 and y0 <= event.y <= y1:
            record_click(db)
            if anim["id"]:
                root.after_cancel(anim["id"])
            animate()
        else:
            record_miss(db)

    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", on_click)
    root.mainloop()


# ---------------------------- headless-бот ----------------------------
def run_headless(db):
    from seed_history import seed

    if db.one("SELECT COUNT(*) FROM sessions") == 0:
        print("Пустая БД: генерирую историю за 30 дней...", flush=True)
        seed(db, USER_POOL)
    while True:
        begin_session(db, f"user-{random.randint(1, USER_POOL):02d}")
        end = time.monotonic() + random.uniform(20, 60)
        while time.monotonic() < end:
            time.sleep(random.expovariate(1 / 0.8))
            record_click(db) if random.random() > 0.15 else record_miss(db)
        end_session(db)
        time.sleep(random.uniform(5, 15))


def main():
    env = os.environ.get
    p = argparse.ArgumentParser()
    p.add_argument("--headless", action="store_true", default=env("HEADLESS") == "1")
    p.add_argument("--port", type=int, default=int(env("PORT", "8000")))
    p.add_argument("--user", default=hashlib.sha1(
        f"{getpass.getuser()}@{socket.gethostname()}".encode()).hexdigest()[:8],
        help="идентификатор пользователя (для DAU)")
    a = p.parse_args()

    db = Db(DB_PATH)
    bind_db_gauges(db)
    start_http_server(a.port)
    print(f"Метрики: http://localhost:{a.port}/metrics | БД: {DB_PATH}", flush=True)

    if a.headless:
        run_headless(db)
    else:
        begin_session(db, a.user)
        try:
            run_gui(db)
        finally:
            end_session(db)


if __name__ == "__main__":
    main()
