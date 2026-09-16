"""Declarative descriptor validation through the CUE language.

CUE (cuelang.org) expresses schemas and constraints as data, which makes the
descriptor contract readable and editable by governance members who do not
program, and reusable outside the platform (`cue vet` in a data product's own
CI). The platform treats CUE as an *optional second layer* on top of the
Pydantic contract: when the `cue` binary is not installed, validation is
skipped and the platform behaves exactly as before.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger("dmp.cue")

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "descriptor.cue"
_TIMEOUT_SECONDS = 15


@lru_cache
def cue_binary() -> str | None:
    """Absolute path of the `cue` binary, or ``None`` when unavailable."""
    path = shutil.which(settings.cue_bin)
    if path is None:
        logger.info("cue binary '%s' not found; declarative schema layer disabled", settings.cue_bin)
    return path


def cue_available() -> bool:
    return cue_binary() is not None


def _extract_messages(stderr: str) -> list[str]:
    """Keep the human messages, drop the `file:line:col` locator lines."""
    messages: list[str] = []
    for line in stderr.splitlines():
        if not line.strip():
            continue
        if line.startswith((" ", "\t")):  # locator lines are indented
            continue
        # a temp-file path in the message would only confuse the user
        cleaned = line.split(".json:")[-1] if ".json:" in line else line
        if cleaned not in messages:
            messages.append(cleaned.strip())
    return messages or ["descriptor does not satisfy the CUE schema"]


def validate_descriptor(document: dict) -> list[str] | None:
    """Validate a descriptor document against the CUE schema.

    Returns ``None`` when CUE is not available, an empty list when the
    document conforms, and a list of violation messages otherwise.
    """
    binary = cue_binary()
    if binary is None:
        return None

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
        json.dump(document, handle)
        data_path = handle.name
    try:
        result = subprocess.run(  # noqa: S603
            [binary, "vet", "-c", "-d", "#DataProduct", str(SCHEMA_PATH), data_path],
            capture_output=True,
            text=True,
            timeout=_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        logger.warning("cue vet timed out after %ss; treating descriptor as valid", _TIMEOUT_SECONDS)
        return None
    finally:
        Path(data_path).unlink(missing_ok=True)

    if result.returncode == 0:
        return []
    return _extract_messages(result.stderr)
