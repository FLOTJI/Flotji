# FLOTJI AI — starter

Telegram Mini App + FastAPI + FFmpeg video clipping.

## Что входит
- `web/index.html` — мобильный интерфейс FLOTJI с определением длительности, индикатором загрузки и чатом.
- `app.py` — API, приём видео, нарезка FFmpeg, ZIP и endpoint помощника.
- `bot.py` — Telegram-бот с кнопкой открытия Mini App.
- `run.py` — запуск веб-сервера и Telegram-бота в одном процессе.
- `Dockerfile` — установка FFmpeg и запуск приложения в Docker.

## Важные ограничения текущей версии
- Нарезка пока равномерная, а не интеллектуальный выбор лучших сцен. В ответе API `ai` будет `false`.
- Чат использует OpenAI API только если задан `OPENAI_API_KEY`; без ключа отвечает демонстрационным сообщением.
- Для полноценного AI-анализа сцен нужна отдельная реализация анализа кадров/аудио; наличие API-ключа само по себе не включает AI-нарезку.
- Для обработки видео требуется FFmpeg и ffprobe. Dockerfile устанавливает их.
- Файлы хранятся локально в `data/`; на Render файловая система может быть временной. Ссылки на клипы могут перестать работать после перезапуска или очистки сервиса.
- Это стартовая версия для тестирования, не production-сервис. Нужны лимиты размера файла, очередь задач, очистка старых файлов, постоянное хранилище и защита API.

## Переменные окружения
- `BOT_TOKEN` — токен Telegram-бота (секрет, не публикуйте).
- `APP_URL` — публичный URL Mini App, например `https://flotji.onrender.com`.
- `OPENAI_API_KEY` — необязательный ключ OpenAI API для чата.
- `OPENAI_MODEL` — необязательная модель чата, по умолчанию `gpt-4.1-mini`.
- `PORT` — порт веб-сервера; Render задаёт его автоматически.

## Render
Рекомендуемый вариант — создать Web Service из репозитория и выбрать Docker runtime, чтобы FFmpeg был установлен из Dockerfile. Если используете Python runtime, FFmpeg может отсутствовать и обработка видео завершится ошибкой.

Для Python runtime:
- Build Command: `pip install -r requirements.txt`
- Start Command: `python run.py`

Для Docker runtime Render использует `Dockerfile`.

Не запускайте второй экземпляр бота с тем же `BOT_TOKEN` одновременно: Telegram polling может конфликтовать.

## Локальный запуск
Нужен Python 3.12 и FFmpeg/ffprobe:
```bash
pip install -r requirements.txt
export BOT_TOKEN="ваш_токен"
export APP_URL="http://localhost:10000"
python run.py
```
