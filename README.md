# ⬛ «Чёрный квадрат Малевича» с мониторингом

### Prometheus + Grafana

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Tkinter](https://img.shields.io/badge/GUI-Tkinter-informational)
![SQLite](https://img.shields.io/badge/DB-SQLite-003B57?logo=sqlite&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-metrics-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-dashboards-F46800?logo=grafana&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

Учебный проект (лабораторная работа по мониторингу): минималистичное приложение на Python + Tkinter — белое окно и чёрный квадрат, по которому можно кликать (при клике квадрат «сужается»). Приложение публикует метрики в формате Prometheus: **сессии**, **клики** и **DAU**.

Поддерживаются два способа запуска: **локальный** (с графическим интерфейсом) и **через Docker** (headless-режим, где клики имитирует бот).

---

## 📑 Содержание

- [Стек технологий](#-стек-технологий)
- [Способ 1: Локальный запуск (с GUI)](#-способ-1-локальный-запуск-с-gui)
- [Способ 2: Запуск через Docker (Headless)](#-способ-2-запуск-через-docker-headless)
- [Экспортируемые метрики](#-экспортируемые-метрики)
- [Дашборд Grafana](#-дашборд-grafana)
- [Структура проекта](#-структура-проекта)

---

## 🛠 Стек технологий

| Область | Технология |
|---------|-----------|
| Язык | **Python 3.10+** |
| GUI | Tkinter (встроенный) |
| База данных | SQLite (встроенная) |
| Мониторинг | Prometheus, Grafana, библиотека `prometheus-client` |
| Контейнеризация | Docker, Docker Compose |

---

## 🚀 Способ 1: Локальный запуск (с GUI)

### 1️⃣ Подготовка окружения

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2️⃣ Наполнение базы тестовыми данными *(опционально)*

Чтобы средние значения за 30 дней не были нулевыми, сгенерируйте историю сессий.

> ⚠️ Выполняется **один раз** при **закрытом** приложении (повторно — только с флагом `--force`).

```bash
python src/seed_history.py
```

### 3️⃣ Запуск приложения

Запустите `src/main.py` из PyCharm или двойным кликом по `Запустить.bat`.

Для имитации другого пользователя (влияет на DAU) запустите вторую копию на другом порту:

```bash
python src/main.py --user alice --port 8001
```

### 4️⃣ Запуск мониторинга

1. Укажите путь к Prometheus в `scripts/start-prometheus.bat` (переменная `PROM_DIR`).
2. Укажите путь к Grafana в `scripts/start-grafana.bat` (переменная `GRAFANA_DIR`).
3. Запустите `scripts/start-prometheus.bat` — Prometheus: <http://localhost:9090>.
4. Запустите `scripts/start-grafana.bat` — Grafana: <http://localhost:3000> (`admin` / `admin`).
5. В Grafana добавьте источник данных Prometheus с URL: `http://localhost:9090`.

---

## 🐳 Способ 2: Запуск через Docker (Headless)

Разворачивает **три контейнера**: `app`, `prometheus`, `grafana`. В контейнере нет дисплея, поэтому приложение работает в headless-режиме: бот имитирует пользователей (15 виртуальных пользователей, сессии по 20–60 с, ~15 % кликов мимо). Если база пуста, при старте автоматически генерируется история за 30 дней.

### 1️⃣ Запуск

```bash
docker compose up -d --build
docker compose ps
```

### 2️⃣ Доступ к сервисам

| Сервис | Адрес | Доступ |
|--------|-------|--------|
| 📈 Приложение (метрики) | <http://localhost:8000/metrics> | — |
| 🔥 Prometheus | <http://localhost:9090> | — |
| 📊 Grafana | <http://localhost:3000> | `admin` / `admin` |

> ⚠️ **Важно для Grafana в Docker**
>
> URL источника данных: `http://prometheus:9090` (имя сервиса в Docker Compose). При локальном запуске (Способ 1) используйте `http://localhost:9090`.

> ⚠️ Не запускайте оба способа одновременно: порты `8000`, `9090` и `3000` будут заняты.

### 3️⃣ Остановка

```bash
docker compose down        # остановить контейнеры
docker compose down -v     # + удалить тома Prometheus и Grafana (дашборды!)
```

База приложения хранится в `./data` на хосте. Чтобы сгенерировать историю заново, удалите `data/blacksquare.db` и перезапустите сервис `app`.

---

## 📊 Экспортируемые метрики

**Рассчитываются из SQLite при каждом опросе** (переживают перезапуск, включают seed-историю):

| Метрика | Описание |
|---------|----------|
| `bsq_dau` | DAU — уникальные пользователи за сегодня |
| `bsq_sessions_today` | Сессий за сегодня |
| `bsq_clicks_today` | Кликов по квадрату за сегодня |
| `bsq_dau_avg_30d` | Среднее DAU за 30 дней |
| `bsq_sessions_avg_daily_30d` | Среднесуточное число сессий за 30 дней |
| `bsq_clicks_avg_daily_30d` | Среднесуточное число кликов за 30 дней |

**Живые метрики процесса** (обнуляются при перезапуске; используются с `rate()` / `increase()`):

| Метрика | Тип | Описание |
|---------|-----|----------|
| `bsq_sessions_total` | Counter | Начатые сессии |
| `bsq_clicks_total` | Counter | Клики по квадрату |
| `bsq_misses_total` | Counter | Клики мимо квадрата |
| `bsq_click_interval_seconds` | Histogram | Интервалы между кликами |
| `bsq_session_duration_seconds` | Gauge | Длительность текущей сессии |

---

## 📈 Дашборд Grafana

Рекомендуемые настройки: диапазон *Last 15 minutes*, обновление *5s*.

| Панель | Тип | PromQL |
|--------|-----|--------|
| DAU сегодня | Gauge | `bsq_dau` |
| Сессии сегодня | Stat | `bsq_sessions_today` |
| Клики сегодня | Stat | `bsq_clicks_today` |
| Средние за 30 дней | Bar gauge | `bsq_dau_avg_30d`, `bsq_sessions_avg_daily_30d`, `bsq_clicks_avg_daily_30d` |
| Клики в минуту | Time series | `sum(rate(bsq_clicks_total[1m])) * 60` |
| Сессий за интервал | Stat | `sum(increase(bsq_sessions_total[$__range]))` |
| Клики за 5 минут | Stat | `sum(increase(bsq_clicks_total[5m]))` |
| Доля промахов, % | Time series | `100 * sum(increase(bsq_misses_total[5m])) / (sum(increase(bsq_misses_total[5m])) + sum(increase(bsq_clicks_total[5m])))` |
| p95 интервала между кликами | Time series | `histogram_quantile(0.95, sum by (le) (rate(bsq_click_interval_seconds_bucket[5m])))` |
| Длительность сессии | Stat (seconds) | `bsq_session_duration_seconds` |

---

## 📂 Структура проекта

```text
├── data/                     # База данных SQLite (создаётся автоматически)
├── scripts/                  # Конфигурации и bat-файлы
│   ├── prometheus.yml        # Конфиг для локального запуска (localhost:8000)
│   ├── prometheus-docker.yml # Конфиг для Docker (app:8000)
│   ├── start-prometheus.bat
│   └── start-grafana.bat
├── src/
│   ├── main.py               # GUI, headless-бот, метрики, работа с БД
│   └── seed_history.py       # Генерация тестовой истории за 30 дней
├── Dockerfile
├── compose.yaml
├── requirements.txt
├── Запустить.bat             # Запуск GUI-приложения
└── README.md
```
