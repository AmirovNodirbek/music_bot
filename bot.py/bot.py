import os
import logging
import tempfile
import asyncio
import aiohttp
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackContext, CallbackQueryHandler
import yt_dlp
import ffmpeg
from concurrent.futures import ThreadPoolExecutor

# Log konfiguratsiyasi
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot tokeni
BOT_TOKEN = "8489467497:AAFWUYarCZ8-9f2otrF-R7RalzH4In2Gb00"

# Executor for blocking tasks
executor = ThreadPoolExecutor(max_workers=5)


# YouTube qidiruv funksiyasi
async def youtube_search(query, limit=10):
    try:
        url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                html = await response.text()

                # YouTube JSON ma'lumotlarini topish
                start_str = 'var ytInitialData = '
                end_str = ';</script>'
                start_idx = html.find(start_str)

                if start_idx == -1:
                    return []

                start_idx += len(start_str)
                end_idx = html.find(end_str, start_idx)
                json_str = html[start_idx:end_idx]

                data = json.loads(json_str)

                # Video ma'lumotlarini chiqarish
                videos = []
                contents = data['contents']['twoColumnSearchResultsRenderer']['primaryContents']['sectionListRenderer'][
                    'contents']

                for content in contents:
                    if 'itemSectionRenderer' in content:
                        items = content['itemSectionRenderer']['contents']
                        for item in items:
                            if 'videoRenderer' in item:
                                video = item['videoRenderer']
                                video_id = video.get('videoId', '')
                                title = video.get('title', {}).get('runs', [{}])[0].get('text', 'Noma\'lum')
                                duration = video.get('lengthText', {}).get('simpleText', 'Noma\'lum')
                                views = video.get('viewCountText', {}).get('simpleText', 'Noma\'lum')

                                if video_id and title != 'Noma\'lum':
                                    videos.append({
                                        'id': video_id,
                                        'title': title,
                                        'duration': duration,
                                        'views': views
                                    })

                                if len(videos) >= limit:
                                    return videos

                return videos

    except Exception as e:
        logger.error(f"YouTube qidiruvida xato: {e}")
        return []


# Start komandasi
async def start(update: Update, context: CallbackContext):
    user = update.effective_user
    welcome_text = f"""
    🎵 Salom {user.first_name}! 🎵

    Men musiqa qidirish va yuklab olish botiman.

    ✨ *Qanday ishlatish:*
    - Qo'shiq nomi yoki artist nomini yuboring
    - Men sizga topilgan natijalarni chiqaramn
    - Yuklab olish uchun istalgan trekni tanlang

    📝 *Misol:*
    - "Ed Sheeran Shape of You"
    - "Taylor Swift"
    - "O'tkir Xoshimov qo'shiqlari"

    🎧 *Tinglash:*
    - Musiqani 30 soniyagacha tinglash imkoniyati

    Botdan to'liq foydalanish uchun menga qoshiq nomi yoki artist nomini yuboring!
    """
    await update.message.reply_text(welcome_text, parse_mode='Markdown')


