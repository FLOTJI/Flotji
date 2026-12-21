import os
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN=os.environ.get("BOT_TOKEN","")
APP_URL=os.environ.get("APP_URL","") # public HTTPS URL of hosted Mini App

async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not APP_URL:
        await update.message.reply_text("FLOTJI Mini App пока не настроен: добавь APP_URL в .env")
        return
    kb=[[KeyboardButton("✂️ Открыть FLOTJI",web_app=WebAppInfo(url=APP_URL))]]
    await update.message.reply_text("Добро пожаловать в FLOTJI! Загрузи видео или ссылку в мини-приложении и выбери длину клипа.",reply_markup=ReplyKeyboardMarkup(kb,resize_keyboard=True))

async def video_info(update:Update,context:ContextTypes.DEFAULT_TYPE):
    v=update.message.video
    if v:
        await update.message.reply_text(f"Видео получено в чате. Длительность Telegram-файла: {v.duration} сек.\nДля нарезки открой FLOTJI через кнопку меню.")
    else:
        await update.message.reply_text("Открой FLOTJI кнопкой ниже и отправь видео или ссылку.")

def main():
    if not TOKEN: raise RuntimeError("Укажи BOT_TOKEN в .env")
    app=Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(MessageHandler(filters.VIDEO,video_info))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,video_info))
    app.run_polling()

if __name__=="__main__": main()
