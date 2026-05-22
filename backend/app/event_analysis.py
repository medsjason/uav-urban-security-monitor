from __future__ import annotations

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from math import hypot
from typing import Any

import cv2
import numpy as np

from .config import settings
from .tracking import TrackResult, bbox_center, bbox_iou


@dataclass
class ObjectHistory:
    track_id: int
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]
    centroid: tuple[float, float]
    zone_name: str | None
    timestamp: float
    movement_direction: tuple[float, float] = (0.0, 0.0)
    speed: float = 0.0
    trajectory: deque[tuple[float, float]] = field(default_factory=lambda: deque(maxlen=80))
    zone_entry_at: dict[str, float] = field(default_factory=dict)
    zone_time: dict[str, float] = field(default_factory=dict)


@dataclass
class AlertCandidate:
    event_type: str
    alert_type: str
    severity: str
    message: str
    frame_number: int
    timestamp: float
    track_id: int | None = None
    class_name: str | None = None
    zone: str | None = None
    confidence: float | None = None
    analysis_text: str = ""
    recommended_action: str = ""
    rule_key: str | None = None

    def event_payload(self) -> dict[str, Any]:
        return {
            "event_type": self.event_type,
            "description": self.message,
            "severity": self.severity,
            "frame_number": self.frame_number,
            "timestamp": self.timestamp,
        }


