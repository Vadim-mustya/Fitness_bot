from typing import Dict, Any, List
from app.config.test_loader import TEST_CFG

# Состояние теста в памяти процесса (MVP)
_user_state: Dict[int, Dict[str, Any]] = {}


def start_test_for_user(tg_id: int) -> None:
    _user_state[tg_id] = {
        "q_index": 0,
        "answers": {},               # q_index -> str | List[str]
        "awaiting_custom": False,
        "awaiting_q_index": None,
        "chat_id": None,
        "msg_id": None,              # сообщение, которое мы редактируем (с вопросами)
    }


def set_test_message_ref(tg_id: int, chat_id: int, msg_id: int) -> None:
    if tg_id not in _user_state:
        start_test_for_user(tg_id)
    _user_state[tg_id]["chat_id"] = chat_id
    _user_state[tg_id]["msg_id"] = msg_id


def get_test_message_ref(tg_id: int) -> tuple[int | None, int | None]:
    st = _user_state.get(tg_id)
    if not st:
        return None, None
    return st.get("chat_id"), st.get("msg_id")


def has_test_state(tg_id: int) -> bool:
    return tg_id in _user_state


def get_state(tg_id: int) -> Dict[str, Any]:
    return _user_state[tg_id]


def clear_test(tg_id: int) -> None:
    _user_state.pop(tg_id, None)


def questions_count() -> int:
    return len(TEST_CFG["questions"])


def is_finished(tg_id: int) -> bool:
    return get_state(tg_id)["q_index"] >= questions_count()


def current_q_index(tg_id: int) -> int:
    return get_state(tg_id)["q_index"]


def go_back(tg_id: int) -> int:
    st = get_state(tg_id)
    st["awaiting_custom"] = False
    st["awaiting_q_index"] = None
    st["q_index"] = max(0, st["q_index"] - 1)
    return st["q_index"]


def set_awaiting_custom(tg_id: int, q_index: int) -> None:
    st = get_state(tg_id)
    st["awaiting_custom"] = True
    st["awaiting_q_index"] = q_index


def submit_custom_answer(tg_id: int, text: str) -> int:
    st = get_state(tg_id)
    q_index = st.get("awaiting_q_index")
    if q_index is None:
        raise ValueError("Нет вопроса, для которого ожидается свой вариант")

    st["answers"][q_index] = text.strip()
    st["awaiting_custom"] = False
    st["awaiting_q_index"] = None
    st["q_index"] = q_index + 1
    return st["q_index"]


def select_single(tg_id: int, q_index: int, option_text: str) -> int:
    st = get_state(tg_id)
    st["answers"][q_index] = option_text
    st["q_index"] = q_index + 1
    return st["q_index"]


# (Оставляю эти функции, даже если multi сейчас не используется — не мешают)
def toggle_multi(tg_id: int, q_index: int, option_text: str, max_select: int) -> List[str]:
    st = get_state(tg_id)
    cur = st["answers"].get(q_index)

    if cur is None:
        cur_list: List[str] = []
    elif isinstance(cur, list):
        cur_list = cur
    else:
        cur_list = [str(cur)]

    if option_text in cur_list:
        cur_list.remove(option_text)
    else:
        if len(cur_list) >= max_select:
            return cur_list
        cur_list.append(option_text)

    st["answers"][q_index] = cur_list
    return cur_list


def can_next_multi(tg_id: int, q_index: int) -> bool:
    st = get_state(tg_id)
    cur = st["answers"].get(q_index)
    return isinstance(cur, list) and len(cur) >= 1


def next_from_multi(tg_id: int, q_index: int) -> int:
    st = get_state(tg_id)
    st["q_index"] = q_index + 1
    return st["q_index"]


def build_answers_payload(tg_id: int) -> List[Dict[str, Any]]:
    st = get_state(tg_id)
    payload = []
    for i, q in enumerate(TEST_CFG["questions"]):
        payload.append({
            "question": q["text"],
            "answer": st["answers"].get(i, None),
        })
    return payload
