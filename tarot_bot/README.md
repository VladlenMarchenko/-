# Telegram-бот: Таро + натальные карты

Python-бот на [aiogram 3](https://docs.aiogram.dev/). Карты Таро вытягиваются локально, натальная карта считается через `ephem`, интерпретацию делает любая OpenAI-совместимая модель (по умолчанию бесплатный роутер [OpenRouter](https://openrouter.ai/) — можно указать бесплатный DeepSeek, если он есть в каталоге).

## Что умеет

- Расклады: карта дня, да/нет, 3 карты, ситуация, любовь, карьера, подкова, кельтский крест
- Натальная карта: дата + время + город → планеты, аспекты, дома (целые знаки) → текст от ИИ
- Лимит запросов к ИИ на пользователя (настраивается в `.env`)

## Быстрый старт

### 1. Токен Telegram

1. Откройте [@BotFather](https://t.me/BotFather) → `/newbot`
2. Скопируйте токен вида `123456:ABC...`

### 2. Ключ ИИ (бесплатный вариант — OpenRouter)

1. Зарегистрируйтесь на [openrouter.ai](https://openrouter.ai/)
2. Создайте ключ: [openrouter.ai/keys](https://openrouter.ai/keys)
3. Модель по умолчанию: `openrouter/free` (сам выбирает доступную бесплатную)
4. Если в [каталоге](https://openrouter.ai/models?q=deepseek%20free) есть бесплатный DeepSeek — укажите его id, например `deepseek/deepseek-chat-v3-0324:free`

Альтернативы (раскомментируйте в `.env`):

| Провайдер | Базовый URL | Где взять ключ |
|-----------|-------------|----------------|
| OpenRouter (бесплатные модели) | `https://openrouter.ai/api/v1` | [keys](https://openrouter.ai/keys) |
| DeepSeek официальный (очень дешёвый) | `https://api.deepseek.com` | [platform.deepseek.com](https://platform.deepseek.com) |
| Groq (есть DeepSeek-дистиллы, бесплатный лимит) | `https://api.groq.com/openai/v1` | [console.groq.com](https://console.groq.com) |

### 3. Установка и запуск

```bash
cd tarot_bot
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# отредактируйте .env: TELEGRAM_BOT_TOKEN и LLM_API_KEY

python bot.py
```

После старта напишите боту в Telegram `/start`.

### 4. Проверка без Telegram

```bash
pytest -q
```

## Настройки `.env`

См. `.env.example`. Главное:

- `TELEGRAM_BOT_TOKEN` — токен BotFather
- `LLM_API_KEY` — ключ провайдера ИИ
- `LLM_BASE_URL` / `LLM_MODEL` — куда ходить и какая модель
- `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW` — сколько запросов к ИИ на пользователя за окно

## Структура

```
tarot_bot/
  bot.py          # точка входа
  handlers.py     # диалоги Telegram
  tarot.py        # колода и расклады
  astro.py        # расчёт натальной карты + геокодинг
  llm.py          # клиент ИИ
  config.py       # чтение .env
```

## Важно

- Бот должен работать на машине с доступом в интернет (long polling к Telegram + запросы к ИИ).
- Бесплатные модели на OpenRouter иногда заняты — можно указать несколько через запятую в `LLM_MODEL`, бот попробует по очереди.
- Это развлекательный/эзотерический инструмент, не замена астрологу-человеку и не медицинский совет.
