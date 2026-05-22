from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
DEFAULT_RULE_CONFIG_PATH = BACKEND_DIR / "config" / "monitoring_rules.json"


def _load_restricted_zones() -> list[dict]:
    raw = os.getenv("RESTRICTED_ZONES_JSON", "")
    if not raw.strip():
        return [
            {
                "name": "default_zone",
                "points": [[50, 50], [450, 50], [450, 350], [50, 350]],
            }
        ]
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _default_rule_config() -> dict:
    return {
        "thresholds": {
            "restricted_zone_seconds": 3.0,
            "wrong_way_min_speed": 1.5,
            "illegal_parking_seconds": 30.0,
            "stationary_speed": 2.0,
            "congestion_vehicle_threshold": 10,
            "congestion_seconds": 8.0,
            "crowd_people_threshold": 15,
            "crowd_seconds": 10.0,
            "loitering_seconds": 120.0,
            "loitering_max_displacement": 35.0,
            "pedestrian_vehicle_distance": 55.0,
            "moving_vehicle_speed": 3.0,
            "accident_distance": 45.0,
            "accident_stop_seconds": 4.0,
            "alert_cooldown_seconds": 30.0,
        },
        "zones": [
            {"name": "restricted_zone", "type": "restricted_zone", "points": [[50, 50], [450, 50], [450, 350], [50, 350]]}
        ],
    }


def _load_rule_config() -> dict:
    config_path = Path(os.getenv("MONITORING_RULES_PATH", str(DEFAULT_RULE_CONFIG_PATH)))
    try:
        if config_path.exists():
            return json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    return _default_rule_config()


@dataclass
class Settings:
    app_name: str = "Urban Security Monitoring API"
    api_prefix: str = "/api"
    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BACKEND_DIR / 'urban_security_monitoring.db').as_posix()}",
    )
    uploads_dir: Path = BACKEND_DIR / "uploads"
    outputs_dir: Path = BACKEND_DIR / "outputs"
    model_dir: Path = BACKEND_DIR / "models"
    model_path: Path = Path(os.getenv("MODEL_PATH", str(BACKEND_DIR / "models" / "best.pt")))
    fallback_model_name: str = os.getenv("FALLBACK_MODEL_NAME", str(BACKEND_DIR / "models" / "yolov8n.pt"))
    allowed_classes: tuple[str, ...] = (
        "pedestrian",
        "people",
        "bicycle",
        "car",
        "van",
        "truck",
        "tricycle",
        "awning-tricycle",
        "bus",
        "motor",
    )
    person_classes: tuple[str, ...] = ("pedestrian", "people")
    vehicle_classes: tuple[str, ...] = (
        "bicycle",
        "car",
        "van",
        "truck",
        "tricycle",
        "awning-tricycle",
        "bus",
        "motor",
    )
    crowd_threshold: int = int(os.getenv("CROWD_THRESHOLD", "15"))
    congestion_threshold: int = int(os.getenv("CONGESTION_THRESHOLD", "20"))
    congestion_frame_window: int = int(os.getenv("CONGESTION_FRAME_WINDOW", "12"))
    stopped_vehicle_frames: int = int(os.getenv("STOPPED_VEHICLE_FRAMES", "15"))
    sudden_stop_distance: float = float(os.getenv("SUDDEN_STOP_DISTANCE", "8.0"))
    overlap_iou_threshold: float = float(os.getenv("OVERLAP_IOU_THRESHOLD", "0.35"))
    confidence_threshold: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.25"))
    live_placeholder_source: str = os.getenv("LIVE_PLACEHOLDER_SOURCE", "camera://0")
    restricted_zones: list[dict] = field(default_factory=_load_restricted_zones)
    monitoring_rules_path: Path = Path(os.getenv("MONITORING_RULES_PATH", str(DEFAULT_RULE_CONFIG_PATH)))
    monitoring_rules: dict = field(default_factory=_load_rule_config)


settings = Settings()
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
settings.outputs_dir.mkdir(parents=True, exist_ok=True)
settings.model_dir.mkdir(parents=True, exist_ok=True)
