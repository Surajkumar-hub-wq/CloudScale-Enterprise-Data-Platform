"""Configuration: all secrets are environment driven."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def database_url() -> str:
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise RuntimeError("DATABASE_URL is required; copy .env.example to .env")
    return value


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def input_dir() -> Path:
    return Path(os.getenv("CLOUDSCALE_DATA_DIR", str(project_root() / "data" / "incoming")))
