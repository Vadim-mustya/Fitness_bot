from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from app.config.test_loader import TEST_CFG
from app.config.scenario_loader import SCENARIOS


def main_menu() -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton(text="🧬 Узнать свой профиль", callback_data="menu:test")],
        [InlineKeyboardButton(text="🧩 Разобрать ситуацию", callback_data="menu:analyze")],
        [InlineKeyboardButton(text="🌡 Как я сейчас", callback_data="menu:state")],
        [InlineKeyboardButton(text="👤 Профиль / Лимиты", callback_data="menu:profile")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def fitness_question_keyboard(
    q_index: int,
    selected_multi: list[str] | None = None,
    show_next: bool = False,
) -> InlineKeyboardMarkup:
    q = TEST_CFG["questions"][q_index]
    q_type = q.get("type", "single")
    max_select = int(q.get("max_select", 1))

    selected_multi = selected_multi or []

    buttons: list[list[InlineKeyboardButton]] = []

    for opt in q["options"]:
        text = opt["text"]

        # Для мультивыбора показываем "чек"
        if q_type == "multi" and opt["id"] != "custom":
            is_on = text in selected_multi
            text = ("✅ " if is_on else "☑️ ") + text

        buttons.append([
            InlineKeyboardButton(
                text=text,
                callback_data=f"ptest:ans:{q_index}:{opt['id']}",
            )
        ])

    # Для multi добавляем кнопку "Далее"
    if q_type == "multi":
        buttons.append([
            InlineKeyboardButton(
                text="➡️ Далее",
                callback_data=f"ptest:next:{q_index}",
            )
        ])

    nav_row = []
    if q_index > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️ Назад", callback_data="ptest:back"))
    nav_row.append(InlineKeyboardButton(text="⬅️ В меню", callback_data="menu:home"))
    buttons.append(nav_row)

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def custom_answer_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data="ptest:back"),
            InlineKeyboardButton(text="⬅️ В меню", callback_data="menu:home"),
        ]
    ])


def scenario_menu():
    buttons = []
    for scenario_id, cfg in SCENARIOS.items():
        buttons.append([
            InlineKeyboardButton(
                text=cfg["title"],
                callback_data=f"scenario:{scenario_id}",
            )
        ])
    buttons.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
