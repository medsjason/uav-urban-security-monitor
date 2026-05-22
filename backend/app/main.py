from __future__ import annotations

import shutil
from pathlib import Path
from threading import Lock

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas
from .config import settings
from .database import get_db, init_db

app = FastAPI(title=settings.app_name)
app.mount("/outputs", StaticFiles(directory=settings.outputs_dir), name="outputs")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

processor = None
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
progress_lock = Lock()
processing_progress: dict[int, dict] = {}


def get_processor():
    global processor
    if processor is None:
        from .video_processor import VideoProcessor

        processor = VideoProcessor()
    return processor


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/")
def root():
    return {
        "message": "Urban security monitoring backend is running.",
        "model_path": str(settings.model_path),
        "fallback_model": settings.fallback_model_name,
    }

def _safe_stem(filename: str) -> str:
    return "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in Path(filename).stem) or "upload"


def _next_upload_name(stem: str, suffix: str) -> Path:
    return settings.uploads_dir / f"{stem}_{len(list(settings.uploads_dir.glob('*'))) + 1}{suffix}"


def _media_source_kind(media_path: Path) -> str:
    if media_path.is_dir():
        return "frame_batch"
    if media_path.suffix.lower() in IMAGE_EXTENSIONS:
        return "image"
    return "video"


def _output_for_video(video: models.Video) -> tuple[str | None, str | None]:
    source_kind = _media_source_kind(Path(video.filename))
    output_media_type = "image" if source_kind == "image" else "video"
    suffix = ".jpg" if output_media_type == "image" else ".mp4"
    output_path = settings.outputs_dir / f"annotated_media_{video.id}{suffix}"
    if not output_path.exists():
        return None, output_media_type
    return f"/outputs/{output_path.name}", output_media_type


def _count_source_frames(video: models.Video) -> int:
    media_path = Path(video.filename)
    if media_path.is_dir():
        return len([path for path in media_path.iterdir() if path.suffix.lower() in IMAGE_EXTENSIONS])
    if media_path.suffix.lower() in IMAGE_EXTENSIONS:
        return 1
    max_frame = 0
    return max_frame


def _set_progress(video_id: int, status: str, current_frame: int, total_frames: int, message: str) -> None:
    percent = (current_frame / total_frames * 100.0) if total_frames else 0.0
    with progress_lock:
        processing_progress[video_id] = {
            "video_id": video_id,
            "status": status,
            "current_frame": current_frame,
            "total_frames": total_frames,
            "percent": round(min(percent, 100.0), 1),
            "message": message,
        }


def _get_progress(video: models.Video) -> dict:
    with progress_lock:
        progress = processing_progress.get(video.id)
    if progress:
        return progress
    total_frames = _count_source_frames(video)
    current_frame = total_frames if video.status == "processed" else 0
    message = "Processing complete." if video.status == "processed" else f"Media is {video.status}."
    percent = 100.0 if video.status == "processed" else 0.0
    return {
        "video_id": video.id,
        "status": video.status,
        "current_frame": current_frame,
        "total_frames": total_frames,
        "percent": percent,
        "message": message,
    }


def _stored_process_response(video: models.Video, db: Session) -> schemas.ProcessResponse:
    raw_detection_count = db.scalar(select(func.count()).select_from(models.Detection).where(models.Detection.video_id == video.id)) or 0
    class_counts = _unique_object_class_counts(db, video.id)
    unique_object_count = sum(class_counts.values())
    event_count = db.scalar(select(func.count()).select_from(models.Event).where(models.Event.video_id == video.id)) or 0
    alert_count = db.scalar(
        select(func.count()).select_from(models.Alert).join(models.Event).where(models.Event.video_id == video.id)
    ) or 0
    event_counts = {
        event_type: count
        for event_type, count in db.execute(
            select(models.Event.event_type, func.count())
            .where(models.Event.video_id == video.id)
            .group_by(models.Event.event_type)
        ).all()
    }
    output_url, output_media_type = _output_for_video(video)
    model_used = str(settings.model_path if settings.model_path.exists() else Path(settings.fallback_model_name))
    source_kind = _media_source_kind(Path(video.filename))
    return schemas.ProcessResponse(
        video_id=video.id,
        filename=video.filename,
        status=video.status,
        frames_processed=_count_source_frames(video),
        fps=4.0 if source_kind == "frame_batch" else 1.0 if source_kind == "image" else 0.0,
        detections=unique_object_count,
        tracks=unique_object_count,
        events=event_count,
        alerts=alert_count,
        model_used=model_used,
        tracker_used="stored result",
        allowed_classes=list(settings.allowed_classes),
        class_counts=class_counts,
        output_url=output_url,
        output_media_type=output_media_type,
        event_counts=event_counts,
        notes=[
            "Loaded from stored processing result.",
            f"Displayed counts are unique tracked objects; raw per-frame detections stored internally: {raw_detection_count}.",
        ],
    )


