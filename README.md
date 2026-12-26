# Қаржы Көмекші — Студенттерге арналған қазақ тіліндегі Telegram-бот және Mini App

Студенттердің жеке қаржысын басқаруға, күнделікті шығындарын тез тіркеуге, күнделікті лимитті бақылауға және қазақ тілінде жеке үнемдеу кеңестерін алуға арналған Telegram-бот + кіріктірілген **Telegram Mini App (Web App)**.

Жоба Astana IT University (CS-2503) студенттері арасында жүргізілген қаржылық сауаттылық зерттеуінің нәтижелері негізінде әзірленді.

---

## Негізгі мүмкіндіктер

### Telegram-бот (`aiogram 3`)

- **Бір хабарламамен жылдам шығын қосу:** чатқа `Тамақ 1500`, `Такси 1200`, `Кофе 900` немесе `Асханадан түскі ас 1450` деп жазсаңыз, бот санат пен соманы өзі танып, сақтайды және бүгінгі лимиттен қалған соманы көрсетеді.
- **6 негізгі санат:** `Тамақтану`, `Көлік`, `Ойын-сауық`, `Киім-кешек`, `Оқу`, `Басқа`.
- **Күнделікті лимит (`Күнделікті лимит`):** айлық бюджетке сүйеніп `(Қалған бюджет) / (Ай соңына дейінгі күндер)` формуласымен есептейді.
- **Жеке үнемдеу кеңестері (`Үнемдеу кеңестері`):** ең көп шығын жұмсалған санатты талдап, студентке нақты кеңестер береді.
- **`/start` және «Қосымшаны ашу» батырмасы:** Telegram Mini App-ты бір басумен ашады.

### Telegram Mini App (`FastAPI` + HTML5 / Tailwind CSS / Chart.js)

- **Telegram тақырыбына автоматты бейімделу** (`themeParams`: жарық және қараңғы режим).
- **Қауіпсіздік:** барлық API сұраныстары Telegram WebApp `initData` HMAC-SHA256 қолтаңбасымен тексеріледі.
- **Басты бет (Дашборд):** айлық бюджет қалдығы, күнделікті лимит прогресс-бары, `+ Шығын қосу` модалды терезесі және бүгінгі шығындар.
- **Статистика:** айлық шығындардың шеңберлі/бағаналы диаграммасы (`Chart.js`) және операцияларды өшіру мүмкіндігі.
- **Бюджет және кеңестер:** айлық бюджетті баптау және жеке үнемдеу кеңестері.

---

## Жоба құрылымы

```text
.
├── main.py              # Бот пен FastAPI серверін бірге іске қосу
├── bot.py               # Telegram-бот (aiogram 3)
├── api.py               # FastAPI backend + initData валидациясы
├── database.py          # SQLite + aiosqlite деректер базасы
├── services.py          # Санаттар, парсинг, лимит формуласы, кеңестер
├── webapp/
│   ├── index.html       # Mini App интерфейсі (Tailwind CSS + Chart.js)
│   └── app.js           # Mini App клиенттік логикасы
├── requirements.txt     # Python тәуелділіктері
├── .env.example         # Қоршаған орта айнымалыларының үлгісі
└── .gitignore
```

---

## Локалды іске қосу

### 1. Виртуалды орта және тәуелділіктер

```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. `.env` файлын баптау

`.env.example` файлын `.env` деп көшіріп (немесе бар `.env` файлын ашып), `@BotFather` берген токенді жазыңыз:

```env
BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrSTUvwxYZ
WEBAPP_URL=https://your-https-url.example.com
HOST=0.0.0.0
PORT=8000
DB_PATH=finance.db
DEV_MODE=false
```

### 3. Іске қосу

Бот пен Mini App API серверін бірге іске қосу:

```bash
python main.py
```

Немесе бөлек-бөлек іске қосу:

```bash
# 1-терминал (Mini App + API):
uvicorn api:app --host 0.0.0.0 --port 8000

# 2-терминал (Telegram-бот):
python bot.py
```

---

## Telegram Mini App үшін HTTPS (локальді туннель немесе деплой)

Telegram Mini App тек **HTTPS** сілтемелермен жұмыс істейді.

### Нұсқа А: Локалды тестілеу (`cloudflared` немесе `ngrok`)

1. Серверді іске қосыңыз (`python main.py` — 8000-портта ашылады).
2. Екінші терминалда HTTPS туннель ашыңыз:
   - **Cloudflare Tunnel (тіркелусіз, тегін):**
     ```bash
     cloudflared tunnel --url http://localhost:8000
     ```
   - **немесе ngrok:**
     ```bash
     ngrok http 8000
     ```
3. Берілген `https://....trycloudflare.com` (немесе `https://....ngrok-free.app`) сілтемесін `.env` ішіндегі `WEBAPP_URL` мәніне қойып, `python main.py` қайта іске қосыңыз.

### Нұсқа Б: Тегін хостингке деплой (Render / Railway)

1. Жобаны GitHub репозиторийіне жүктеңіз.
2. [Render.com](https://render.com) немесе [Railway.app](https://railway.app) сайтында **New Web Service** ашып, GitHub репозиторийді байланыстырыңыз.
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `python main.py`
5. **Environment Variables** бөліміне `BOT_TOKEN` және деплойдан кейін берілген `WEBAPP_URL` (`https://<your-app>.onrender.com`) қосыңыз.

### `@BotFather` ішінде Mini App баптау

1. `@BotFather` чатында `/mybots` -> өз ботыңыз -> **Bot Settings** -> **Menu Button** -> **Configure menu button**.
2. HTTPS `WEBAPP_URL` сілтемесін жіберіңіз және батырма атауына `Қосымша` деп жазыңыз.
