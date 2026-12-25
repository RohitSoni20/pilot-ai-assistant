from collections import deque
from threading import Lock

_lock = Lock()
_events = deque(maxlen=2000)


def record(*, retrieval_score: float = 0.0, abstained: bool = False, guardrail: bool = False, input_tokens: int = 0) -> None:
    with _lock:
        _events.append({
            "retrieval_score": float(retrieval_score),
            "abstained": bool(abstained),
            "guardrail": bool(guardrail),
            "input_tokens": int(input_tokens),
        })


def snapshot() -> dict:
    with _lock:
        events = list(_events)
    count = len(events)
    return {
        "window": count,
        "mean_retrieval_score": round(sum(x["retrieval_score"] for x in events) / count, 4) if count else 0.0,
        "abstention_rate": round(sum(x["abstained"] for x in events) / count, 4) if count else 0.0,
        "guardrail_rate": round(sum(x["guardrail"] for x in events) / count, 4) if count else 0.0,
        "mean_input_tokens": round(sum(x["input_tokens"] for x in events) / count, 2) if count else 0.0,
    }
