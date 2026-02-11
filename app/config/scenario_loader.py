import yaml
from typing import Dict, Any


def load_scenarios() -> Dict[str, Any]:
    path = "config/scenarios.yaml"
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not data or "scenarios" not in data:
        raise ValueError("Файл scenarios.yaml пуст или некорректен")

    scenarios = data["scenarios"]

    # минимальная проверка структуры
    for sid, cfg in scenarios.items():
        if "title" not in cfg:
            raise ValueError(f"Scenario '{sid}' missing 'title'")
        if "system_prompt" not in cfg:
            raise ValueError(f"Scenario '{sid}' missing 'system_prompt'")

    return scenarios



SCENARIOS = load_scenarios()
