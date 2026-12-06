"""Генерация тестовой истории сессий за N дней в БД data/blacksquare.db.

Запускать один раз при ЗАКРЫТОМ приложении:  python src/seed_history.py
(--force добавить данные, даже если БД не пуста; --days N)
"""
import argparse
import random
import time

HOUR_W = [1, 1, 1, 1, 1, 2, 4, 7, 10, 12, 12, 11, 10, 10, 11, 12, 12, 11, 10, 9, 7, 5, 3, 2]


def seed(db, user_pool, days=30, seed_value=42):
    rnd = random.Random(seed_value)
    now = int(time.time())
    midnight = int(time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1)))
    rows = []
    for d in range(days, -1, -1):  # от (сегодня - days) до сегодня
        day0 = midnight - d * 86400
        for u in rnd.sample(range(1, user_pool + 1), rnd.randint(4, 12)):
            for _ in range(rnd.randint(1, 4)):
                start = day0 + rnd.choices(range(24), HOUR_W)[0] * 3600 + rnd.randrange(3600)
                dur = rnd.randint(20, 900)
                if start + dur > now:
                    continue
                clicks = int(dur / rnd.uniform(1.5, 6))
                misses = int(clicks * rnd.uniform(0.05, 0.25))
                rows.append((f"user-{u:02d}", start, start + dur, clicks, misses))
    db.many("INSERT INTO sessions(user, started, ended, clicks, misses) VALUES (?,?,?,?,?)", rows)
    return len(rows)


def cli():
    from main import DB_PATH, USER_POOL, Db  # импорт здесь, чтобы не было цикла с main.py

    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    db = Db(DB_PATH)
    if db.one("SELECT COUNT(*) FROM sessions") and not a.force:
        print("БД уже содержит данные. Для добавления истории используйте --force.")
        return
    print(f"Добавлено сессий: {seed(db, USER_POOL, a.days)} -> {DB_PATH}")


if __name__ == "__main__":
    cli()
