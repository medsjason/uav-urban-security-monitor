from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class VideoRead(BaseModel):
    id: int
    filename: str
    upload_time: datetime
    status: str

    model_config = ConfigDict(from_attributes=True)


class DetectionRead(BaseModel):
    id: int
    video_id: int
    frame_number: int
    timestamp: float
    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float

    model_config = ConfigDict(from_attributes=True)


class TrackRead(BaseModel):
    id: int
    detection_id: int
    track_id: int
    class_name: str
    frame_number: int
    timestamp: float

    model_config = ConfigDict(from_attributes=True)


class EventRead(BaseModel):
    id: int
    video_id: int
    event_type: str
    description: str
    severity: str
    frame_number: int
    timestamp: float

    model_config = ConfigDict(from_attributes=True)


class AlertRead(BaseModel):
    id: int
    event_id: int | None = None
    alert_type: str
    severity: str
    message: str
    created_at: datetime
    acknowledged: bool
    track_id: int | None = None
    class_name: str | None = None
    zone: str | None = None
    confidence: float | None = None
    snapshot_path: str | None = None
    analysis_text: str | None = None
    recommended_action: str | None = None
    status: str = "active"
    rule_key: str | None = None

    model_config = ConfigDict(from_attributes=True)


class UploadResponse(BaseModel):
    video: VideoRead
    upload_path: str


class ProcessResponse(BaseModel):
    video_id: int
    filename: str
    status: str
    frames_processed: int
    fps: float
    detections: int
    tracks: int
    events: int
    alerts: int
    model_used: str
    tracker_used: str
    allowed_classes: list[str]
    class_counts: dict[str, int] = Field(default_factory=dict)
    output_url: str | None = None
    output_media_type: str | None = None
    event_counts: dict[str, int] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class ProcessingProgress(BaseModel):
    video_id: int
    status: str
    current_frame: int = 0
    total_frames: int = 0
    percent: float = 0.0
    message: str


class DashboardSummary(BaseModel):
    total_detections: int
    people_count: int
    vehicle_count: int
    class_counts: dict[str, int] = Field(default_factory=dict)
    active_alerts: int
    recent_events: list[EventRead]
    alerts_by_severity: dict[str, int] = Field(default_factory=dict)
    alerts_by_type: dict[str, int] = Field(default_factory=dict)
    latest_alerts: list[AlertRead] = Field(default_factory=list)


class AnalyticsSummary(BaseModel):
    total_detections: int
    active_tracked_objects: int
    total_alerts: int
    active_alerts: int
    alerts_by_severity: dict[str, int] = Field(default_factory=dict)
    alerts_by_type: dict[str, int] = Field(default_factory=dict)
    object_counts: dict[str, int] = Field(default_factory=dict)


class ZoneAnalytics(BaseModel):
    zone_counts: dict[str, dict[str, int]] = Field(default_factory=dict)
    configured_zones: list[dict] = Field(default_factory=list)


class LivePlaceholderResponse(BaseModel):
    status: str
    message: str
    source: str
