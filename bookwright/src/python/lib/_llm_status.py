#!/usr/bin/env python3
"""Non-secret LLM configuration summary for CLIs and the web UI."""

from __future__ import annotations

import os


def status(providers: dict, key_data: dict, settings: dict, key_path: str) -> dict:
    """Provider routing and whether a key file exists; never reads key values."""
    blocks = key_data.get("providers") or {}
    flat_keys = key_data.get("keys") or {}
    configured = sorted(
        name for name, block in blocks.items() if isinstance(block, dict) and block.get("api_key")
    )
    configured += sorted(
        name for name, value in flat_keys.items() if value and name not in configured
    )
    return {
        "key_source": key_path if os.path.exists(key_path) else "",
        "default_provider": providers.get("default_provider"),
        "providers": sorted(providers.get("providers") or {}),
        "routing": providers.get("routing") or {},
        "scenarios": sorted(settings.get("scenarios") or {}),
        "keys_configured": configured,
    }
