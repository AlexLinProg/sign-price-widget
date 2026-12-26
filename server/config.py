import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_env_file(path):
    """Простой разбор .env: KEY=value, # комментарии. Без python-dotenv, чтобы не тянуть зависимости."""
    values = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip("\"'")
    except FileNotFoundError:
        pass
    return values


def load_config(env_file=ROOT / ".env"):
    # переменные окружения важнее файла, удобно для docker и systemd
    env = {**read_env_file(env_file), **os.environ}
    leads = Path(env.get("LEADS_FILE") or "leads.jsonl")
    if not leads.is_absolute():
        leads = ROOT / leads
    return {
        "host": env.get("HOST") or "127.0.0.1",
        "port": int(env.get("PORT") or 8000),
        "leads_file": leads,
        "tg_token": env.get("TG_TOKEN") or "",
        "tg_chat_id": env.get("TG_CHAT_ID") or "",
        "trust_proxy": (env.get("TRUST_PROXY") or "").lower() in ("1", "yes", "true"),
        "allowed_origins": [o.strip().rstrip("/") for o in (env.get("ALLOWED_ORIGINS") or "").split(",") if o.strip()],
    }
