from __future__ import annotations

from dataclasses import dataclass
from itertools import count
from math import hypot
from collections import Counter, defaultdict

from .detection import DetectionResult


@dataclass
class TrackResult:
    track_id: int
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]


def bbox_center(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) / 2, (y1 + y2) / 2)


def bbox_iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union else 0.0


class SimpleIoUTracker:
    def __init__(self, max_distance: float = 120.0, min_iou: float = 0.05, max_age: int = 12):
        self.max_distance = max_distance
        self.min_iou = min_iou
        self.max_age = max_age
        self.next_id = count(1)
        self.active_tracks: dict[int, dict] = {}
        self.class_votes: dict[int, Counter[str]] = defaultdict(Counter)
        self.tracker_name = "stable_iou_tracker"

    def update(self, detections: list[DetectionResult], frame=None) -> list[TrackResult]:
        assigned: set[int] = set()
        results: list[TrackResult] = []

        for det in detections:
            best_track_id = None
            best_score = -1.0
            det_center = bbox_center(det.bbox)
            for track_id, track in self.active_tracks.items():
                if track_id in assigned:
                    continue
                center = bbox_center(track["bbox"])
                distance = hypot(det_center[0] - center[0], det_center[1] - center[1])
                iou = bbox_iou(track["bbox"], det.bbox)
                score = iou - (distance / max(self.max_distance, 1.0))
                if distance <= self.max_distance and iou >= self.min_iou and score > best_score:
                    best_track_id = track_id
                    best_score = score
            if best_track_id is None:
                best_track_id = next(self.next_id)
            self.class_votes[best_track_id][det.class_name] += 1
            stable_class = self.class_votes[best_track_id].most_common(1)[0][0]
            self.active_tracks[best_track_id] = {"bbox": det.bbox, "class_name": stable_class, "age": 0}
            assigned.add(best_track_id)
            results.append(
                TrackResult(
                    track_id=best_track_id,
                    class_name=stable_class,
                    confidence=det.confidence,
                    bbox=det.bbox,
                )
            )

        next_active: dict[int, dict] = {
            track.track_id: {"bbox": track.bbox, "class_name": track.class_name, "age": 0} for track in results
        }
        for track_id, track in self.active_tracks.items():
            if track_id in next_active:
                continue
            age = int(track.get("age", 0)) + 1
            if age <= self.max_age:
                next_active[track_id] = {**track, "age": age}
            else:
                self.class_votes.pop(track_id, None)
        self.active_tracks = next_active
        return results


class DeepSortTrackerWrapper:
    def __init__(self):
        from deep_sort_realtime.deepsort_tracker import DeepSort

        self.tracker = DeepSort(max_age=45, n_init=1, max_iou_distance=0.9)
        self.fallback_tracker = SimpleIoUTracker()
        self.class_votes: dict[int, Counter[str]] = defaultdict(Counter)
        self.tracker_name = "deepsort"

    def update(self, detections: list[DetectionResult], frame=None) -> list[TrackResult]:
        if frame is None:
            return self.fallback_tracker.update(detections, frame=frame)
        ds_inputs = []
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            ds_inputs.append(([x1, y1, x2 - x1, y2 - y1], det.confidence, det.class_name))
        try:
            tracks = self.tracker.update_tracks(ds_inputs, frame=frame)
        except Exception:
            return self.fallback_tracker.update(detections, frame=frame)
        raw_tracks: list[TrackResult] = []
        for track in tracks:
            if not track.is_confirmed():
                continue
            ltrb = track.to_ltrb()
            track_id = int(track.track_id)
            detected_class = str(track.det_class or "unknown")
            if detected_class != "unknown":
                self.class_votes[track_id][detected_class] += 1
            stable_class = self.class_votes[track_id].most_common(1)[0][0] if self.class_votes[track_id] else detected_class
            raw_tracks.append(
                TrackResult(
                    track_id=track_id,
                    class_name=stable_class,
                    confidence=float(getattr(track, "det_conf", 0.0) or 0.0),
                    bbox=(float(ltrb[0]), float(ltrb[1]), float(ltrb[2]), float(ltrb[3])),
                )
            )
        matched = _match_tracks_to_detections(detections, raw_tracks)
        if len(matched) == len(detections):
            return matched

        # DeepSORT can briefly skip tracks during initialization/re-identification.
        # Fill unmatched detections with the IoU tracker so every drawn box still has an ID.
        fallback = self.fallback_tracker.update(detections, frame=frame)
        return _merge_unmatched_tracks(detections, matched, fallback)


def _match_tracks_to_detections(detections: list[DetectionResult], tracks: list[TrackResult]) -> list[TrackResult]:
    matched: list[TrackResult] = []
    used_track_ids: set[int] = set()
    for det in detections:
        best_track = None
        best_iou = 0.0
        for track in tracks:
            if track.track_id in used_track_ids:
                continue
            overlap = bbox_iou(det.bbox, track.bbox)
            if overlap > best_iou:
                best_track = track
                best_iou = overlap
        if best_track is not None:
            used_track_ids.add(best_track.track_id)
            if best_track.class_name == "unknown":
                best_track = TrackResult(
                    track_id=best_track.track_id,
                    class_name=det.class_name,
                    confidence=det.confidence,
                    bbox=best_track.bbox,
                )
            matched.append(best_track)
    return matched


def _merge_unmatched_tracks(
    detections: list[DetectionResult],
    matched: list[TrackResult],
    fallback: list[TrackResult],
) -> list[TrackResult]:
    merged: list[TrackResult] = []
    used_track_ids = {track.track_id for track in matched}
    for index, det in enumerate(detections):
        best_match = None
        best_iou = 0.0
        for track in matched:
            if track.track_id in used_track_ids and track in merged:
                continue
            overlap = bbox_iou(det.bbox, track.bbox)
            if overlap > best_iou:
                best_match = track
                best_iou = overlap
        if best_match is not None and best_iou >= 0.05:
            merged.append(best_match)
        elif index < len(fallback):
            merged.append(fallback[index])
    return merged


def create_tracker(prefer_deepsort: bool = True):
    if not prefer_deepsort:
        return SimpleIoUTracker()
    try:
        return DeepSortTrackerWrapper()
    except Exception:
        return SimpleIoUTracker()