def _unique_object_class_counts(db: Session, video_id: int | None = None) -> dict[str, int]:
    statement = select(models.Detection.video_id, models.Track.track_id, models.Track.class_name).join(models.Detection)
    if video_id is not None:
        statement = statement.where(models.Detection.video_id == video_id)
    rows = db.execute(statement).all()
    track_class_votes: dict[tuple[int, int], dict[str, int]] = {}
    for row_video_id, track_id, class_name in rows:
        key = (int(row_video_id), int(track_id))
        votes = track_class_votes.setdefault(key, {})
        votes[class_name] = votes.get(class_name, 0) + 1
    counts: dict[str, int] = {}
    for votes in track_class_votes.values():
        class_name = max(votes.items(), key=lambda item: item[1])[0]
        counts[class_name] = counts.get(class_name, 0) + 1
    return counts


@app.post(f"{settings.api_prefix}/videos/upload", response_model=schemas.UploadResponse)
def upload_video(file: UploadFile = File(...), db: Session = Depends(get_db)):
    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    target = _next_upload_name(_safe_stem(file.filename or "media"), suffix)
    with target.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    video = models.Video(filename=str(target), status="uploaded")
    db.add(video)
    db.commit()
    db.refresh(video)
    return schemas.UploadResponse(video=video, upload_path=str(target))


@app.post(f"{settings.api_prefix}/media/upload", response_model=schemas.UploadResponse)
def upload_media(files: list[UploadFile] = File(...), db: Session = Depends(get_db)):
    if not files:
        raise HTTPException(status_code=400, detail="No files were uploaded")

    if len(files) == 1:
        return upload_video(files[0], db)

    batch_dir = _next_upload_name("frame_batch", "")
    batch_dir.mkdir(parents=True, exist_ok=False)
    for index, file in enumerate(files, start=1):
        suffix = Path(file.filename or f"frame_{index}.jpg").suffix or ".jpg"
        target = batch_dir / f"{index:05d}_{_safe_stem(file.filename or f'frame_{index}')}{suffix}"
        with target.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

    video = models.Video(filename=str(batch_dir), status="uploaded")
    db.add(video)
    db.commit()
    db.refresh(video)
    return schemas.UploadResponse(video=video, upload_path=str(batch_dir))


