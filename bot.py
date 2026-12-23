import os, sqlite3
from telegram import InlineKeyboardButton,InlineKeyboardMarkup,WebAppInfo,Update
from telegram.ext import Application,CommandHandler,ContextTypes
TOKEN=os.getenv("BOT_TOKEN"); APP_URL=os.getenv("APP_URL","https://flotji.onrender.com")
DB="referrals.db"
def setup():
    with sqlite3.connect(DB) as c:
        c.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, referrer INTEGER)")
        c.execute("CREATE TABLE IF NOT EXISTS stats (user_id INTEGER PRIMARY KEY, joined INTEGER DEFAULT 0)")
async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    setup(); user=update.effective_user; ref=None
    if context.args and context.args[0].startswith("ref_"):
        try: ref=int(context.args[0][4:])
        except: ref=None
    with sqlite3.connect(DB) as c:
        old=c.execute("SELECT user_id FROM users WHERE user_id=?",(user.id,)).fetchone()
        if not old:
            if ref and ref!=user.id:
                c.execute("INSERT INTO users(user_id,referrer) VALUES(?,?)",(user.id,ref))
                c.execute("INSERT OR IGNORE INTO stats(user_id,joined) VALUES(?,0)",(ref,))
                c.execute("UPDATE stats SET joined=joined+1 WHERE user_id=?",(ref,))
            else: c.execute("INSERT INTO users(user_id,referrer) VALUES(?,NULL)",(user.id,))
        count=c.execute("SELECT joined FROM stats WHERE user_id=?",(user.id,)).fetchone()
        referrals=count[0] if count else 0
    link=f"https://t.me/{context.bot.username}?start=ref_{user.id}"
    keyboard=[[InlineKeyboardButton("🎬 Открыть FLOTJI AI",web_app=WebAppInfo(url=APP_URL))],[InlineKeyboardButton("👥 Моя реферальная ссылка",url=link)]]
    await update.message.reply_text(f"Добро пожаловать в FLOTJI AI!\\n\\nЗагрузи видео и создай клипы.\\n\\nТвоя реферальная ссылка:\\n{link}\\nПриглашено: {referrals}",reply_markup=InlineKeyboardMarkup(keyboard))
def main():
    if not TOKEN: raise RuntimeError("Не задан BOT_TOKEN")
    app=Application.builder().token(TOKEN).build(); app.add_handler(CommandHandler("start",start)); app.run_polling()
if __name__=="__main__": main()
