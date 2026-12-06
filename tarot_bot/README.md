# Lumina Tarot — Telegram-бот

Атмосферный бот на [aiogram 3](https://docs.aiogram.dev/): ритуал тасования, фаза Луны, 11 раскладов, журнал, справочник карт. Карты и натал считаются локально; живую интерпретацию делает OpenAI-совместимая модель (локальная Ollama бесплатно). Если ИИ молчит — бот всё равно отвечает **офлайн-словарём**.

## Что умеет

- 11 раскладов: карта дня, да/нет, 3 карты, ситуация, любовь, карьера, тень, развилка, подкова, кельтский крест, путь Старших Арканов
- Карта дня со **стриком**, журнал раскладов, «углубить» уточняющим вопросом
- Справочник значений всех 78 карт без ИИ
- Натальная карта (ephem) + интерпретация
- Фаза Луны и визуальные «рамки» карт в Telegram
- **Фото карт**: PNG-коллаж расклада (+ альбом крупных карт для коротких раскладов), генерация офлайн через Pillow

## Быстрый старт

### 1. Токен Telegram

1. [@BotFather](https://t.me/BotFather) → `/newbot` (или `/token` / `/revoke` для существующего)
2. Скопируйте токен **только в локальный файл `.env`**, никому не отправляйте

Если токен уже светился в чате/на сайте — сразу сделайте `/revoke` в BotFather и возьмите новый.

### 2. Ключ ИИ — что делать из России

OpenRouter часто пишет «регистрация через эту сеть запрещена» при VPN/RU IP. **Не нужен.** Возьмите один из вариантов ниже.

#### Вариант A — локальная Ollama (бесплатно, рекомендуется)

Облачный `ollama.com/v1` **платный** (ошибка 402). Бесплатно — модель на вашем Mac:

1. Установите [Ollama](https://ollama.com/download) и откройте приложение
2. В терминале:
   ```bash
   ollama pull qwen2.5:3b
   # при ≥16 ГБ RAM можно: ollama pull qwen2.5:7b
   ```
3. В **`.env`**:

```env
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:3b
```

#### Вариант B — DeepSeek API (очень дёшево, не бесплатно)

[platform.deepseek.com](https://platform.deepseek.com) → ключ:

```env
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=sk-...
LLM_MODEL=deepseek-chat
```

| Провайдер | URL | Цена |
|-----------|-----|------|
| Ollama **локально** | `http://127.0.0.1:11434/v1` | бесплатно |
| Ollama Cloud | `https://ollama.com/v1` | платно (кредиты/подписка) |
| DeepSeek API | `https://api.deepseek.com` | очень дёшево |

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
