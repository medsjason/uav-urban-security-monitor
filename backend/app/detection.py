from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import cv2
from ultralytics import YOLO

from .config import settings


@dataclass
class DetectionResult:
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]


class YoloDetector:
    def __init__(self, model_path: str, fallback_model_name: str, confidence_threshold: float):
        self.requested_model_path = model_path
        self.confidence_threshold = confidence_threshold
        try:
            self.model = YOLO(model_path)
            self.model_source = model_path
        except Exception:
            self.model = YOLO(fallback_model_name)
            self.model_source = fallback_model_name

        name_map = self.model.names
        self.allowed_class_ids = [
            class_id for class_id, name in name_map.items() if str(name) in settings.allowed_classes
        ]
        self.class_filter_enabled = bool(self.allowed_class_ids)

    def detect(self, frame) -> list[DetectionResult]:
        results = self.model.predict(
            source=frame,
            conf=self.confidence_threshold,
            verbose=False,
            classes=self.allowed_class_ids or None,
        )
        detections: list[DetectionResult] = []
        if not results:
            return detections
        boxes = results[0].boxes
        if boxes is None:
            return detections
        for box in boxes:
            cls_id = int(box.cls.item())
            class_name = str(self.model.names.get(cls_id, cls_id))
            if self.class_filter_enabled and class_name not in settings.allowed_classes:
                continue
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
            detections.append(
                DetectionResult(
                    class_name=class_name,
                    confidence=float(box.conf.item()),
                    bbox=(x1, y1, x2, y2),
                )
            )
        return detections

    @staticmethod
    def draw(frame, detections: list[DetectionResult]) -> None:
        for det in detections:
            x1, y1, x2, y2 = map(int, det.bbox)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 220, 0), 2)
            label = f"{det.class_name} {det.confidence:.2f}"
            cv2.putText(frame, label, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 0), 2)

    @staticmethod
    def draw_tracks(frame, tracks) -> None:
        for track in tracks:
            x1, y1, x2, y2 = map(int, track.bbox)
            color = (
                (37 * track.track_id) % 210 + 30,
                (83 * track.track_id) % 210 + 30,
                (131 * track.track_id) % 210 + 30,
            )
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label = f"ID {track.track_id} {track.class_name} {track.confidence:.2f}"
            (text_width, text_height), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 2)
            label_y = max(text_height + 8, y1)
            cv2.rectangle(frame, (x1, label_y - text_height - 8), (x1 + text_width + 8, label_y + 4), color, -1)
            cv2.putText(
                frame,
                label,
                (x1 + 4, label_y - 3),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (255, 255, 255),
                2,
            )


@lru_cache(maxsize=1)
def get_detector() -> YoloDetector:
    return YoloDetector(str(settings.model_path), settings.fallback_model_name, settings.confidence_threshold)
