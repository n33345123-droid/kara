import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = "8783213883:AAFWuEOTy1DXq1rezp8hwRZq4fYGINzKVz4"
ADMIN_ID = 8107760465  # ваш Telegram ID (узнать: @userinfobot)

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

# Просто список пользователей: {user_id: {"name": ..., "username": ...}}
users: dict[int, dict] = {}


class ReplyStates(StatesGroup):
    waiting_text = State()


# ——— Пользователь нажимает Start ———
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    u = message.from_user

    if u.id == ADMIN_ID:
        await message.answer(
            "Вы админ.\n/list — список тех, кому можно ответить."
        )
        return

    if u.id not in users:
        users[u.id] = {"name": u.full_name or str(u.id), "username": u.username}
        await message.answer("Привет! Ваше сообщение принято, ожидайте ответа.")
        # уведомление админу (необязательно)
        try:
            await bot.send_message(
                ADMIN_ID,
                f"Новое обращение: {u.full_name} (@{u.username or '—'})"
            )
        except Exception:
            pass
    else:
        await message.answer("Вы уже в списке. Ожидайте ответа.")


# ——— Админ запрашивает список с кнопками ———
@dp.message(Command("list"))
async def cmd_list(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    if not users:
        await message.answer("Список пуст.")
        return

    kb = InlineKeyboardBuilder()
    for uid, info in users.items():
        label = f"{info['name']}"[:30]
        if info.get("username"):
            label = f"{info['name']} (@{info['username']})"[:40]
        kb.button(text=label, callback_data=f"pick:{uid}")
    kb.adjust(2)  # по 2 кнопки в ряд

    await message.answer("Кому ответить?", reply_markup=kb.as_markup())


# ——— Админ нажал кнопку ———
@dp.callback_query(F.data.startswith("pick:"))
async def on_pick(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Не для вас", show_alert=True)
        return

    target_id = int(callback.data.split(":")[1])
    info = users.get(target_id)
    if not info:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    await state.update_data(target_id=target_id)
    await state.set_state(ReplyStates.waiting_text)

    await callback.message.answer(
        f"Введите текст ответа для {info['name']} (@{info.get('username') or '—'}):\n\n"
        f"/cancel — отменить"
    )
    await callback.answer()


# ——— Админ ввёл текст ответа ———
@dp.message(ReplyStates.waiting_text)
async def on_reply_text(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return

    if message.text and message.text == "/cancel":
        await state.clear()
        await message.answer("Отменено.")
        return

    data = await state.get_data()
    target_id = data.get("target_id")
    if not target_id:
        await state.clear()
        await message.answer("Цель не найдена, попробуйте /list снова.")
        return

    try:
        await bot.send_message(target_id, message.text)
        await message.answer("✅ Отправлено.")
    except Exception as e:
        await message.answer(f"❌ Ошибка отправки: {e}")

    await state.clear()


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())