# Musiqa qidirish funksiyasi
async def search_music(update: Update, context: CallbackContext):
    query = ""

    # Komanda orqali yoki oddiy xabar orqali qidirish
    if context.args:
        query = " ".join(context.args)
    elif update.message.text:
        query = update.message.text

    if not query:
        await update.message.reply_text(
            "Iltimos, qidirish uchun qoshiq nomini kiriting. Masalan: Ed Sheeran Shape of You")
        return

    await update.message.reply_text(f"🔍 *{query}* qidirilmoqda...", parse_mode='Markdown')

    try:
        # YouTube dan qidirish
        results = await youtube_search(query, limit=10)

        if not results:
            await update.message.reply_text("Hech narsa topilmadi. Boshqa so'rov bilan qayta urinib ko'ring.")
            return

        keyboard = []
        for i, video in enumerate(results):
            title = video['title'][:30] + "..." if len(video['title']) > 30 else video['title']
            duration = video.get('duration', 'Noma\'lum')
            keyboard.append(
                [InlineKeyboardButton(f"{i + 1}. {title} ({duration})", callback_data=f"download_{video['id']}")])

        # Qayta qidirish tugmasi
        keyboard.append([InlineKeyboardButton("🔄 Boshqa qidirish", callback_data="new_search")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Topilgan natijalar:", reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Qidiruvda xato: {e}")
        await update.message.reply_text("Qidiruvda xatolik yuz berdi. Iltimos, keyinroq qayta urinib ko'ring.")


# Xabarlarni qayta ishlash - faqat qo'shiq nomi yozilsa avtomatik qidirish
async def handle_message(update: Update, context: CallbackContext):
    # Faqat oddiy xabarlarni qayta ishlaymiz, buyruqlarni emas
    if update.message.text and not update.message.text.startswith('/'):
        await search_music(update, context)


# Yuklab olish tugmalarini boshqarish
async def button_handler(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("download_"):
        video_id = query.data.replace("download_", "")
        await download_music(update, context, video_id)
    elif query.data == "new_search":
        await query.edit_message_text("Yangi qidirish uchun qo'shiq nomini yuboring.")


# Musiqani yuklab olish (yt-dlp bilan - yangi usul)
def download_audio(video_id):
    try:
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': '%(title)s.%(ext)s',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'quiet': True,
            'no_warnings': True,
        }

        with tempfile.TemporaryDirectory() as tmp_dir:
            ydl_opts['outtmpl'] = os.path.join(tmp_dir, '%(title)s.%(ext)s')

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
                filename = ydl.prepare_filename(info)

                # MP3 faylni topish
                base_filename = filename.rsplit('.', 1)[0]
                mp3_filename = base_filename + '.mp3'

                if not os.path.exists(mp3_filename):
                    # Agar MP3 konvert qilinmagan bo'lsa, original fayldan foydalanish
                    mp3_filename = filename

                # Audio faylni o'qish
                with open(mp3_filename, 'rb') as audio_file:
                    audio_data = audio_file.read()

                return audio_data, {
                    'title': info.get('title', 'Noma\'lum'),
                    'author': info.get('uploader', 'Noma\'lum'),
                    'duration': info.get('duration', 0)
                }

    except Exception as e:
        logger.error(f"Yuklab olishda xato: {e}")
        return None, f"Xatolik: {str(e)}"


# Musiqani yuklab olish
async def download_music(update: Update, context: CallbackContext, video_id):
    query = update.callback_query
    await query.edit_message_text("📥 Musiqa yuklanmoqda...")

    try:
        # ThreadPool orqali bloklovchi operatsiyani bajarish
        loop = asyncio.get_event_loop()
        audio_data, result = await loop.run_in_executor(executor, download_audio, video_id)

        if audio_data is None:
            await query.edit_message_text(f"❌ {result}")
            return

        # Audio yuborish
        await context.bot.send_audio(
            chat_id=query.message.chat_id,
            audio=audio_data,
            title=result['title'][:64],  # Telegram cheklovi
            performer=result['author'][:64] if result['author'] else "Noma'lum",
            duration=result['duration'],
            caption=f"🎵 {result['title']}\n🎤 {result['author']}\n⏱ {result['duration']} soniya"
        )

        await query.edit_message_text("✅ Musiqa muvaffaqiyatli yuklandi!")

    except Exception as e:
        logger.error(f"Yuklab olishda xato: {e}")
        await query.edit_message_text(
            "Musiqani yuklab olishda xatolik yuz berdi. Iltimos, keyinroq qayta urinib ko'ring.")


# Top musiqalarni ko'rsatish
async def top_music(update: Update, context: CallbackContext):
    try:
        # Oddiy top musiqalar ro'yxati
        top_songs = [
            "1. The Weeknd - Blinding Lights",
            "2. Ed Sheeran - Shape of You",
            "3. Lewis Capaldi - Someone You Loved",
            "4. Post Malone - Circles",
            "5. Tones and I - Dance Monkey",
            "6. Dua Lipa - Don't Start Now",
            "7. Maroon 5 - Memories",
            "8. Harry Styles - Watermelon Sugar",
            "9. Billie Eilish - bad guy",
            "10. The Weeknd - Save Your Tears"
        ]

        top_list = "\n".join(top_songs)
        keyboard = [
            [InlineKeyboardButton("1. The Weeknd - Blinding Lights", callback_data="download_4NRXx6U8ABQ")],
            [InlineKeyboardButton("2. Ed Sheeran - Shape of You", callback_data="download_JGwWNGJdvx8")],
            [InlineKeyboardButton("3. Lewis Capaldi - Someone You Loved", callback_data="download_zABLecsR5UE")],
            [InlineKeyboardButton("🔍 Boshqa qidirish", callback_data="new_search")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(f"🏆 Mashhur Musiqalar:\n\n{top_list}", reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Top musiqalarni ko'rsatishda xato: {e}")
        await update.message.reply_text("Top musiqalarni ko'rsatishda xatolik yuz berdi.")


# Yordam komandasi
async def help_command(update: Update, context: CallbackContext):
    help_text = """
    🎵 *Musiqa Boti Yordami* 🎵

    *Buyruqlar:*
    /start - Botni ishga tushirish
    /top - Eng mashhur musiqalar
    /help - Yordam ko'rsatish

    *Qanday ishlatish:*
    1. Qidirmoqchi bo'lgan qo'shiqning nomini yozing
    2. Bot sizga topilgan natijalarni chiqaradi
    3. Yuklab olish uchun istalgan trekni tanlang
    4. Audio fayl avtomatik yuklab olinadi

    *Eslatma:*
    - `/search` yozish shart emas, faqat qo'shiq nomini yuboring
    - Ba'zi treklarni yuklab bo'lmasligi mumkin

    *Namuna:*
    - shakira
    - bohemian rhapsody
    - sevgi qo'shiqlari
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
    print("Bot ishga tushdi...")
    application.run_polling()


if __name__ == '__main__':
    main()

