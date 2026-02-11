import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Any


DATA_DIR = Path("data")
USERS_FILE = DATA_DIR / "users.json"

WEEKLY_QUOTA_FREE = 3  # 3 разбора в неделю (free)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def load_users() -> Dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not USERS_FILE.exists():
        USERS_FILE.write_text("{}", encoding="utf-8")

    raw = USERS_FILE.read_text(encoding="utf-8").strip()
    if not raw:
        return {}

    return json.loads(raw)


def save_users(users: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")


def get_user(users: Dict[str, Any], tg_id: int) -> Dict[str, Any]:
    key = str(tg_id)
    if key not in users:
        users[key] = {
            "plan": "free",
            "quota_left": WEEKLY_QUOTA_FREE,
            "quota_reset_at": (_utc_now() + timedelta(days=7)).isoformat(),

            # память пользователя (summary)
            "summary": "",
            "analyze_count": 0,
            "mem_updates": 0,
        }
        
        save_users(users)
    return users[key]


def ensure_quota(users: Dict[str, Any], tg_id: int) -> Dict[str, Any]:
    u = get_user(users, tg_id)
    u.setdefault("summary", "")
    u.setdefault("analyze_count", 0)
    u.setdefault("mem_updates", 0)


    try:
        reset_at = datetime.fromisoformat(u["quota_reset_at"])
        if reset_at.tzinfo is None:
            reset_at = reset_at.replace(tzinfo=timezone.utc)
    except Exception:
        reset_at = _utc_now()

    now = _utc_now()

    if now >= reset_at:
        u["quota_left"] = WEEKLY_QUOTA_FREE
        u["quota_reset_at"] = (now + timedelta(days=7)).isoformat()
        save_users(users)

    return u


def format_reset_time(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return "скоро"