@app.post(f"{settings.api_prefix}/videos/{{video_id}}/process", response_model=schemas.ProcessResponse)
def process_video(video_id: int, db: Session = Depends(get_db)):
    video = db.get(models.Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    output_url, _ = _output_for_video(video)
    if video.status == "processed" and output_url:
        total_frames = _count_source_frames(video)
        _set_progress(video.id, "processed", total_frames, total_frames, "Processing complete.")
        return _stored_process_response(video, db)
    try:
        total_frames = _count_source_frames(video)
        _set_progress(video.id, "processing", 0, total_frames, "Starting YOLO processing.")

        def update_progress(current_frame: int, callback_total: int) -> None:
            total = callback_total or total_frames
            _set_progress(
                video.id,
                "processing",
                current_frame,
                total,
                f"Processed {current_frame} of {total or '?'} frames.",
            )

        result = get_processor().process_video(video, db, progress_callback=update_progress)
        _set_progress(video.id, "processed", result["frames_processed"], result["frames_processed"], "Processing complete.")
    except Exception as exc:
        video.status = "failed"
        db.commit()
        current = _get_progress(video).get("current_frame", 0)
        total = _get_progress(video).get("total_frames", 0)
        _set_progress(video.id, "failed", current, total, str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return schemas.ProcessResponse(**result)


@app.get(f"{settings.api_prefix}/videos/{{video_id}}/result", response_model=schemas.ProcessResponse)
def get_video_result(video_id: int, db: Session = Depends(get_db)):
    video = db.get(models.Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    output_url, _ = _output_for_video(video)
    if video.status != "processed" or output_url is None:
        raise HTTPException(status_code=409, detail=f"Media {video_id} is not processed yet.")
    return _stored_process_response(video, db)


@app.get(f"{settings.api_prefix}/videos/{{video_id}}/progress", response_model=schemas.ProcessingProgress)
def get_processing_progress(video_id: int, db: Session = Depends(get_db)):
    video = db.get(models.Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    return schemas.ProcessingProgress(**_get_progress(video))


@app.post(f"{settings.api_prefix}/live/process", response_model=schemas.LivePlaceholderResponse)
def process_live_feed():
    return schemas.LivePlaceholderResponse(
        status="placeholder",
        message=(
            "Live monitoring endpoint scaffold is ready. Connect a real RTSP/USB camera source in "
            "video_processor.py when deployment begins."
        ),
        source=settings.live_placeholder_source,
    )


@app.get(f"{settings.api_prefix}/dashboard", response_model=schemas.DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db)):
    class_counts = _unique_object_class_counts(db)
    total_detections = sum(class_counts.values())
    people_count = sum(count for class_name, count in class_counts.items() if class_name in settings.person_classes)
    vehicle_count = sum(count for class_name, count in class_counts.items() if class_name in settings.vehicle_classes)
    active_alerts = db.scalar(select(func.count()).select_from(models.Alert).where(models.Alert.acknowledged.is_(False))) or 0
    recent_events = db.scalars(select(models.Event).order_by(models.Event.id.desc()).limit(10)).all()
    latest_alerts = db.scalars(select(models.Alert).order_by(models.Alert.created_at.desc()).limit(6)).all()
    alerts_by_severity = _group_counts(db, models.Alert.severity)
    alerts_by_type = _group_counts(db, models.Alert.alert_type)
    return schemas.DashboardSummary(
        total_detections=total_detections,
        people_count=people_count,
        vehicle_count=vehicle_count,
        class_counts=class_counts,
        active_alerts=active_alerts,
        recent_events=recent_events,
        alerts_by_severity=alerts_by_severity,
        alerts_by_type=alerts_by_type,
        latest_alerts=latest_alerts,
    )


def _group_counts(db: Session, column) -> dict[str, int]:
    return {str(key): int(count) for key, count in db.execute(select(column, func.count()).group_by(column)).all() if key is not None}


@app.get("/alerts", response_model=list[schemas.AlertRead])
@app.get(f"{settings.api_prefix}/alerts", response_model=list[schemas.AlertRead])
def list_alerts(db: Session = Depends(get_db)):
    return db.scalars(select(models.Alert).order_by(models.Alert.created_at.desc())).all()


@app.get("/alerts/latest", response_model=list[schemas.AlertRead])
@app.get(f"{settings.api_prefix}/alerts/latest", response_model=list[schemas.AlertRead])
def latest_alerts(db: Session = Depends(get_db)):
    return db.scalars(select(models.Alert).order_by(models.Alert.created_at.desc()).limit(10)).all()


@app.get("/alerts/active", response_model=list[schemas.AlertRead])
@app.get(f"{settings.api_prefix}/alerts/active", response_model=list[schemas.AlertRead])
def active_alerts(db: Session = Depends(get_db)):
    return db.scalars(
        select(models.Alert).where(models.Alert.status == "active").order_by(models.Alert.created_at.desc())
    ).all()


@app.post("/alerts/{alert_id}/resolve", response_model=schemas.AlertRead)
@app.post(f"{settings.api_prefix}/alerts/{{alert_id}}/resolve", response_model=schemas.AlertRead)
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(models.Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = "resolved"
    alert.acknowledged = True
    db.commit()
    db.refresh(alert)
    return alert


@app.get("/analytics/summary", response_model=schemas.AnalyticsSummary)
@app.get(f"{settings.api_prefix}/analytics/summary", response_model=schemas.AnalyticsSummary)
def analytics_summary(db: Session = Depends(get_db)):
    object_counts = _unique_object_class_counts(db)
    total_objects = sum(object_counts.values())
    total_alerts = db.scalar(select(func.count()).select_from(models.Alert)) or 0
    active_alert_count = db.scalar(select(func.count()).select_from(models.Alert).where(models.Alert.status == "active")) or 0
    return schemas.AnalyticsSummary(
        total_detections=total_objects,
        active_tracked_objects=total_objects,
        total_alerts=total_alerts,
        active_alerts=active_alert_count,
        alerts_by_severity=_group_counts(db, models.Alert.severity),
        alerts_by_type=_group_counts(db, models.Alert.alert_type),
        object_counts=object_counts,
    )


@app.get("/analytics/object-counts")
@app.get(f"{settings.api_prefix}/analytics/object-counts")
def analytics_object_counts(db: Session = Depends(get_db)):
    return _unique_object_class_counts(db)


@app.get("/analytics/zones", response_model=schemas.ZoneAnalytics)
@app.get(f"{settings.api_prefix}/analytics/zones", response_model=schemas.ZoneAnalytics)
def analytics_zones(db: Session = Depends(get_db)):
    rows = db.execute(
        select(models.Alert.zone, models.Alert.class_name, func.count())
        .where(models.Alert.zone.is_not(None))
        .group_by(models.Alert.zone, models.Alert.class_name)
    ).all()
    zone_counts: dict[str, dict[str, int]] = {}
    for zone, class_name, count in rows:
        zone_counts.setdefault(str(zone), {})[str(class_name or "unknown")] = int(count)
    return schemas.ZoneAnalytics(zone_counts=zone_counts, configured_zones=settings.monitoring_rules.get("zones", []))


@app.get(f"{settings.api_prefix}/events", response_model=list[schemas.EventRead])
def list_events(db: Session = Depends(get_db)):
    return db.scalars(select(models.Event).order_by(models.Event.id.desc())).all()


@app.get(f"{settings.api_prefix}/videos", response_model=list[schemas.VideoRead])
def list_videos(db: Session = Depends(get_db)):
    return db.scalars(select(models.Video).order_by(models.Video.upload_time.desc())).all()
