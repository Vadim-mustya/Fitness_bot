import asyncio
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.exceptions import TelegramBadRequest

from app.config.test_loader import TEST_CFG
from app.ui.keyboards import fitness_question_keyboard, main_menu, custom_answer_keyboard
from app.services.ai_provider import generate_analysis

from app.services.test_engine import (
    has_test_state,
    get_state,
    current_q_index,
    go_back,
    set_awaiting_custom,
    submit_custom_answer,
    select_single,
    is_finished,
    build_answers_payload,
    clear_test,
)

router = Router()


def _send_question_text(q_index: int) -> str:
    total = len(TEST_CFG["questions"])
    q = TEST_CFG["questions"][q_index]
    return f"Вопрос {q_index+1}/{total}:\n{q['text']}"


async def _safe_callback_answer(callback: CallbackQuery):
    # если query протух — просто игнорируем
    try:
        await callback.answer()
    except TelegramBadRequest:
        pass


async def _safe_edit(message: Message, text: str, reply_markup=None):
    # если пытаемся отредактировать тем же самым — игнорируем
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return
        raise


# =======================
# НАЗАД
# =======================
@router.callback_query(F.data == "ptest:back")
async def ptest_back(callback: CallbackQuery):
    await _safe_callback_answer(callback)
    tg_id = callback.from_user.id

    if not has_test_state(tg_id):
        await _safe_edit(
            callback.message,
            "Тест сбросился. Нажми «Узнать свой профиль» ещё раз 🙂",
            reply_markup=main_menu(),
        )
        return

    q_index = go_back(tg_id)
    st = get_state(tg_id)

    # если мы "ждём свой вариант" — показываем просьбу снова (в этом же сообщении)
    if st.get("awaiting_custom") and st.get("awaiting_q_index") == q_index:
        await _safe_edit(
            callback.message,
            "✍ Напиши свой вариант ответа одним сообщением:",
            reply_markup=custom_answer_keyboard(),
        )
        return

    await _safe_edit(
        callback.message,
        _send_question_text(q_index),
        reply_markup=fitness_question_keyboard(q_index),
    )


# =======================
# ОТВЕТ КНОПКОЙ
# =======================
@router.callback_query(F.data.startswith("ptest:ans:"))
async def ptest_answer(callback: CallbackQuery):
    await _safe_callback_answer(callback)
    tg_id = callback.from_user.id

    if not has_test_state(tg_id):
        await _safe_edit(
            callback.message,
            "Тест сбросился. Нажми «Узнать свой профиль» ещё раз 🙂",
            reply_markup=main_menu(),
        )
        return

    parts = callback.data.split(":")
    q_index = int(parts[2])
    opt_id = parts[3]

    q = TEST_CFG["questions"][q_index]
    opt = next((o for o in q["options"] if o["id"] == opt_id), None)
    if not opt:
        return

    # === СВОЙ ВАРИАНТ ===
    if opt_id == "custom":
        set_awaiting_custom(tg_id, q_index)
        # Важно: просто просим текст, НЕ отправляем новые вопросы сейчас
        await callback.message.answer(
            "✍ Напиши свой вариант ответа одним сообщением (следующим сообщением в чат):",
            reply_markup=custom_answer_keyboard(),
        )
        return

    # === ОБЫЧНЫЙ ВАРИАНТ ===
    select_single(tg_id, q_index, opt["text"])

    if is_finished(tg_id):
        await callback.message.answer("Анализирую твой профиль…")
        await callback.message.answer("Формирую персональный план на 7 дней…")
        asyncio.create_task(_finish_profile_test_task(callback.message, tg_id))
        return

    nq = current_q_index(tg_id)
    await _safe_edit(
        callback.message,
        _send_question_text(nq),
        reply_markup=fitness_question_keyboard(nq),
    )


# =======================
# ТЕКСТ ДЛЯ "СВОЙ ВАРИАНТ"
# ВАЖНО: это НЕ общий @router.message()
# он срабатывает ТОЛЬКО когда awaiting_custom=True
# =======================
@router.message(F.text)
async def ptest_custom_answer_message(message: Message):
    tg_id = message.from_user.id
    if not has_test_state(tg_id):
        return

    st = get_state(tg_id)
    if not st.get("awaiting_custom"):
        return  # это критично — не перехватываем обычные сообщения

    text = (message.text or "").strip()
    if not text:
        await message.answer("Напиши текстом 🙂")
        return

    submit_custom_answer(tg_id, text)

    if is_finished(tg_id):
        await message.answer("Анализирую твой профиль…")
        await message.answer("Формирую персональный план на 7 дней…")
        asyncio.create_task(_finish_profile_test_task(message, tg_id))
        return

    nq = current_q_index(tg_id)
    # Отправляем следующий вопрос новым сообщением (как тебе удобнее)
    await message.answer(
        _send_question_text(nq),
        reply_markup=fitness_question_keyboard(nq),
    )


# =======================
# ФИНИШ (пока заглушка промпта)
# =======================
async def _finish_profile_test_task(message: Message, tg_id: int):
    answers_payload = build_answers_payload(tg_id)

    system_prompt = (
        "Ты — фитнес-помощник. "
        "Сформируй структурированный отчёт по ответам пользователя: профиль, барьеры, рекомендации на 7 дней. "
        "В конце — мягкий переход в PRO.\n\n"
        "Формат ответа: Markdown с заголовками и списками."
    )
    user_text = f"Ответы пользователя:\n{answers_payload}"

    try:
        report = await generate_analysis(
            kind="fitness_profile_test",
            user_text=user_text,
            context=system_prompt,
        )
    except Exception as e:
        report = f"Не удалось получить отчёт от AI. Попробуй ещё раз позже.\n\n(Тех. причина: {e})"

    await message.answer(report, parse_mode="Markdown", reply_markup=main_menu())
    clear_test(tg_id)

