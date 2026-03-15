# ===== প্রথম অংশ: Base64 থেকে credentials.json তৈরি =====
import base64
import json
import os

# Base64 থেকে credentials.json তৈরি করুন (Railway-এর জন্য)
if os.getenv('CREDENTIALS_BASE64'):
    print("🔑 Base64 থেকে credentials.json তৈরি হচ্ছে...")
    creds_base64 = os.getenv('CREDENTIALS_BASE64')
    creds_json = base64.b64decode(creds_base64).decode()
    creds = json.loads(creds_json)
    
    with open('credentials.json', 'w') as f:
        json.dump(creds, f)
    print("✅ credentials.json তৈরি হয়েছে! ফাইল আছে কিনা চেক করুন:")
    # ফাইল আছে কিনা চেক করুন
    if os.path.exists('credentials.json'):
        print("   ✅ credentials.json ফাইলটি তৈরি হয়েছে!")
    else:
        print("   ❌ credentials.json তৈরি হয়নি!")
else:
    print("⚠️ CREDENTIALS_BASE64 variable পাওয়া যায়নি! লোকাল credentials.json ব্যবহার করা হবে।")
# ===== প্রথম অংশ শেষ =====

# ===== এরপর আপনার আগের কোড (পুরোপুরি) =====
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackQueryHandler, ContextTypes
from functools import wraps
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime

# লগিং সেটআপ
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ============ শুধু এই অংশটুকু পরিবর্তন করুন ============
BOT_TOKEN = "8639653094:AAHoHXrbXqePj4emZHuw2kYO6E5_ZDUIydk"  # আপনার বট টোকেন
CHANNEL_USERNAME = "@chanel44455"  # আপনার চ্যানেল ইউজারনেম
CHANNEL_ID = -1003888038809  # আপনার চ্যানেল আইডি
CHANNEL_LINK = f"https://t.me/{CHANNEL_USERNAME[1:]}"
ADMIN_IDS = [7600548130]  # আপনার টেলিগ্রাম আইডি

# 🔴 এখানে আপনার Google Sheet Link পেস্ট করুন:
GOOGLE_SHEET_URL = "https://docs.google.com/spreadsheets/d/18eLwGAw4BCWvVozHHYMMJpNBF77r2UBZaFFpOw1MMfQ/edit?usp=sharing"
# ===================================================

# Google Sheets সেটআপ
class GoogleSheetDB:
    def __init__(self):
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        
        # JSON ফাইল থেকে ক্রেডেনশিয়াল লোড
        try:
            # প্রথমে চেক করুন credentials.json ফাইল আছে কিনা
            if not os.path.exists('credentials.json'):
                print("❌ credentials.json ফাইল পাওয়া যায়নি!")
                self.sheet = None
                return
                
            creds = ServiceAccountCredentials.from_json_keyfile_name('credentials.json', scope)
            self.client = gspread.authorize(creds)
            
            # URL থেকে শিট আইডি বের করা
            if '/d/' in GOOGLE_SHEET_URL:
                sheet_id = GOOGLE_SHEET_URL.split('/d/')[1].split('/')[0]
                self.sheet = self.client.open_by_key(sheet_id).sheet1
            else:
                self.sheet = self.client.open_by_url(GOOGLE_SHEET_URL).sheet1
            
            # হেডার তৈরি
            self._init_sheet()
            print("✅ Google Sheets সংযুক্ত হয়েছে!")
        except Exception as e:
            print(f"❌ Google Sheets সংযোগ ব্যর্থ: {e}")
            self.sheet = None
    
    def _init_sheet(self):
        try:
            headers = self.sheet.row_values(1)
            if not headers:
                self.sheet.append_row(['Timestamp', 'User ID', 'Username', 'File Name', 'File ID', 'File Type'])
                print("✅ Google Sheets হেডার তৈরি হয়েছে!")
        except Exception as e:
            print(f"❌ হেডার তৈরি করতে সমস্যা: {e}")
            pass
    
    def save_data(self, user_id, username, file_name, file_id, file_type):
        try:
            if self.sheet:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.sheet.append_row([timestamp, str(user_id), username or "N/A", file_name, file_id, file_type])
                print(f"✅ ডাটা সেভ হয়েছে: {file_name}")
                return True
            else:
                print("❌ Google Sheets সংযোগ নেই!")
                return False
        except Exception as e:
            print(f"❌ Google Sheets Error: {e}")
            return False

