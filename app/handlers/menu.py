from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from app.ui.keyboards import main_menu, fitness_question_keyboard
from app.config.test_loader import TEST_CFG
from app.services.test_engine import start_test_for_user

from app.storage.users_store import (
    load_users,
    save_users,
    ensure_quota,
    format_reset_time,
    WEEKLY_QUOTA_FREE,
)

router = Router()


@router.message(Command("start"))
async def start_handler(message: Message):
    await message.answer(
        "Привет 👋\n\n"
        "Я — Tact.\n"
        "Спокойное зеркало для размышлений.\n\n"
        "Выбери, с чего хочешь начать:",
        reply_markup=main_menu(),
    )

@router.message(Command("ping"))
async def ping_handler(message: Message):
    await message.answer("✅ Я на связи и работаю.")



@router.callback_query(lambda c: c.data == "menu:home")
async def home_handler(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer("Главное меню:", reply_markup=main_menu())


@router.callback_query(lambda c: c.data and c.data.startswith("menu:"))
async def menu_click_handler(callback: CallbackQuery):
    await callback.answer()
    data = callback.data

    if data == "menu:test":
        start_test_for_user(callback.from_user.id)

        q0 = TEST_CFG["questions"][0]["text"]
        await callback.message.answer(
            f"🧬 {TEST_CFG.get('title', 'Профиль')}\n\n"
            f"Вопрос 1/{len(TEST_CFG['questions'])}:\n{q0}",
            reply_markup=fitness_question_keyboard(0),
        )
    

    elif data == "menu:profile":
        users = load_users()
        u = ensure_quota(users, callback.from_user.id)

        await callback.message.answer(
            "👤 Профиль\n\n"
            f"Тариф: {u['plan']}\n"
            f"Разборов осталось на неделю: {u['quota_left']} из {WEEKLY_QUOTA_FREE}\n"
            f"Лимит обновится: {format_reset_time(u['quota_reset_at'])}\n\n"
            "Пока подписок нет — это MVP.",
            reply_markup=main_menu(),
        )

        summary = (u.get("summary") or "").strip()
        if not summary:
            summary = "Пока пусто (появится после нескольких разборов)."

        await callback.message.answer(
            
            f"\nПамять:\n{summary}\n"
            f"Обновлений памяти: {u.get('mem_updates', 0)}",
            
        )
        


    elif data == "menu:analyze":
        from app.ui.keyboards import scenario_menu

        await callback.message.answer(
            "Выбери формат разбора:",
            reply_markup=scenario_menu(),
        )
   

    elif data == "menu:state":
        await callback.message.answer("🌡 Чек-ин скоро будет. Сейчас сфокусируемся на разборе.", reply_markup=main_menu())


from app.services.analyze_state import is_waiting, stop_waiting


@router.message()
async def analyze_text_handler(message: Message):
    tg_id = message.from_user.id

    if not is_waiting(tg_id):
        return  # обычное сообщение — игнорируем

    stop_waiting(tg_id)

    users = load_users()
    u = ensure_quota(users, tg_id)

    if u["quota_left"] <= 0:
        await message.answer(
            "⛔ Пока ты писал(а), лимит закончился.\n"
            "Попробуй позже.",
            reply_markup=main_menu(),
        )
        return

    # списываем разбор
    u["quota_left"] -= 1
    save_users(users)

    user_text = message.text.strip()

    # ---- ЗАГЛУШКА АНАЛИЗА (ПОТОМ ЗАМЕНИМ НА GPT) ----
    from app.services.ai_provider import generate_analysis

    context = {}  # позже добавим профиль/итоги тестов
    from app.services.scenario_state import get_scenario, clear_scenario

    scenario_id = get_scenario(tg_id) or "relations_situation"

    response = await generate_analysis(
        kind=scenario_id,
        user_text=user_text,
        context={}
    )

    clear_scenario(tg_id)

    from app.services.memory import should_update_memory, clamp_summary
    from app.services.ai_provider import update_user_memory

    # увеличиваем счётчик разборов
    u["analyze_count"] = int(u.get("analyze_count", 0)) + 1

    # обновляем память раз в 3 разбора
    if should_update_memory(u):
        new_summary = await update_user_memory(
            current_summary=u.get("summary", ""),
            last_user_text=user_text,
            last_bot_answer=response,
        )
        u["summary"] = clamp_summary(new_summary)
        u["mem_updates"] = int(u.get("mem_updates", 0)) + 1

    save_users(users)
    

    await message.answer(
        f"🧠 Разбор ситуации\n\n"
        f"{response}\n\n"
        f"Списан 1 разбор. Осталось: {u['quota_left']} из {WEEKLY_QUOTA_FREE}",
        reply_markup=main_menu(),
    )

from app.services.scenario_state import set_scenario


@router.callback_query(lambda c: c.data and c.data.startswith("scenario:"))
async def scenario_select_handler(callback: CallbackQuery):
    await callback.answer()

    scenario_id = callback.data.split(":")[1]
    set_scenario(callback.from_user.id, scenario_id)

    from app.services.analyze_state import start_waiting

    start_waiting(callback.from_user.id)

    await callback.message.answer(
        "Отлично.\n\n"
        "Теперь опиши ситуацию или ответь так, как чувствуешь.\n"
        "Я прочитаю и сделаю разбор.",
    )
