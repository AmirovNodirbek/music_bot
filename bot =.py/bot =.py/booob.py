import os
import logging
import tempfile
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackContext, CallbackQueryHandler
from youtubesearchpython import VideosSearch
from pytube import YouTube
import requests
from bs4 import BeautifulSoup
import ffmpeg
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Log konfiguratsiyasi
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot tokeni
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"

# Executor for blocking tasks
executor = ThreadPoolExecutor(max_workers=5)


# Start komandasi
async def start(update: Update, context: CallbackContext):
    user = update.effective_user
    welcome_text = f"""
    🎵 Salom {user.first_name}! 🎵

    Men musiqa qidirish va yuklab olish botiman. Quyidagi imkoniyatlarim bor:

    🔍 *Qidirish*: 
      - `/search [qoshiq nomi]` - Musiqa qidirish
      - Yoki shunchaki qoshiq nomini yuboring

    📥 *Yuklab olish*:
      - Topilgan musiqalardan birini tanlang va yuklab oling

    🎧 *Tinglash*:
      - Musiqani 30 soniyagacha tinglash imkoniyati

    Botdan to'liq foydalanish uchun menga qoshiq nomi yoki artist nomini yuboring!
    """
    await update.message.reply_text(welcome_text, parse_mode='Markdown')


# Musiqa qidirish funksiyasi
async def search_music(update: Update, context: CallbackContext):
    query = " ".join(context.args)

    if not query:
        await update.message.reply_text(
            "Iltimos, qidirish uchun qoshiq nomini kiriting. Masalan: /search Ed Sheeran Shape of You")
        return

    await update.message.reply_text(f"🔍 *{query}* qidirilmoqda...", parse_mode='Markdown')

    try:
        # YouTube dan qidirish
        videos_search = VideosSearch(query, limit=10)
        results = videos_search.result()

        if not results['result']:
            await update.message.reply_text("Hech narsa topilmadi. Boshqa so'rov bilan qayta urinib ko'ring.")
            return

        keyboard = []
        for i, video in enumerate(results['result']):
            title = video['title']
            duration = video.get('duration', 'Noma\'lum')
            keyboard.append(
                [InlineKeyboardButton(f"{i + 1}. {title} ({duration})", callback_data=f"download_{video['id']}")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Topilgan natijalar:", reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Qidiruvda xato: {e}")
        await update.message.reply_text("Qidiruvda xatolik yuz berdi. Iltimos, keyinroq qayta urinib ko'ring.")


# Xabarlarni qayta ishlash
async def handle_message(update: Update, context: CallbackContext):
    if update.message.text:
        # Foydalanuvchi xabari bo'lsa, uni qidirish uchun ishlatamiz
        context.args = update.message.text.split()
        await search_music(update, context)


# Yuklab olish tugmalarini boshqarish
async def button_handler(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("download_"):
        video_id = query.data.replace("download_", "")
        await download_music(update, context, video_id)


# Musiqani yuklab olish
async def download_music(update: Update, context: CallbackContext, video_id):
    query = update.callback_query
    await query.edit_message_text("📥 Musiqa yuklanmoqda...")

    try:
        # YouTube video ma'lumotlarini olish
        yt = YouTube(f"https://www.youtube.com/watch?v={video_id}")
        stream = yt.streams.filter(only_audio=True).first()

        if not stream:
            await query.edit_message_text("Musiqani yuklab bo'lmadi.")
            return

        # Vaqtinchalik fayl yaratish
        with tempfile.TemporaryDirectory() as tmp_dir:
            # Audio yuklab olish
            audio_path = os.path.join(tmp_dir, f"{yt.title}.mp3")
            stream.download(output_path=tmp_dir, filename="temp_audio")

            # FFmpeg orqali MP3 ga konvert qilish
            temp_audio_path = os.path.join(tmp_dir, "temp_audio")
            (
                ffmpeg
                .input(temp_audio_path)
                .output(audio_path, acodec='libmp3lame', ab='128k')
                .overwrite_output()
                .run(quiet=True)
            )

            # Audio yuborish
            await context.bot.send_audio(
                chat_id=query.message.chat_id,
                audio=open(audio_path, 'rb'),
                title=yt.title,
                performer=yt.author,
                duration=yt.length,
                caption=f"🎵 {yt.title}\n🎤 {yt.author}\n⏱ {yt.length} soniya"
            )

            await query.edit_message_text("✅ Musiqa muvaffaqiyatli yuklandi!")

    except Exception as e:
        logger.error(f"Yuklab olishda xato: {e}")
        await query.edit_message_text(
            "Musiqani yuklab olishda xatolik yuz berdi. Iltimos, keyinroq qayta urinib ko'ring.")


# Top musiqalarni ko'rsatish
async def top_music(update: Update, context: CallbackContext):
    try:
        # Billboard top 100 dan musiqalarni olish
        url = "https://www.billboard.com/charts/hot-100/"
        response = requests.get(url)
        soup = BeautifulSoup(response.text, 'html.parser')

        songs = []
        song_elements = soup.select('.o-chart-results-list-row-container .c-title')
        artist_elements = soup.select('.o-chart-results-list-row-container .c-label')

        for i, (song, artist) in enumerate(zip(song_elements[:10], artist_elements[:10])):
            songs.append(f"{i + 1}. {song.text.strip()} - {artist.text.strip()}")

        top_list = "\n".join(songs)
        await update.message.reply_text(f"🏆 Billboard Top 10:\n\n{top_list}")

    except Exception as e:
        logger.error(f"Top musiqalarni olishda xato: {e}")
        await update.message.reply_text("Top musiqalarni olishda xatolik yuz berdi.")


# Yordam komandasi
async def help_command(update: Update, context: CallbackContext):
    help_text = """
    🎵 *Musiqa Boti Yordami* 🎵

    *Buyruqlar:*
    /start - Botni ishga tushirish
    /search [nomi] - Musiqa qidirish
    /top - Eng mashhur musiqalar
    /help - Yordam ko'rsatish

    *Qanday ishlatish:*
    1. Qidirmoqchi bo'lgan qo'shiqning nomini yozing
    2. Bot sizga topilgan natijalarni chiqaradi
    3. Yuklab olish uchun istalgan trekni tanlang
    4. Audio fayl avtomatik yuklab olinadi

    *Eslatma:* Ba'zi treklarni yuklab bo'lmasligi mumkin, bu video egasining cheklovlari bilan bog'liq.
    """
    await update.message.reply_text(help_text, parse_mode='Markdown')


# Asosiy funksiya
def main():
    # Botni yaratish
    application = Application.builder().token(BOT_TOKEN).build()

    # Handlerlar
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("search", search_music))
    application.add_handler(CommandHandler("top", top_music))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Botni ishga tushirish
    application.run_polling()
    print("Bot ishga tushdi...")


if __name__ == '__main__':
    main()