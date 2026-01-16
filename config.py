# config.py
import os
from dotenv import load_dotenv

load_dotenv()

QWEN_API_KEY = os.getenv("QWEN_API_KEY")
if not QWEN_API_KEY:
    raise ValueError("❌ Переменная QWEN_API_KEY не задана в .env")

try:
    MAX_WORKERS = int(os.getenv("MAX_WORKERS", "2"))
    DELAY_SEC = float(os.getenv("DELAY_SEC", "2.0"))
except ValueError as e:
    raise ValueError("❌ Некорректные значения MAX_WORKERS или DELAY_SEC") from e

assert MAX_WORKERS >= 1, "MAX_WORKERS должен быть >= 1"
assert DELAY_SEC >= 0.5, "DELAY_SEC должен быть >= 0.5 сек (рекомендуется 2+)"