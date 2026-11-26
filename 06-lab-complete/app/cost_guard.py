"""
Cost guard (tiêu chí 8) — Cộng dồn chi phí LLM vào Redis, vượt budget → HTTP 402.
"""
from datetime import datetime, timezone

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

# Giá USD / 1K tokens (tham khảo gpt-4o-mini)
PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006

_fallback_daily_cost: dict[str, float] = {}


def _today_key() -> str:
    return f"cost:daily:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"


def _effective_budget() -> float:
    return min(settings.daily_budget_usd, settings.monthly_budget_usd)


def _get_current_cost() -> float:
    key = _today_key()
    if r is not None:
        try:
            raw = r.get(key)
            return float(raw) if raw is not None else 0.0
        except Exception:
            pass
    return _fallback_daily_cost.get(key, 0.0)


def check_budget() -> None:
    """Gọi TRƯỚC khi gọi LLM. Hết budget → raise HTTPException(status_code=402)."""
    budget = _effective_budget()
    current_cost = _get_current_cost()
    if current_cost >= budget:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "Daily budget exceeded",
                "used_usd": round(current_cost, 6),
                "budget_usd": budget,
            },
        )


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi SAU khi gọi LLM. Cộng chi phí của request vào tổng, trả về chi phí request."""
    cost = (input_tokens / 1000.0) * PRICE_INPUT_PER_1K + (
        output_tokens / 1000.0
    ) * PRICE_OUTPUT_PER_1K
    key = _today_key()

    if r is not None:
        try:
            pipe = r.pipeline()
            pipe.incrbyfloat(key, cost)
            pipe.expire(key, 172800)  # 48h TTL
            pipe.execute()
            return cost
        except Exception:
            pass

    _fallback_daily_cost[key] = _fallback_daily_cost.get(key, 0.0) + cost
    return cost
