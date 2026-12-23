import asyncio
import html
import logging
import os
import sqlite3
from datetime import datetime

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, ErrorEvent, Message
from dotenv import load_dotenv

from db import BotDatabase, FCDatabase
from report import build_report

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
# .env ichida: ADMINS=123456789,987654321
ADMINS = [int(x) for x in os.getenv("ADMINS", "").replace(" ", "").split(",") if x]
# FC backend bazasi (db.sqlite3), faqat o'qiladi
FC_DB_PATH = os.getenv("FC_DB_PATH", "")
# Botning o'z bazasi
DB_PATH = os.getenv("DB_PATH") or "bot.db"

router = Router()
# Passport ma'lumotlari guruhlarda aylanmasin
router.message.filter(F.chat.type == ChatType.PRIVATE)


class Form(StatesGroup):
    passport = State()
    photo = State()


cancel_hint = "\n\n<i>Bekor qilish uchun /cancel</i>"


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Salom, rasm topshirish uchun /add buyrug'ini yuboring")


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Bekor qilindi. Qaytadan boshlash uchun /add")


@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Form.passport)
    await message.answer(
        "1. Passport seriya va raqamingizni kiriting (masalan: AA1234567)" + cancel_hint
    )


@router.message(Command("report"), F.from_user.id.in_(ADMINS))
async def cmd_report(message: Message, fc: FCDatabase, db: BotDatabase):
    employees = fc.employees()
    submitted = db.submitted()
    missing = [e for e in employees if e.passport not in submitted]

    if not employees:
        await message.answer("FC bazasida faol xodimlar yo'q.")
        return
    if not missing:
        await message.answer(f"✅ Barcha xodimlar ({len(employees)}) rasm topshirgan.")
        return

    pdf = await asyncio.to_thread(build_report, missing, len(employees))
    await message.answer_document(
        BufferedInputFile(pdf, f"rasm_topshirmaganlar_{datetime.now():%Y-%m-%d}.pdf"),
        caption=(
            f"Jami: {len(employees)}\n"
            f"Topshirgan: {len(employees) - len(missing)}\n"
            f"Topshirmagan: {len(missing)}"
        ),
    )


@router.message(Command("report"))
async def report_denied(message: Message):
    await message.answer("Bu buyruq faqat adminlar uchun.")


# 1. Passport
@router.message(Form.passport, F.text)
async def get_passport(
    message: Message, state: FSMContext, fc: FCDatabase, db: BotDatabase
):
    employee = fc.find(message.text)
    if not employee:
        await message.answer(
            "❌ Bu passport seriyasi bazadan topilmadi. Tekshirib, qaytadan kiriting."
            + cancel_hint
        )
        return

    await state.update_data(passport=employee.passport)
    await state.set_state(Form.photo)
    note = (
        "\nSiz avval rasm topshirgansiz, yangisi eskisining o'rniga yoziladi."
        if employee.passport in db.submitted()
        else ""
    )
    await message.answer(
        f"✅ {html.escape(employee.full_name)}\n"
        f"🏢 {html.escape(employee.department[:300])}\n{note}\n"
        "2. Rasmingizni yuboring 🖼" + cancel_hint
    )


@router.message(Form.passport)
async def wrong_passport(message: Message):
    await message.answer("Avval passport seriya va raqamingizni matn ko'rinishida yozing.")


# 2. Rasm
@router.message(Form.photo, F.photo)
async def get_photo(
    message: Message, state: FSMContext, bot: Bot, fc: FCDatabase, db: BotDatabase
):
    data = await state.get_data()
    # Albom yuborilsa faqat birinchi rasm olinishi uchun holat darhol tozalanadi
    await state.clear()
    if "passport" not in data:
        return  # albomning qolgan rasmlari

    employee = fc.find(data["passport"])
    if not employee:
        await message.answer("❌ Siz bazadan topilmadingiz. Qaytadan boshlash uchun /add")
        return

    photo = message.photo[-1].file_id
    resubmitted = employee.passport in db.submitted()
    user = message.from_user
    username = f"@{user.username}" if user.username else "yo'q"
    caption = (
        f"📥 <b>{'Rasm qayta yuborildi' if resubmitted else 'Yangi rasm'}</b>\n\n"
        f"👤 <b>Ism familiya:</b> {html.escape(employee.full_name[:200])}\n"
        f"🏢 <b>Bo'lim:</b> {html.escape(employee.department[:300])}\n\n"
        f"🆔 Yuboruvchi: <a href=\"tg://user?id={user.id}\">{html.escape(user.full_name)}</a> "
        f"({username}, <code>{user.id}</code>)"
    )

    sent = 0
    for admin_id in ADMINS:
        try:
            await bot.send_photo(admin_id, photo=photo, caption=caption)
            sent += 1
        except Exception as e:
            logging.warning("Admin %s ga yuborilmadi: %s", admin_id, e)

    if not sent:
        await message.answer(
            "⚠️ Ma'lumot yuborishda xatolik. Keyinroq /add orqali urinib ko'ring."
        )
        return

    db.save(employee, photo, user.id)
    await message.answer("✅ Rasmingiz qabul qilindi. Rahmat!")


@router.message(Form.photo)
async def wrong_photo(message: Message):
    await message.answer("Iltimos, rasm yuboring (fayl emas, rasm sifatida).")


@router.error()
async def on_error(event: ErrorEvent):
    logging.error("Xatolik", exc_info=event.exception)
    if event.update.message:
        await event.update.message.answer("⚠️ Xatolik yuz berdi. Keyinroq urinib ko'ring.")


async def main():
    logging.basicConfig(level=logging.INFO)
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN topilmadi. .env faylga BOT_TOKEN=... yozing.")
    if not ADMINS:
        logging.warning("ADMINS bo'sh! .env faylga ADMINS=123456789 yozing.")
    if not FC_DB_PATH:
        raise SystemExit("FC_DB_PATH topilmadi. .env faylga FC_DB_PATH=/.../db.sqlite3 yozing.")

    fc = FCDatabase(FC_DB_PATH)
    try:
        logging.info("FC bazasi: %d ta faol xodim", len(fc.employees()))
    except sqlite3.Error as e:
        raise SystemExit(f"FC bazasi o'qilmadi ({FC_DB_PATH}): {e}")

    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(fc=fc, db=BotDatabase(DB_PATH))
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
