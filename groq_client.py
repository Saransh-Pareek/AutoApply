#!/usr/bin/env python3
"""
groq_client.py — Groq client with automatic key rotation.
Uses GROQ_API_KEY (primary) and GROQ_API_KEY_2 (secondary, optional).
When the primary key hits its daily 100k token limit, it silently switches
to the secondary key — effectively doubling your daily quota to 200k.
"""

import os
import time
from groq import Groq, RateLimitError, APIStatusError


class GroqPool:
    """
    Wraps two Groq API keys. On rate limit / quota error, rotates to the
    next key and retries once. Raises if both keys are exhausted.
    """

    def __init__(self):
        keys = [
            os.environ.get("GROQ_API_KEY",   ""),
            os.environ.get("GROQ_API_KEY_2",  ""),
            os.environ.get("GROQ_API_KEY_3",  ""),
        ]
        self._keys = [k for k in keys if k]
        if not self._keys:
            raise RuntimeError(
                "No Groq API key found.\n"
                "Run Setup_AutoApply.command on your Desktop to set them up."
            )

        self._clients = [Groq(api_key=k) for k in self._keys]
        self._current = 0
        n = len(self._clients)
        print(f"  Groq pool: {n} key{'s' if n > 1 else ''} loaded — up to {n * 100}k tokens/day")

    @property
    def client(self) -> Groq:
        return self._clients[self._current]

    def _rotate(self) -> bool:
        """Move to the next key. Returns True if one is available."""
        if self._current + 1 >= len(self._clients):
            return False  # all keys exhausted
        self._current += 1
        print(f"\n  ↻ Groq key {self._current} rate-limited — switching to key {self._current + 1}...")
        return True

    def chat_completions_create(self, **kwargs) -> object:
        """
        Drop-in for client.chat.completions.create(**kwargs).
        Retries once with the secondary key on 429 / rate limit.
        """
        for attempt in range(len(self._clients)):
            try:
                return self._clients[self._current].chat.completions.create(**kwargs)
            except (RateLimitError, APIStatusError) as e:
                status = getattr(e, "status_code", None)
                # 429 = rate limit, 413 = daily limit exceeded
                if status in (429, 413) or "rate_limit" in str(e).lower() or "quota" in str(e).lower():
                    if self._rotate():
                        time.sleep(2)  # brief pause before retry
                        continue
                raise  # not a quota error, or both keys exhausted
        raise RuntimeError("All Groq API keys have hit their daily limit. Try again tomorrow.")


# Singleton — both fit_scorer and docx_tailor share the same pool instance
_pool: GroqPool | None = None


def get_pool() -> GroqPool:
    global _pool
    if _pool is None:
        _pool = GroqPool()
    return _pool
