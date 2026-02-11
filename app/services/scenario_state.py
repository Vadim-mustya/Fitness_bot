# хранит, какой сценарий выбрал пользователь
user_scenario: dict[int, str] = {}


def set_scenario(tg_id: int, scenario_id: str):
    user_scenario[tg_id] = scenario_id


def get_scenario(tg_id: int) -> str | None:
    return user_scenario.get(tg_id)


def clear_scenario(tg_id: int):
    user_scenario.pop(tg_id, None)
