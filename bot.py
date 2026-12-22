import os
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN=os.getenv("BOT_TOKEN","")
APP_URL=os.getenv("APP_URL","https://flotji.onrender.com")

async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    kb=[[KeyboardButton("✂️ Открыть FLOTJI",web_app=WebAppInfo(url=APP_URL))]]
    await update.message.reply_text("Добро пожаловать в FLOTJI AI! Загрузи видео, напиши задачу и получи готовые клипы.",reply_markup=ReplyKeyboardMarkup(kb,resize_keyboard=True))

def main():
    if not TOKEN: raise RuntimeError("Добавь BOT_TOKEN в Render Environment")
    app=Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start",start))
    app.run_polling()

if __name__=="__main__": main()
