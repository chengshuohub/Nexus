"""First-run deployment wizard: choose SQLite or MySQL in the browser."""
import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = Path(os.environ.get("VPS_PANEL_CONFIG", PROJECT_ROOT / "data" / "panel-config.json"))


def load_config_into_env() -> bool:
    """Load saved wizard config into env (only keys not already set)."""
    if not CONFIG_PATH.exists():
        return False
    try:
        data = json.loads(CONFIG_PATH.read_text())
    except (OSError, ValueError):
        return False
    for key, value in (data.get("env") or {}).items():
        os.environ.setdefault(key, str(value))
    return True


def needs_deploy() -> bool:
    """Wizard is open only before any deployment choice was made."""
    if os.environ.get("VPS_PANEL_DB_PROVIDER"):
        return False
    return not CONFIG_PATH.exists()


def save_config(env: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps({"env": env}, ensure_ascii=False, indent=2))
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except OSError:
        pass
    for key, value in env.items():
        os.environ[key] = str(value)
