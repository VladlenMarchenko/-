# Telegram-бот: Таро + натальные карты

Python-бот на [aiogram 3](https://docs.aiogram.dev/). Карты Таро вытягиваются локально, натальная карта считается через `ephem`, интерпретацию делает любая OpenAI-совместимая модель (по умолчанию [DeepSeek](https://platform.deepseek.com) — удобно из РФ).

## Что умеет

- Расклады: карта дня, да/нет, 3 карты, ситуация, любовь, карьера, подкова, кельтский крест
- Натальная карта: дата + время + город → планеты, аспекты, дома (целые знаки) → текст от ИИ
- Лимит запросов к ИИ на пользователя (настраивается в `.env`)

## Быстрый старт

### 1. Токен Telegram

1. [@BotFather](https://t.me/BotFather) → `/newbot` (или `/token` / `/revoke` для существующего)
2. Скопируйте токен **только в локальный файл `.env`**, никому не отправляйте

Если токен уже светился в чате/на сайте — сразу сделайте `/revoke` в BotFather и возьмите новый.

### 2. Ключ ИИ — что делать из России

OpenRouter часто пишет «регистрация через эту сеть запрещена» при VPN/RU IP. **Не нужен.** Возьмите один из вариантов ниже.

#### Вариант A — Ollama Cloud (удобно, если уже есть ключ на ollama.com)

1. Ключ: [ollama.com](https://ollama.com) → Settings → API keys
2. В файле **`.env`** (не `.env.example`!):

```env
LLM_BASE_URL=https://ollama.com/v1
LLM_API_KEY=ваш_ключ_ollama
LLM_MODEL=deepseek-v4.1-flash
```

`LLM_MODEL` — **имя модели**, например `deepseek-v4.1-flash` или `gemma4:31b`. Слово `Ollama` туда писать нельзя.

#### Вариант B — локальный Ollama на ПК (бесплатно)

1. Установите [Ollama](https://ollama.com) → `ollama pull qwen2.5:7b`
2. В `.env`:

```env
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:7b
```

#### Вариант C — официальный DeepSeek

[platform.deepseek.com](https://platform.deepseek.com) → API key, затем:

```env
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=sk-...
LLM_MODEL=deepseek-chat
```

| Провайдер | URL | Из РФ |
|-----------|-----|-------|
| Ollama Cloud | `https://ollama.com/v1` | обычно да |
| Ollama локально | `http://127.0.0.1:11434/v1` | да, бесплатно |
| DeepSeek | `https://api.deepseek.com` | обычно да |
| OpenRouter | `https://openrouter.ai/api/v1` | часто блок VPN/RU |

### 3. Установка и запуск

Нужен **Python 3.9+** (лучше 3.10–3.12). На Mac: `python3 --version`. Если версия старая — `brew install python`.

```bash
cd ~/tarot-bot/tarot_bot
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# заполните TELEGRAM_BOT_TOKEN и настройки ИИ (вариант A или B)

python bot.py
```

Напишите боту в Telegram `/start`.

### 4. Проверка без Telegram

```bash
pytest -q
```

## Важно

- Файл `.env` в git не попадает (см. `.gitignore`). Токены туда — и только туда.
- Бот должен работать на машине с интернетом (Telegram + API ИИ; для Ollama ИИ-запросы идут на localhost).
- Это развлекательный инструмент, не замена специалисту.
