from typing import Dict, Any

MAX_SUMMARY_CHARS = 900  # жёсткий лимит, чтобы не росло


def clamp_summary(text: str) -> str:
    text = (text or "").strip()
    if len(text) > MAX_SUMMARY_CHARS:
        return text[:MAX_SUMMARY_CHARS] + "…"
    return text


def should_update_memory(user: Dict[str, Any]) -> bool:
    """
    Обновляем память не каждый раз, а раз в 3 разбора.
    Так дешевле и стабильнее.
    """
    count = int(user.get("analyze_count", 0))
    return (count > 0) and (count % 3 == 0)