# Google Sheets অবজেক্ট তৈরি
print("🔄 Google Sheets অবজেক্ট তৈরি হচ্ছে...")
gs_db = GoogleSheetDB()
if gs_db.sheet:
    print("✅ Google Sheets প্রস্তুত!")
else:
    print("⚠️ Google Sheets কাজ করছে না!")

# ইউজার সেশন
user_sessions = {}

# চেক মেম্বারশিপ ফাংশন
async def check_membership(user_id, context):
    try:
        member = await context.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception as e:
        logger.error(f"Membership check error: {e}")
        return False

# মেম্বারশিপ ডেকোরেটর
def require_membership(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        if not update.message:
            return
        
        user_id = update.effective_user.id
        is_member = await check_membership(user_id, context)
        
        if not is_member:
            keyboard = [[InlineKeyboardButton("🔹 Join Channel", url=CHANNEL_LINK)],
                       [InlineKeyboardButton("✅ I've Joined", callback_data='verify_join')]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                f"⛔️ Access Denied!\n\nYou must join our channel first:\n🔹 {CHANNEL_USERNAME}",
                reply_markup=reply_markup
            )
            return
        
        return await func(update, context, *args, **kwargs)
    return wrapper

# /start কমান্ড
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    first_name = update.effective_user.first_name
    
    is_member = await check_membership(user_id, context)
    
    if not is_member:
        keyboard = [[InlineKeyboardButton("🔹 Join Channel", url=CHANNEL_LINK)],
                   [InlineKeyboardButton("✅ I've Joined", callback_data='verify_join')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"⛔️ Access Denied!\n\nYou must join our channel first:\n🔹 {CHANNEL_USERNAME}",
            reply_markup=reply_markup
        )
        return
    
    await update.message.reply_text(
        f"👋 Hello {first_name}!\n\n🎉 Welcome to the bot!\nSend me any photo, video or file and I will reply with its ID!"
    )

# ভেরিফিকেশন হ্যান্ডলার
async def verify_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    is_member = await check_membership(user_id, context)
    
    if is_member:
        keyboard = [[InlineKeyboardButton("🎉 Start Using Bot", callback_data='use_bot')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            "✅ Verification Successful!\n\nYou can now use the bot!",
            reply_markup=reply_markup
        )
    else:
        keyboard = [[InlineKeyboardButton("🔹 Join Channel", url=CHANNEL_LINK)],
                   [InlineKeyboardButton("✅ I've Joined", callback_data='verify_join')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            "❌ You are not a member yet!\n\nPlease join our channel first:",
            reply_markup=reply_markup
        )

async def use_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "✅ You can now use the bot!\n\nSend me any media:\n🖼️ Photo\n🎥 Video\n📄 File\n🎵 Audio\n🎤 Voice\n🎪 GIF\n😊 Sticker"
    )

# ============ মিডিয়া হ্যান্ডলার ============
@require_membership
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        photo = update.message.photo[-1]
        file_id = photo.file_id
        user = update.effective_user
        
        # Google Sheets-এ সেভ
        gs_db.save_data(user.id, user.username, f"photo.jpg", file_id, "photo")
        
        await update.message.reply_text(f"🖼️ **Photo ID:**\n`{file_id}`", parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error in handle_photo: {e}")

@require_membership
async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        video = update.message.video
        file_id = video.file_id
        user = update.effective_user
        
        gs_db.save_data(user.id, user.username, f"video.mp4", file_id, "video")
        
        await update.message.reply_text(f"🎥 **Video ID:**\n`{file_id}`", parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error in handle_video: {e}")

@require_membership
async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        doc = update.message.document
        file_id = doc.file_id
        user = update.effective_user
        file_name = doc.file_name or "unknown.bin"
        
        # ফাইল টাইপ
        file_ext = file_name.split('.')[-1].lower() if '.' in file_name else 'unknown'
        file_type = "document"
        
        if file_ext == 'apk': file_type = "apk"
        elif file_ext == 'pdf': file_type = "pdf"
        elif file_ext == 'txt': file_type = "text"
        elif file_ext in ['jpg','jpeg','png']: file_type = "image"
        
        gs_db.save_data(user.id, user.username, file_name, file_id, file_type)
        
        await update.message.reply_text(f"📄 **File ID:**\n`{file_id}`", parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error in handle_document: {e}")

@require_membership
async def handle_audio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        audio = update.message.audio
        file_id = audio.file_id
        user = update.effective_user
        
        gs_db.save_data(user.id, user.username, audio.file_name or "audio.mp3", file_id, "audio")
        
        await update.message.reply_text(f"🎵 **Audio ID:**\n`{file_id}`", parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error in handle_audio: {e}")

@require_membership
async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        voice = update.message.voice
        file_id = voice.file_id
        user = update.effective_user
        
        gs_db.save_data(user.id, user.username, f"voice.ogg", file_id, "voice")
        
        await update.message.reply_text(f"🎤 **Voice ID:**\n`{file_id}`", parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error in handle_voice: {e}")

@require_membership
async def handle_animation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        anim = update.message.animation
        file_id = anim.file_id
        user = update.effective_user
        
        gs_db.save_data(user.id, user.username, "animation.gif", file_id, "gif")
        
        await update.message.reply_text(f"🎪 **GIF ID:**\n`{file_id}`", parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error in handle_animation: {e}")

@require_membership
async def handle_sticker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        sticker = update.message.sticker
        file_id = sticker.file_id
        user = update.effective_user
        
        gs_db.save_data(user.id, user.username, f"sticker.webp", file_id, "sticker")
        
        await update.message.reply_text(f"😊 **Sticker ID:**\n`{file_id}`", parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error in handle_sticker: {e}")

@require_membership
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Please send a media file!")

# /help কমান্ড
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 **How to use:**\n\n1️⃣ Join channel\n2️⃣ Send any media\n3️⃣ Get ID instantly!",
        parse_mode='Markdown'
    )

# /about কমান্ড
async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"ℹ️ **About Bot:**\n\nName: Media ID Bot\nChannel: {CHANNEL_USERNAME}",
        parse_mode='Markdown'
    )

# /stats কমান্ড
async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Access Denied!")
        return
    
    await update.message.reply_text(
        f"📊 **Bot Stats:**\n\n✅ Bot active\n📢 {CHANNEL_USERNAME}\n\n📋 Google Sheet:\n{GOOGLE_SHEET_URL}",
        parse_mode='Markdown'
    )

# Error handler
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        logger.error(f"Error: {context.error}")
        if update and update.effective_message:
            await update.effective_message.reply_text("⚠️ An error occurred!")
    except:
        pass

# Main function
def main():
    print(f"\n🤖 Bot starting...")
    print(f"📢 Channel: {CHANNEL_USERNAME}")
    print(f"📊 Google Sheet: {GOOGLE_SHEET_URL}\n")
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Command handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("about", about_command))
    app.add_handler(CommandHandler("stats", stats_command))
    
    # Callback handlers
    app.add_handler(CallbackQueryHandler(verify_join, pattern='^verify_join$'))
    app.add_handler(CallbackQueryHandler(use_bot, pattern='^use_bot$'))
    
    # Media handlers
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.VIDEO, handle_video))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(MessageHandler(filters.AUDIO, handle_audio))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))
    app.add_handler(MessageHandler(filters.ANIMATION, handle_animation))
    app.add_handler(MessageHandler(filters.Sticker.ALL, handle_sticker))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    app.add_error_handler(error_handler)
    
    print("✅ Bot running! Press Ctrl+C to stop.\n")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()