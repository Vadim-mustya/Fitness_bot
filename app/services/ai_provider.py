import os
from typing import Dict, Any, Optional

from openai import OpenAI
from app.config.scenario_loader import SCENARIOS


def _get_client() -> OpenAI:
    api_key = os.getenv("PROXYAPI_KEY")
    base_url = os.getenv("PROXYAPI_BASE_URL", "https://api.proxyapi.ru/openai/v1")

    if not api_key:
        raise ValueError("PROXYAPI_KEY не найден в .env")

    # ProxyAPI — OpenAI-совместимый endpoint
    return OpenAI(api_key=api_key, base_url=base_url)


def _system_prompt(kind: str) -> str:
    cfg = SCENARIOS.get(kind)

    if not cfg:
        # Технический fallback — не продуктовый
        return (
            "Отвечай ясно, структурировано и по делу. "
            "Если информации недостаточно — задай уточняющие вопросы."
        )

    prompt = cfg.get("system_prompt", "").strip()

    # Если сценарий есть, но prompt пустой — тоже fallback
    if not prompt:
        return (
            "Отвечай ясно, структурировано и по делу. "
            "Если информации недостаточно — задай уточняющие вопросы."
        )

    return prompt



def _clamp_text(text: str, max_chars: int = 2500) -> str:
    text = (text or "").strip()
    if len(text) > max_chars:
        return text[:max_chars] + "…"
    return text


async def generate_analysis(kind: str, user_text: str, context: Dict[str, Any]) -> str:
    """
    ЕДИНАЯ точка подключения LLM для всего бота.
    kind: scenario_id (например: relations_situation / psychotype / ideal_partner)
    context: позже сюда добавим summary/профиль/результаты тестов
    """
    model = os.getenv("LLM_MODEL", "gpt-5.2-chat-latest")
    max_tokens = int(os.getenv("LLM_MAX_TOKENS", "900"))
    temperature = float(os.getenv("LLM_TEMPERATURE", "0.7"))

    user_text = _clamp_text(user_text, 2500)

    # Если позже добавим память — будем подмешивать её сюда.
    user_summary = (context.get("summary") or "").strip()
    system_text = _system_prompt(kind)
    if user_summary:
        system_text = f"Контекст о пользователе (краткая память):\n{user_summary}\n\nИнструкция сценария:\n{system_text}"
    
    system_text = system_text.strip() + "\n\nОграничение: ответ строго до 1000 символов, без вступлений и воды. Если не хватает места — дай только самое важное."

    messages = [
        {"role": "system", "content": system_text},
        {"role": "user", "content": user_text},
    ]


    try:
        client = _get_client()

        # Важно: метод синхронный, но нам ок — MVP.
        # Если захотим “правильный async”, перейдём на AsyncOpenAI.
        req = {
            "model": model,
            "messages": messages,
        }

        # Для GPT-5.x: max_tokens часто не поддерживается → используем max_completion_tokens
        # и убираем temperature, чтобы не ловить 400
        if model.startswith("gpt-5"):
            req["max_completion_tokens"] = max_tokens
        else:
            req["max_tokens"] = max_tokens
            req["temperature"] = temperature

        resp = client.chat.completions.create(**req)

        msg = resp.choices[0].message
        answer = (msg.content or "").strip()

        # Диагностика: если вдруг пусто — посмотрим, что пришло
# Если вдруг пусто — логируем и пробуем fallback
        if not answer:
            try:
                dump = msg.model_dump()
            except Exception:
                dump = {"content": msg.content, "tool_calls": getattr(msg, "tool_calls", None)}
            print("[LLM EMPTY MESSAGE DUMP]", dump)

            tool_calls = getattr(msg, "tool_calls", None)
            if tool_calls:
                return "⚠️ Модель вернула служебный ответ (tool_calls) без текста. Попробуй ещё раз."

            # Fallback (только когда пусто)
            fallback_model = os.getenv("LLM_FALLBACK_MODEL", "gpt-5.1-chat-latest")
            try:
                req2 = dict(req)
                req2["model"] = fallback_model

                if fallback_model.startswith("gpt-5"):
                    req2["max_completion_tokens"] = max_tokens
                    req2.pop("max_tokens", None)
                    req2.pop("temperature", None)
                else:
                    req2.pop("max_completion_tokens", None)
                    req2["max_tokens"] = max_tokens
                    req2["temperature"] = temperature

                resp2 = client.chat.completions.create(**req2)
                msg2 = resp2.choices[0].message
                answer2 = (msg2.content or "").strip()

                if answer2:
                    print(f"[LLM FALLBACK OK] model={fallback_model} out_chars={len(answer2)}")
                    return answer2

                print("[LLM FALLBACK EMPTY] fallback returned empty content")
            except Exception as e2:
                print("[LLM FALLBACK ERROR]", repr(e2))

            return "⚠️ Пустой ответ от модели. Попробуй ещё раз."
        print(f"[LLM] model={model} in_chars={len(user_text)} out_chars={len(answer)}")
        return answer


    except Exception as e:
        print("[LLM ERROR]", repr(e))
        return (
            "⚠️ Сейчас не получилось сделать разбор через AI.\n"
            "Попробуй ещё раз через минуту.\n\n"
            f"Тех.деталь: {type(e).__name__}\n"
            f"{str(e)[:300]}"
        )
    
async def update_user_memory(current_summary: str, last_user_text: str, last_bot_answer: str) -> str:
    """
    Просим модель обновить краткую память пользователя.
    Возвращаем НОВЫЙ summary (короткий).
    """
    last_user_text = (last_user_text or "").strip()
    last_bot_answer = (last_bot_answer or "").strip()
    current_summary = (current_summary or "").strip()

    # Очень короткий prompt: экономим и управляем форматом
    mem_prompt = (
        "Ты обновляешь краткую память о пользователе для персонализации будущих ответов.\n"
        "Требования:\n"
        "- 4–6 предложений максимум\n"
        "- без диагнозов, без чувствительных данных\n"
        "- только устойчивые предпочтения/паттерны/цели/триггеры\n"
        "- без цитат\n"
        "- русский язык\n"
        "Если добавить нечего — верни текущую память без изменений.\n"
    )

    messages = [
        {"role": "system", "content": mem_prompt},
        {"role": "user", "content": f"Текущая память:\n{current_summary or '(пусто)'}"},
        {"role": "user", "content": f"Новое сообщение пользователя:\n{last_user_text}"},
        {"role": "user", "content": f"Ответ бота пользователю:\n{last_bot_answer}"},
        {"role": "user", "content": "Верни обновлённую память одним блоком текста."},
    ]

    try:
        client = _get_client()
        model = os.getenv("LLM_MODEL", "gpt-5.2-chat-latest")

        req = {"model": model, "messages": messages}

        # для gpt-5.* используем max_completion_tokens
        req["max_completion_tokens"] = 220

        resp = client.chat.completions.create(**req)
        text = (resp.choices[0].message.content or "").strip()
        return text

    except Exception:
        # если память не обновилась — не ломаем основной сценарий
        return current_summary
