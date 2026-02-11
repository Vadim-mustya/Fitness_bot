from aiogram import Router
from aiogram.types import CallbackQuery, Message

from app.config.test_loader import TEST_CFG
from app.ui.keyboards import fitness_question_keyboard, main_menu, custom_answer_keyboard
from app.services.test_engine import (
    has_test_state,
    get_state,
    current_q_index,
    go_back,
    set_awaiting_custom,
    submit_custom_answer,
    select_single,
    toggle_multi,
    can_next_multi,
    next_from_multi,
    is_finished,
    build_answers_payload,
    clear_test,
)

from app.services.ai_provider import generate_analysis

router = Router()


def _send_question_text(q_index: int) -> str:
    total = len(TEST_CFG["questions"])
    q = TEST_CFG["questions"][q_index]
    return f"Вопрос {q_index+1}/{total}:\n{q['text']}"


@router.callback_query(lambda c: c.data == "ptest:back")
async def ptest_back(callback: CallbackQuery):
    await callback.answer()
    tg_id = callback.from_user.id

    if not has_test_state(tg_id):
        await callback.message.answer("Тест сбросился. Нажми «Узнать свой профиль» ещё раз 🙂", reply_markup=main_menu())
        return

    q_index = go_back(tg_id)
    st = get_state(tg_id)

    q = TEST_CFG["questions"][q_index]
    q_type = q.get("type", "single")

    if st.get("awaiting_custom") and st.get("awaiting_q_index") == q_index:
        await callback.message.answer(
            "Напиши свой вариант ответа одним сообщением:",
            reply_markup=custom_answer_keyboard(),
        )
        return

    selected_multi = []
    if q_type == "multi":
        cur = st["answers"].get(q_index)
        if isinstance(cur, list):
            selected_multi = cur

    await callback.message.answer(
        _send_question_text(q_index),
        reply_markup=fitness_question_keyboard(q_index, selected_multi=selected_multi),
    )


@router.callback_query(lambda c: c.data and c.data.startswith("ptest:next:"))
async def ptest_next(callback: CallbackQuery):
    await callback.answer()
    tg_id = callback.from_user.id

    if not has_test_state(tg_id):
        await callback.message.answer("Тест сбросился. Нажми «Узнать свой профиль» ещё раз 🙂", reply_markup=main_menu())
        return

    parts = callback.data.split(":")
    q_index = int(parts[2])

    q = TEST_CFG["questions"][q_index]
    if q.get("type", "single") != "multi":
        return

    if not can_next_multi(tg_id, q_index):
        await callback.message.answer("Выбери хотя бы один вариант 🙂", reply_markup=fitness_question_keyboard(q_index))
        return

    next_from_multi(tg_id, q_index)

    if is_finished(tg_id):
        await _finish_profile_test(callback.message, tg_id)
        return

    nq = current_q_index(tg_id)
    st = get_state(tg_id)

    selected_multi = []
    q2 = TEST_CFG["questions"][nq]
    if q2.get("type") == "multi":
        cur = st["answers"].get(nq)
        if isinstance(cur, list):
            selected_multi = cur

    await callback.message.answer(
        _send_question_text(nq),
        reply_markup=fitness_question_keyboard(nq, selected_multi=selected_multi),
    )


@router.callback_query(lambda c: c.data and c.data.startswith("ptest:ans:"))
async def ptest_answer(callback: CallbackQuery):
    await callback.answer()
    tg_id = callback.from_user.id

    if not has_test_state(tg_id):
        await callback.message.answer("Тест сбросился. Нажми «Узнать свой профиль» ещё раз 🙂", reply_markup=main_menu())
        return

    parts = callback.data.split(":")
    q_index = int(parts[2])
    opt_id = parts[3]

    q = TEST_CFG["questions"][q_index]
    q_type = q.get("type", "single")
    max_select = int(q.get("max_select", 1))

    # Найдём текст варианта
    opt = None
    for o in q["options"]:
        if o["id"] == opt_id:
            opt = o
            break
    if not opt:
        await callback.message.answer("Не понял ответ. Попробуй ещё раз.", reply_markup=fitness_question_keyboard(q_index))
        return

    # Свой вариант -> ждём сообщение
    if opt_id == "custom":
        set_awaiting_custom(tg_id, q_index)
        await callback.message.answer(
            "Напиши свой вариант ответа одним сообщением:",
            reply_markup=custom_answer_keyboard(),
        )
        return

    # Multi: toggle + остаёмся на том же вопросе
    if q_type == "multi":
        selected = toggle_multi(tg_id, q_index, opt["text"], max_select=max_select)
        await callback.message.answer(
            _send_question_text(q_index) + f"\n\nВыбрано: {len(selected)}/{max_select}",
            reply_markup=fitness_question_keyboard(q_index, selected_multi=selected),
        )
        return

    # Single: записали и идём дальше
    select_single(tg_id, q_index, opt["text"])

    if is_finished(tg_id):
        await _finish_profile_test(callback.message, tg_id)
        return

    nq = current_q_index(tg_id)
    st = get_state(tg_id)

    selected_multi = []
    q2 = TEST_CFG["questions"][nq]
    if q2.get("type") == "multi":
        cur = st["answers"].get(nq)
        if isinstance(cur, list):
            selected_multi = cur

    await callback.message.answer(
        _send_question_text(nq),
        reply_markup=fitness_question_keyboard(nq, selected_multi=selected_multi),
    )


@router.message()
async def ptest_custom_answer_message(message: Message):
    tg_id = message.from_user.id
    if not has_test_state(tg_id):
        return

    st = get_state(tg_id)
    if not st.get("awaiting_custom"):
        return

    text = (message.text or "").strip()
    if not text:
        await message.answer("Напиши текстом 🙂", reply_markup=custom_answer_keyboard())
        return

    submit_custom_answer(tg_id, text)

    if is_finished(tg_id):
        await _finish_profile_test(message, tg_id)
        return

    nq = current_q_index(tg_id)
    st2 = get_state(tg_id)

    selected_multi = []
    q2 = TEST_CFG["questions"][nq]
    if q2.get("type") == "multi":
        cur = st2["answers"].get(nq)
        if isinstance(cur, list):
            selected_multi = cur

    await message.answer(
        _send_question_text(nq),
        reply_markup=fitness_question_keyboard(nq, selected_multi=selected_multi),
    )


async def _finish_profile_test(message: Message, tg_id: int):
    await message.answer("Анализирую твой профиль…")
    await message.answer("Формирую персональный план на 7 дней…")

    answers_payload = build_answers_payload(tg_id)

    # ВАЖНО: системный промпт ты пришлёшь позже — я оставил заглушку.
    system_prompt = (
        "Ты — фитнес-помощник. "
        "Сформируй структурированный отчёт по ответам пользователя: профиль, барьеры, рекомендации на 7 дней. "
        "В конце — мягкий переход в PRO.\n\n"
        "Формат ответа: Markdown с заголовками и списками."
    )

    user_text = f"Ответы пользователя:\n{answers_payload}"

    try:
        report = await generate_analysis(kind="fitness_profile_test", user_text=user_text, context=system_prompt)
    except Exception:
        report = "Не удалось получить отчёт от AI. Попробуй ещё раз позже."

    await message.answer(report, parse_mode="Markdown", reply_markup=main_menu())
    clear_test(tg_id)
