"""
CareerWave Model Registry Helper
Loads active model paths dynamically from models/model_registry.json.
"""

import json
import logging
from pathlib import Path

_logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
REGISTRY_PATH = BASE_DIR / "models" / "model_registry.json"


def get_active_model_path(model_key: str, fallback_path: Path) -> Path:
    """
    Resolve active model file path from model_registry.json for model_key.
    Falls back to fallback_path if registry or key is missing.
    """
    if not REGISTRY_PATH.exists():
        _logger.warning("[ModelRegistry] registry file missing at %s, using fallback", REGISTRY_PATH)
        return fallback_path

    try:
        with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
            registry = json.load(f)

        model_info = registry.get(model_key, {})
        active_ver = model_info.get("active_version")
        versions = model_info.get("versions", {})

        if active_ver and active_ver in versions:
            rel_path = versions[active_ver].get("path")
            if rel_path:
                resolved = BASE_DIR / rel_path
                if resolved.exists():
                    _logger.info("[ModelRegistry] Loaded active %s version %s from %s", model_key, active_ver, resolved)
                    return resolved

        _logger.warning("[ModelRegistry] Active version for %s not found in registry, using fallback", model_key)
    except Exception as e:
        _logger.error("[ModelRegistry] Error reading registry: %s, using fallback", e)

    return fallback_path
