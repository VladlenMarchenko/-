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

#### Вариант A — DeepSeek (рекомендуется)

1. Откройте [platform.deepseek.com](https://platform.deepseek.com) **без VPN** (или с VPN-страной, где сайт открывается стабильно — Китай/Сингапур иногда помогают, EU VPN у OpenRouter как раз и режут)
2. Зарегистрируйтесь → **API Keys** → создайте ключ `sk-...`
3. Пополните баланс на небольшую сумму (расклады очень дешёвые)
4. В `.env`:

```env
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=sk-ваш_ключ
LLM_MODEL=deepseek-chat
```

#### Вариант B — полностью бесплатно: Ollama на своём ПК

Интернет-ключ не нужен, модель крутится локально (нужен ПК с ≥8–16 ГБ RAM).

1. Установите [Ollama](https://ollama.com)
2. В терминале: `ollama pull qwen2.5:7b` (хорошо понимает русский)
3. В `.env`:

```env
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:7b
```

#### Вариант C — OpenRouter

Только если регистрация проходит (другая сеть / без VPN). См. [openrouter.ai/keys](https://openrouter.ai/keys), модель `openrouter/free`.

| Провайдер | URL | Из РФ |
|-----------|-----|-------|
| DeepSeek | `https://api.deepseek.com` | обычно да |
| Ollama (локально) | `http://127.0.0.1:11434/v1` | да, бесплатно |
| OpenRouter | `https://openrouter.ai/api/v1` | часто блок VPN/RU |

### 3. Установка и запуск

```bash
cd tarot_bot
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
