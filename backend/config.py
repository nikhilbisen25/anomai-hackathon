"""Local configuration loading.

Reads a .env file into os.environ at import time so local runs pick up the
Gemini credentials without exporting them by hand. Deliberately dependency-free
-- python-dotenv is not worth a requirements entry for twenty lines.

Deployed environments do NOT use this: Cloud Run injects env vars directly and
secrets come from Secret Manager. Values already present in the environment
always win, so this can never override a real deployment.
"""

import logging
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"


def load_dotenv(path: Path = ENV_FILE) -> int:
    """Load KEY=VALUE lines. Returns how many variables were set.

    Existing environment variables are never overwritten.
    """
    if not path.exists():
        return 0

    loaded = 0
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if not key or key in os.environ:
                continue
            os.environ[key] = value
            loaded += 1
    except OSError:
        return loaded
    return loaded


LOADED_COUNT = load_dotenv()


def configure_logging() -> None:
    """Give the app's own loggers a handler.

    Nothing configured logging before, so every log.info and log.warning in
    backend/* was discarded -- including the warnings that say why a Gemini call
    fell back. Uvicorn configures only its own loggers, not ours.
    """
    level = os.environ.get("LOG_LEVEL", "INFO").strip().upper()
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=getattr(logging, level, logging.INFO),
            format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
            datefmt="%H:%M:%S",
        )
    logging.getLogger("anomai").setLevel(getattr(logging, level, logging.INFO))


configure_logging()
