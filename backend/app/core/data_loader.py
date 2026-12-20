"""JSON dataset loader with caching for reviewed educational and scenario data."""

import json
from functools import lru_cache
from typing import Any
from app.config import get_settings
from app.core.exceptions import ResourceNotFoundError


@lru_cache(maxsize=32)
def load_json_dataset(filename: str) -> Any:
    """Load and cache a JSON file from app/data/."""
    path = get_settings().DATA_DIR / filename
    if not path.exists():
        raise ResourceNotFoundError(f"Dataset file not found: {filename}")
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def clear_dataset_cache() -> None:
    """Clear the cached JSON datasets (useful for tests)."""
    load_json_dataset.cache_clear()
