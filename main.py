import os
import sqlite3
import logging
from aiogram import Bot, Dispatcher, html, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, ChatMemberUpdated
from aiogram.filters import CommandStart, ChatMemberUpdatedFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# 1. BOT SOZLAMALARI (O'zingizning Tokeningiz va Sayt manzilingizni yozing)
BOT_TOKEN = "8960440955:AAGUT3s5Tk0a6WUEzGz7zC5zuzwI8W7RUlE"
SAYT_LINKI = "https://kunlik-reja-intizom.vercel.app"  # Siz yasagan REJAM sayti linki

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# 2. MA'LUMOTLAR BAZASI (SQLite) BIREDAN ISHGA TUSHADI
conn = sqlite3.connect("users_data.db")
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    telegram_id INTEGER PRIMARY KEY,
    ism TEXT,
    familiya TEXT,
    telefon TEXT
)
""")
conn.commit()

# FSM - Ma'lumotlarni ketma-ket so'rab olish holatlari
class RegisterState(StatesGroup):
    ism = State()
    familiya = State()
    telefon = State()

# 3. SHAXSIY CHAT: /START BUYRUG'I
@dp.message(CommandStart(), F.chat.type == "private")
async def start_private(message: Message, state: FSMContext):
    user_id = message.from_user.id
    
    # Bazadan tekshiramiz, agar bu odam oldin ro'yxatdan o'tgan bo'lsa, to'g'ridan-to'g'ri saytni beramiz
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (user_id,))
    user = cursor.fetchone()
    
    if user:
        # Eski foydalanuvchiga xush kelibsiz matni
        text = (
            f"👋 Assalomu alaykum, {html.bold(user[1])}!\n\n"
            f"Siz tizimimizda ro'yxatdan o'tgansiz. O'z shaxsiy reja daftaringizni yuritishda davom etishingiz mumkin.\n\n"
            f"👇 Quyidagi tugma orqali saytga o'ting:"
        )
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📝 REJAM Saytiga O'tish", url=SAYT_LINKI)]
        ])
        await message.answer(text, reply_markup=markup, parse_mode="HTML")
    else:
        # Yangi foydalanuvchi bo'lsa, avval o'zingiz haqingizda ma'lumot
        about_me = (
            f"👋 {html.bold('Assalomu alaykum!')}\n\n"
            f"Mening ismim [Ismingiz]. Men insonlarga o'z vaqtlarini to'g'ri rejalashtirish, "
            f"tartibli hayot kechirish va maqsadlariga osonroq erishishda yordam beraman.\n\n"
            f"Siz uchun maxsus ishlab chiqilgan {html.bold('REJAM')} shaxsiy tizimidan foydalanish uchun "
            f"iltimos, qisqa ro'yxatdan o'ting.\n\n"
            f"✍️ Birinchi navbatda, {html.underline('Ismingizni')} kiriting:"
        )
        await message.answer(about_me, parse_mode="HTML")
        await state.set_state(RegisterState.ism)

# Ismni qabul qilish
@dp.message(RegisterState.ism, F.chat.type == "private")
async def get_ism(message: Message, state: FSMContext):
    await state.update_data(ism=message.text)
    await message.answer("📋 Endi, {html.underline('Familiyangizni')} kiriting:")
    await state.set_state(RegisterState.familiya)

# Familiyani qabul qilish
@dp.message(RegisterState.familiya, F.chat.type == "private")
async def get_familiya(message: Message, state: FSMContext):
    await state.update_data(familiya=message.text)
    
    # Telefon raqamini olish uchun maxsus tugma
    phone_keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await message.answer(
        "📞 Oxirgi bosqich! Pastdagi tugmani bosib, {html.bold('Telefon raqamingizni')} yuboring:", 
        reply_markup=phone_keyboard,
        parse_mode="HTML"
    )
    await state.set_state(RegisterState.telefon)

# Telefon raqamni qabul qilish va yakunlash
@dp.message(RegisterState.telefon, F.contact)
async def get_phone(message: Message, state: FSMContext):
    phone_number = message.contact.phone_number
    data = await state.get_data()
    
    # Bazaga saqlaymiz
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO users (telegram_id, ism, familiya, telefon) VALUES (?, ?, ?, ?)",
            (message.from_user.id, data['ism'], data['familiya'], phone_number)
        )
        conn.commit()
    except Exception as e:
        logging.error(f"Bazaga yozishda xato: {e}")

    await state.clear()

    # Ro'yxatdan o'tgan tugagach chiroyli qilib saytni taqdim etish
    success_text = (
        f"🎉 {html.bold('Tabriklaymiz! Ro\'yxatdan muvaffaqiyatli o\'tdingiz.')}\n\n"
        f"Sizning shaxsiy ma'lumotlaringiz muvaffaqiyatli saqlandi. Endi o'zingizni qiynayotgan muammolarni "
        f"hal qilish, kunlik va oylik rejalaringizni mukammal nazorat qilish vaqti keldi.\n\n"
        f"👇 Pastdagi tugmani bosing va tizimdan to'liq foydalaning:"
    )
    
    site_markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 REJAM Tizimini Ochish", url=SAYT_LINKI)]
    ])
    
    # Eski reply klaviaturani yo'qotish uchun bo'sh xabar yoki reply_markup o'chirish
    await message.answer("Ma'lumotlar qabul qilindi.", reply_markup=ReplyKeyboardMarkup(keyboard=[], remove_keyboard=True))
    await message.answer(success_text, reply_markup=site_markup, parse_mode="HTML")


# 4. GURUH: YANGI FOYDALANUVCHI QO'SHILGANDA AVTOMATIK JAVOB BERISH
@dp.chat_member()
async def welcome_new_member(event: ChatMemberUpdated):
    # Guruhga yangi odam kirgandagina ishlaydi
    if event.old_chat_member.status in ["left", "kicked", None]:
        new_user = event.new_chat_member.user
        
        group_welcome_text = (
            f"👋 Xush kelibsiz, {html.bold(new_user.full_name)}!\n\n"
            f"Guruhimizga xush kelibsiz! Agar siz ham {html.italic('«Mening rejam qani? Qanday qilib reja tuzaman?»')} deb o'ylayotgan bo'lsangiz, "
            f"biz siz uchun maxsus onlayn reja daftari tizimini tayyorlaganmiz.\n\n"
            f"🤖 Botimiz sizga shaxsiy reja daftaringizni ochib berishi uchun pastdagi tugmani bosib, shaxsiy chatda {html.bold('/start')} bosing:"
        )
        
        # Botning shaxsiy chatiga yo'naltiruvchi tugma (Deep link formatida)
        bot_username = (await bot.get_me()).username
        group_markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📝 Rejamni Ko'rish (Start bosing)", url=f"https://t.me/{bot_username}?start=group")]
        ])
        
        await bot.send_message(chat_id=event.chat.id, text=group_welcome_text, reply_markup=group_markup, parse_mode="HTML")


import asyncio
from aiohttp import web

async def handle(request):
    return web.Response(text="Bot is running live 24/7!")

async def main():
    # Web serverni fonda ishga tushirish (Render uchun shart)
    app = web.Application()
    app.router.add_get('/', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 10000)
    await site.start()
    
    # Botingizni qayta yurgizish
    await dp.start_polling(bot, allowed_updates=["message", "chat_member"])

if __name__ == "__main__":
    asyncio.run(main())