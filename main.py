
import os
import io
import requests
import telebot
from flask import Flask, request, abort
from telebot import types

TOKEN = os.environ["BOT_TOKEN"]
CLIENT_ID = os.environ["JAMENDO_CLIENT_ID"]
SECRET = os.environ["WEBHOOK_SECRET"]
BASE_URL = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)
API = "https://api.jamendo.com/v3.0/tracks/"
TRACKS = {}

@bot.message_handler(commands=["start"])
def start(message):
    bot.send_message(
        message.chat.id,
        "🎵 Welcome to NOVA MUSIC BOT!\n\n"
        "গানের নাম লিখে পাঠাও।\n"
        "আমি তোমাকে MP3 গান খুঁজে দেব।"
    )

@bot.message_handler(commands=["help"])
def help(message):
    bot.reply_to(message, "🎧 গানের নাম লিখে সার্চ করো।")

@bot.message_handler(func=lambda m: bool(m.text))
def search(message):
    query = message.text.strip()

    if len(query) < 2 or len(query) > 100:
        bot.reply_to(message, "সঠিক গানের নাম লিখো।")
        return

    status = bot.reply_to(message, "🔎 গান খোঁজা হচ্ছে...")

    try:
        r = requests.get(
            API,
            params={
                "client_id": CLIENT_ID,
                "format": "json",
                "namesearch": query,
                "limit": 5,
                "audioformat": "mp31"
            },
            timeout=25
        )
        r.raise_for_status()

        results = r.json().get("results", [])
        results = [
            t for t in results
            if t.get("audiodownload_allowed")
            and t.get("audiodownload")
        ]

        if not results:
            bot.edit_message_text(
                "😔 কোনো অনুমোদিত MP3 পাওয়া যায়নি।",
                message.chat.id,
                status.message_id
            )
            return

        keyboard = types.InlineKeyboardMarkup()

        for track in results:
            tid = str(track["id"])
            TRACKS[tid] = track

            title = track.get("name", "Music")
            artist = track.get("artist_name", "Unknown")

            keyboard.add(
                types.InlineKeyboardButton(
                    f"⬇️ {title[:20]} - {artist[:15]}",
                    callback_data="dl_" + tid
                )
            )

        bot.edit_message_text(
            "🎵 গান পাওয়া গেছে!\n\n"
            "পছন্দের গান নির্বাচন করো:",
            message.chat.id,
            status.message_id,
            reply_markup=keyboard
        )

    except Exception as e:
        print(e)
        bot.edit_message_text(
            "⚠️ সার্চ করা যাচ্ছে না। আবার চেষ্টা করো।",
            message.chat.id,
            status.message_id
        )

@bot.callback_query_handler(func=lambda c: c.data.startswith("dl_"))
def download(call):
    bot.answer_callback_query(call.id, "⏳ প্রস্তুত হচ্ছে...")

    track = TRACKS.get(call.data[3:])

    if not track:
        bot.send_message(call.message.chat.id, "আবার সার্চ করো।")
        return

    try:
        r = requests.get(track["audiodownload"], timeout=60)
        r.raise_for_status()

        if len(r.content) > 45 * 1024 * 1024:
            bot.send_message(call.message.chat.id, "ফাইলটি অনেক বড়।")
            return

        audio = io.BytesIO(r.content)
        audio.name = "NOVA_MUSIC.mp3"

        bot.send_audio(
            call.message.chat.id,
            audio,
            title=track.get("name", "Music"),
            performer=track.get("artist_name", "Unknown"),
            caption="🎵 NOVA MUSIC BOT"
        )

    except Exception as e:
        print(e)
        bot.send_message(call.message.chat.id, "MP3 পাঠানো যায়নি।")

@app.route("/")
def home():
    return "NOVA MUSIC BOT RUNNING!"

@app.route("/webhook", methods=["POST"])
def webhook():
    if request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token"
    ) != SECRET:
        abort(403)

    update = types.Update.de_json(request.get_data().decode())
    bot.process_new_updates([update])
    return "OK", 200

bot.remove_webhook()
bot.set_webhook(
    BASE_URL + "/webhook",
    secret_token=SECRET
)