class EventAnalyzer:
    def __init__(self):
        rule_config = settings.monitoring_rules or {}
        self.thresholds = rule_config.get("thresholds", {})
        self.zones = rule_config.get("zones", [])
        self.histories: dict[int, ObjectHistory] = {}
        self.condition_started: dict[tuple, float] = {}
        self.last_alert_at: dict[tuple, float] = {}

    def analyze(self, tracks: list[TrackResult], frame_number: int, timestamp: float) -> list[AlertCandidate]:
        self._update_histories(tracks, timestamp)
        candidates: list[AlertCandidate] = []
        candidates.extend(self._restricted_zone_intrusion(frame_number, timestamp))
        candidates.extend(self._wrong_way_vehicle(frame_number, timestamp))
        candidates.extend(self._illegal_parking(frame_number, timestamp))
        candidates.extend(self._traffic_congestion(tracks, frame_number, timestamp))
        candidates.extend(self._crowd_gathering(tracks, frame_number, timestamp))
        candidates.extend(self._loitering(frame_number, timestamp))
        candidates.extend(self._pedestrian_near_vehicle(tracks, frame_number, timestamp))
        candidates.extend(self._vehicle_in_pedestrian_zone(frame_number, timestamp))
        candidates.extend(self._motorcycle_on_sidewalk(frame_number, timestamp))
        candidates.extend(self._possible_accident(tracks, frame_number, timestamp))
        return [candidate for candidate in candidates if self._allowed_by_cooldown(candidate, timestamp)]

    def zone_counts(self, tracks: list[TrackResult]) -> dict[str, dict[str, int]]:
        counts: dict[str, Counter[str]] = defaultdict(Counter)
        for track in tracks:
            zone = self._zone_for_point(bbox_center(track.bbox))
            if zone:
                counts[zone["name"]][track.class_name] += 1
        return {zone: dict(counter) for zone, counter in counts.items()}

    def _update_histories(self, tracks: list[TrackResult], timestamp: float) -> None:
        active_ids = set()
        for track in tracks:
            active_ids.add(track.track_id)
            centroid = bbox_center(track.bbox)
            zone = self._zone_for_point(centroid)
            zone_name = zone["name"] if zone else None
            history = self.histories.get(track.track_id)
            if history is None:
                history = ObjectHistory(
                    track_id=track.track_id,
                    class_name=track.class_name,
                    confidence=track.confidence,
                    bbox=track.bbox,
                    centroid=centroid,
                    zone_name=zone_name,
                    timestamp=timestamp,
                )
                history.trajectory.append(centroid)
                if zone_name:
                    history.zone_entry_at[zone_name] = timestamp
                self.histories[track.track_id] = history
                continue

            elapsed = max(timestamp - history.timestamp, 1e-6)
            dx = centroid[0] - history.centroid[0]
            dy = centroid[1] - history.centroid[1]
            history.movement_direction = (dx, dy)
            history.speed = hypot(dx, dy) / elapsed
            history.class_name = track.class_name
            history.confidence = track.confidence
            history.bbox = track.bbox
            history.centroid = centroid
            history.timestamp = timestamp
            history.trajectory.append(centroid)
            if zone_name:
                history.zone_entry_at.setdefault(zone_name, timestamp)
                history.zone_time[zone_name] = timestamp - history.zone_entry_at[zone_name]
            history.zone_name = zone_name

        for track_id in list(self.histories):
            if track_id not in active_ids and timestamp - self.histories[track_id].timestamp > 30:
                self.histories.pop(track_id, None)

    def _restricted_zone_intrusion(self, frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        threshold = self._threshold("restricted_zone_seconds", 3.0)
        for history in self.histories.values():
            if history.class_name not in settings.person_classes:
                continue
            zone = self._zone_by_name(history.zone_name)
            if not zone or zone.get("type") != "restricted_zone":
                continue
            duration = history.zone_time.get(zone["name"], 0.0)
            if duration >= threshold:
                alerts.append(AlertCandidate(
                    event_type="restricted_zone_intrusion",
                    alert_type="SECURITY",
                    severity="HIGH",
                    message="Unauthorized pedestrian intrusion detected.",
                    frame_number=frame_number,
                    timestamp=timestamp,
                    track_id=history.track_id,
                    class_name=history.class_name,
                    zone=zone["name"],
                    confidence=history.confidence,
                    analysis_text=(
                        f"A {history.class_name} with Track ID {history.track_id} entered {zone['name']} "
                        f"and remained inside for {duration:.1f} seconds."
                    ),
                    recommended_action="Review the frame, verify the activity, and dispatch security if movement continues.",
                    rule_key=f"restricted:{history.track_id}:{zone['name']}",
                ))
        return alerts

    def _wrong_way_vehicle(self, frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        min_speed = self._threshold("wrong_way_min_speed", 1.5)
        for history in self.histories.values():
            if history.class_name not in settings.vehicle_classes or history.speed < min_speed:
                continue
            zone = self._zone_by_name(history.zone_name)
            if not zone or zone.get("type") != "vehicle_lane":
                continue
            allowed = zone.get("allowed_direction", [1, 0])
            dot = history.movement_direction[0] * float(allowed[0]) + history.movement_direction[1] * float(allowed[1])
            if dot < 0:
                alerts.append(AlertCandidate(
                    event_type="wrong_way_vehicle",
                    alert_type="TRAFFIC",
                    severity="HIGH",
                    message="Wrong-way vehicle movement detected.",
                    frame_number=frame_number,
                    timestamp=timestamp,
                    track_id=history.track_id,
                    class_name=history.class_name,
                    zone=zone["name"],
                    confidence=history.confidence,
                    analysis_text=f"{history.class_name} Track ID {history.track_id} moved opposite the allowed lane direction.",
                    recommended_action="Review vehicle direction and consider traffic-control intervention.",
                    rule_key=f"wrong_way:{history.track_id}:{zone['name']}",
                ))
        return alerts

    def _illegal_parking(self, frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        threshold = self._threshold("illegal_parking_seconds", 30.0)
        stationary_speed = self._threshold("stationary_speed", 2.0)
        for history in self.histories.values():
            if history.class_name not in settings.vehicle_classes:
                continue
            zone = self._zone_by_name(history.zone_name)
            if not zone or zone.get("type") != "no_parking_zone":
                continue
            duration = history.zone_time.get(zone["name"], 0.0)
            if duration >= threshold and history.speed <= stationary_speed:
                alerts.append(AlertCandidate(
                    event_type="illegal_parking",
                    alert_type="TRAFFIC",
                    severity="MEDIUM",
                    message="Suspicious stopped vehicle or illegal parking detected.",
                    frame_number=frame_number,
                    timestamp=timestamp,
                    track_id=history.track_id,
                    class_name=history.class_name,
                    zone=zone["name"],
                    confidence=history.confidence,
                    analysis_text=f"{history.class_name} Track ID {history.track_id} stayed nearly stationary in {zone['name']} for {duration:.1f} seconds.",
                    recommended_action="Review the stopped vehicle and consider dispatching traffic enforcement.",
                    rule_key=f"parking:{history.track_id}:{zone['name']}",
                ))
        return alerts

    def _traffic_congestion(self, tracks: list[TrackResult], frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        threshold = int(self._threshold("congestion_vehicle_threshold", 10))
        seconds = self._threshold("congestion_seconds", 8.0)
        for zone in self._zones_of_type("congestion_zone"):
            vehicles = [track for track in tracks if track.class_name in settings.vehicle_classes and self._point_in_zone(bbox_center(track.bbox), zone)]
            key = ("congestion", zone["name"])
            if len(vehicles) >= threshold:
                started = self.condition_started.setdefault(key, timestamp)
                if timestamp - started >= seconds:
                    alerts.append(AlertCandidate(
                        event_type="traffic_congestion",
                        alert_type="TRAFFIC",
                        severity="MEDIUM",
                        message="Heavy traffic congestion detected.",
                        frame_number=frame_number,
                        timestamp=timestamp,
                        zone=zone["name"],
                        analysis_text=f"{len(vehicles)} vehicles were detected inside {zone['name']} for more than {seconds:.0f} seconds.",
                        recommended_action="Monitor vehicle flow and consider rerouting or traffic-control intervention.",
                        rule_key=f"congestion:{zone['name']}",
                    ))
            else:
                self.condition_started.pop(key, None)
        return alerts

    def _crowd_gathering(self, tracks: list[TrackResult], frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        threshold = int(self._threshold("crowd_people_threshold", 15))
        seconds = self._threshold("crowd_seconds", 10.0)
        for zone in self.zones:
            people = [track for track in tracks if track.class_name in settings.person_classes and self._point_in_zone(bbox_center(track.bbox), zone)]
            key = ("crowd", zone["name"])
            if len(people) >= threshold:
                started = self.condition_started.setdefault(key, timestamp)
                if timestamp - started >= seconds:
                    alerts.append(AlertCandidate(
                        event_type="crowd_gathering",
                        alert_type="SECURITY",
                        severity="MEDIUM",
                        message="Large crowd gathering detected.",
                        frame_number=frame_number,
                        timestamp=timestamp,
                        zone=zone["name"],
                        analysis_text=f"{len(people)} people were detected in {zone['name']} for more than {seconds:.0f} seconds.",
                        recommended_action="Continue monitoring and prepare crowd-control response if density increases.",
                        rule_key=f"crowd:{zone['name']}",
                    ))
            else:
                self.condition_started.pop(key, None)
        return alerts

    def _loitering(self, frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        seconds = self._threshold("loitering_seconds", 120.0)
        max_displacement = self._threshold("loitering_max_displacement", 35.0)
        for history in self.histories.values():
            if history.class_name not in settings.person_classes or not history.zone_name:
                continue
            duration = history.zone_time.get(history.zone_name, 0.0)
            displacement = self._trajectory_displacement(history)
            if duration >= seconds and displacement <= max_displacement:
                alerts.append(AlertCandidate(
                    event_type="loitering",
                    alert_type="SECURITY",
                    severity="MEDIUM",
                    message="Possible loitering behaviour detected.",
                    frame_number=frame_number,
                    timestamp=timestamp,
                    track_id=history.track_id,
                    class_name=history.class_name,
                    zone=history.zone_name,
                    confidence=history.confidence,
                    analysis_text=f"Person Track ID {history.track_id} remained around {history.zone_name} for {duration:.1f} seconds with minimal movement.",
                    recommended_action="Continue monitoring before escalation unless the person enters a restricted area.",
                    rule_key=f"loiter:{history.track_id}:{history.zone_name}",
                ))
        return alerts

    def _pedestrian_near_vehicle(self, tracks: list[TrackResult], frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        distance_threshold = self._threshold("pedestrian_vehicle_distance", 55.0)
        moving_speed = self._threshold("moving_vehicle_speed", 3.0)
        people = [self.histories[track.track_id] for track in tracks if track.class_name in settings.person_classes and track.track_id in self.histories]
        vehicles = [self.histories[track.track_id] for track in tracks if track.class_name in settings.vehicle_classes and track.track_id in self.histories]
        for person in people:
            for vehicle in vehicles:
                if vehicle.speed < moving_speed:
                    continue
                distance = hypot(person.centroid[0] - vehicle.centroid[0], person.centroid[1] - vehicle.centroid[1])
                if distance <= distance_threshold:
                    alerts.append(AlertCandidate(
                        event_type="pedestrian_near_vehicle",
                        alert_type="SAFETY",
                        severity="HIGH",
                        message="Pedestrian too close to moving vehicle.",
                        frame_number=frame_number,
                        timestamp=timestamp,
                        track_id=person.track_id,
                        class_name=person.class_name,
                        zone=person.zone_name,
                        confidence=person.confidence,
                        analysis_text=f"Pedestrian Track ID {person.track_id} was {distance:.1f} pixels from moving {vehicle.class_name} Track ID {vehicle.track_id}.",
                        recommended_action="Review the scene and alert safety personnel if the distance remains unsafe.",
                        rule_key=f"near_vehicle:{person.track_id}:{vehicle.track_id}",
                    ))
        return alerts

    def _vehicle_in_pedestrian_zone(self, frame_number: int, timestamp: float) -> list[AlertCandidate]:
        return self._vehicle_zone_rule(
            zone_type="pedestrian_zone",
            event_type="vehicle_in_pedestrian_zone",
            alert_type="SAFETY",
            severity="HIGH",
            message="Vehicle detected in pedestrian-only area.",
            action="Review the incursion and intervene if the vehicle continues inside the pedestrian area.",
            frame_number=frame_number,
            timestamp=timestamp,
        )

    def _motorcycle_on_sidewalk(self, frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        target_classes = {"motor", "tricycle", "awning-tricycle"}
        for history in self.histories.values():
            zone = self._zone_by_name(history.zone_name)
            if history.class_name not in target_classes or not zone or zone.get("type") != "sidewalk_zone":
                continue
            alerts.append(AlertCandidate(
                event_type="motorcycle_on_sidewalk",
                alert_type="TRAFFIC",
                severity="MEDIUM",
                message="Motorcycle/tricycle detected on sidewalk.",
                frame_number=frame_number,
                timestamp=timestamp,
                track_id=history.track_id,
                class_name=history.class_name,
                zone=zone["name"],
                confidence=history.confidence,
                analysis_text=f"{history.class_name} Track ID {history.track_id} entered sidewalk zone {zone['name']}.",
                recommended_action="Monitor and consider enforcement if the vehicle continues on the sidewalk.",
                rule_key=f"sidewalk:{history.track_id}:{zone['name']}",
            ))
        return alerts

    def _vehicle_zone_rule(self, zone_type: str, event_type: str, alert_type: str, severity: str, message: str, action: str, frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        for history in self.histories.values():
            zone = self._zone_by_name(history.zone_name)
            if history.class_name not in settings.vehicle_classes or not zone or zone.get("type") != zone_type:
                continue
            alerts.append(AlertCandidate(
                event_type=event_type,
                alert_type=alert_type,
                severity=severity,
                message=message,
                frame_number=frame_number,
                timestamp=timestamp,
                track_id=history.track_id,
                class_name=history.class_name,
                zone=zone["name"],
                confidence=history.confidence,
                analysis_text=f"{history.class_name} Track ID {history.track_id} entered {zone['name']}.",
                recommended_action=action,
                rule_key=f"{event_type}:{history.track_id}:{zone['name']}",
            ))
        return alerts

    def _possible_accident(self, tracks: list[TrackResult], frame_number: int, timestamp: float) -> list[AlertCandidate]:
        alerts = []
        distance_threshold = self._threshold("accident_distance", 45.0)
        stop_seconds = self._threshold("accident_stop_seconds", 4.0)
        stationary_speed = self._threshold("stationary_speed", 2.0)
        vehicles = [self.histories[track.track_id] for track in tracks if track.class_name in settings.vehicle_classes and track.track_id in self.histories]
        for index, first in enumerate(vehicles):
            for second in vehicles[index + 1:]:
                close = hypot(first.centroid[0] - second.centroid[0], first.centroid[1] - second.centroid[1]) <= distance_threshold
                overlap = bbox_iou(first.bbox, second.bbox) >= settings.overlap_iou_threshold
                key = ("accident", min(first.track_id, second.track_id), max(first.track_id, second.track_id))
                if (close or overlap) and first.speed <= stationary_speed and second.speed <= stationary_speed:
                    started = self.condition_started.setdefault(key, timestamp)
                    if timestamp - started >= stop_seconds:
                        alerts.append(AlertCandidate(
                            event_type="possible_accident",
                            alert_type="EMERGENCY",
                            severity="CRITICAL",
                            message="Possible accident detected.",
                            frame_number=frame_number,
                            timestamp=timestamp,
                            track_id=first.track_id,
                            class_name=first.class_name,
                            zone=first.zone_name or second.zone_name,
                            confidence=max(first.confidence, second.confidence),
                            analysis_text=f"Vehicle tracks {first.track_id} and {second.track_id} came very close or overlapped and remained nearly stationary.",
                            recommended_action="Inspect the video immediately and dispatch emergency or traffic response if confirmed.",
                            rule_key=f"accident:{first.track_id}:{second.track_id}",
                        ))
                else:
                    self.condition_started.pop(key, None)
        return alerts

    def _allowed_by_cooldown(self, candidate: AlertCandidate, timestamp: float) -> bool:
        cooldown = self._threshold("alert_cooldown_seconds", 30.0)
        key = candidate.rule_key or (candidate.event_type, candidate.track_id, candidate.zone)
        last = self.last_alert_at.get(key)
        if last is not None and timestamp - last < cooldown:
            return False
        self.last_alert_at[key] = timestamp
        return True

    def _zone_by_name(self, name: str | None) -> dict | None:
        if not name:
            return None
        return next((zone for zone in self.zones if zone.get("name") == name), None)

    def _zones_of_type(self, zone_type: str) -> list[dict]:
        return [zone for zone in self.zones if zone.get("type") == zone_type]

    def _zone_for_point(self, point: tuple[float, float]) -> dict | None:
        for zone in self.zones:
            if self._point_in_zone(point, zone):
                return zone
        return None

    @staticmethod
    def _point_in_zone(point: tuple[float, float], zone: dict) -> bool:
        polygon = zone.get("points", [])
        if len(polygon) < 3:
            return False
        contour = np.array(polygon, dtype="float32")
        return cv2.pointPolygonTest(contour, (float(point[0]), float(point[1])), False) >= 0

    @staticmethod
    def _trajectory_displacement(history: ObjectHistory) -> float:
        if len(history.trajectory) < 2:
            return 0.0
        first = history.trajectory[0]
        last = history.trajectory[-1]
        return hypot(last[0] - first[0], last[1] - first[1])

    def _threshold(self, name: str, default: float) -> float:
        try:
            return float(self.thresholds.get(name, default))
        except (TypeError, ValueError):
            return default
