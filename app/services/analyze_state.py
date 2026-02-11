# хранит пользователей, от которых мы ждём текст ситуации
waiting_for_analyze = set()


def start_waiting(tg_id: int) -> None:
    waiting_for_analyze.add(tg_id)


def is_waiting(tg_id: int) -> bool:
    return tg_id in waiting_for_analyze


def stop_waiting(tg_id: int) -> None:
    waiting_for_analyze.discard(tg_id)
