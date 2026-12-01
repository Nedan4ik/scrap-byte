from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import Any
import yaml


class ConfigManager:
    _instance: ConfigManager | None = None

    DEFAULT_CONFIG: dict[str, dict[str, Any]] = {
        "sound": {
            "enabled": True,
            "volume": 1.0,
        },
        "display": {
            "fullscreen": False,
        },
        "gameplay": {
            "speed_multiplier": 1,
        },
    }

    def __init__(self, path: str | Path | None = None):
        if path is None:
            self.path = Path(__file__).resolve().parent.parent.parent / "config.yml"
        else:
            self.path = Path(path)
        self.data: dict[str, dict[str, Any]] = deepcopy(self.DEFAULT_CONFIG)
        self.load()

    @classmethod
    def get_instance(cls) -> ConfigManager:
        if cls._instance is None:
            cls._instance = ConfigManager()
        return cls._instance

    def load(self) -> dict[str, dict[str, Any]]:
        self.data = deepcopy(self.DEFAULT_CONFIG)
        if not self.path.exists():
            self.save()
            return self.data

        try:
            with self.path.open("r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f) or {}
            if isinstance(loaded, dict):
                for section, defaults in self.DEFAULT_CONFIG.items():
                    sec_data = loaded.get(section)
                    if isinstance(sec_data, dict):
                        for k, v in sec_data.items():
                            self.data[section][k] = v
        except Exception:
            pass
        return self.data

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("w", encoding="utf-8") as f:
                yaml.safe_dump(self.data, f, allow_unicode=True, sort_keys=False)
        except Exception:
            pass

    def get(self, section: str, key: str, default: Any = None) -> Any:
        return self.data.get(section, {}).get(key, default)

    def set(self, section: str, key: str, value: Any, auto_save: bool = True):
        if section not in self.data or not isinstance(self.data[section], dict):
            self.data[section] = {}
        self.data[section][key] = value
        if auto_save:
            self.save()
