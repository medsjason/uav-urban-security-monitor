from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from pathlib import Path

import cv2
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import models
from .alerts import build_alert_from_candidate
from .config import settings
from .detection import get_detector
from .event_analysis import EventAnalyzer
from .tracking import create_tracker

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


class VideoProcessor:
    def __init__(self):
        self.detector = get_detector()

    def process_video(
        self,
        video: models.Video,
        db: Session,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> dict:
        video_path = Path(video.filename)
        source_kind = self._source_kind(video_path)
        is_single_image = source_kind == "image"
        tracker = create_tracker(prefer_deepsort=source_kind == "video")
        analyzer = EventAnalyzer()
        self._clear_previous_results(video.id, db)

        video.status = "processing"
        db.commit()

        frame_source = self._iter_frames(video_path)
        fps = frame_source["fps"]
        total_frames = int(frame_source.get("total_frames") or 0)
        output_path = self._output_path(video.id, source_kind)
        output_url = f"/outputs/{output_path.name}"
        output_media_type = "image" if source_kind == "image" else "video"
        writer = None
        frame_number = 0
        event_counter: Counter[str] = Counter()
        notes: list[str] = []

        for frame in frame_source["frames"]:
            timestamp = frame_number / fps
            detections = self.detector.detect(frame)
            tracks = tracker.update(detections, frame=frame)
            annotated_frame = frame.copy()
            self.detector.draw_tracks(annotated_frame, tracks)

            if output_media_type == "image":
                cv2.imwrite(str(output_path), annotated_frame)
            else:
                if writer is None:
                    height, width = annotated_frame.shape[:2]
                    writer, codec = self._create_video_writer(output_path, fps, width, height)
                    notes.append(f"Annotated MP4 written with {codec} codec.")
                writer.write(annotated_frame)

            for det, track in zip(detections, tracks):
                detection_row = models.Detection(
                    video_id=video.id,
                    frame_number=frame_number,
                    timestamp=timestamp,
                    class_name=det.class_name,
                    confidence=det.confidence,
                    x1=det.bbox[0],
                    y1=det.bbox[1],
                    x2=det.bbox[2],
                    y2=det.bbox[3],
                )
                db.add(detection_row)
                db.flush()
                db.add(
                    models.Track(
                        detection_id=detection_row.id,
                        track_id=track.track_id,
                        class_name=track.class_name,
                        frame_number=frame_number,
                        timestamp=timestamp,
                    )
                )

            alert_candidates = analyzer.analyze(tracks, frame_number, timestamp)
            for candidate in alert_candidates:
                event_counter[candidate.event_type] += 1
                event = models.Event(video_id=video.id, **candidate.event_payload())
                db.add(event)
                db.flush()
                db.add(build_alert_from_candidate(event, candidate))

            if frame_number % 15 == 0:
                db.commit()
            frame_number += 1
            if progress_callback is not None:
                progress_callback(frame_number, total_frames)

        if writer is not None:
            writer.release()

        if frame_number == 0:
            video.status = "failed"
            db.commit()
            raise RuntimeError(f"No readable frames found in: {video_path}")

        video.status = "processed"
        db.commit()

        raw_detection_count = db.scalar(select(func.count()).select_from(models.Detection).where(models.Detection.video_id == video.id)) or 0
        class_counts = self._unique_object_class_counts(video.id, db)
        unique_object_count = sum(class_counts.values())
        event_count = db.scalar(select(func.count()).select_from(models.Event).where(models.Event.video_id == video.id)) or 0
        alert_count = db.scalar(
            select(func.count()).select_from(models.Alert).join(models.Event).where(models.Event.video_id == video.id)
        ) or 0
        notes.append(f"Displayed counts are unique tracked objects; raw per-frame detections stored internally: {raw_detection_count}.")

        return {
            "video_id": video.id,
            "filename": video.filename,
            "status": video.status,
            "frames_processed": frame_number,
            "fps": fps,
            "detections": unique_object_count,
            "tracks": unique_object_count,
            "events": event_count,
            "alerts": alert_count,
            "model_used": self.detector.model_source,
            "tracker_used": tracker.tracker_name,
            "allowed_classes": (
                list(self.detector.model.names[class_id] for class_id in self.detector.allowed_class_ids)
                if self.detector.class_filter_enabled
                else list(self.detector.model.names.values())
            ),
            "class_counts": class_counts,
            "output_url": output_url,
            "output_media_type": output_media_type,
            "event_counts": dict(event_counter),
            "notes": sorted(
                set(
                    notes
                    + (
                        [
                            "Frame batches use the stable IoU tracker so the same object keeps the same ID across ordered frames."
                        ]
                        if source_kind == "frame_batch" and tracker.tracker_name == "stable_iou_tracker"
                        else []
                    )
                    + (
                        [
                            "DeepSORT was not available for this video, so the system used the stable IoU tracker fallback."
                        ]
                        if source_kind == "video" and tracker.tracker_name != "deepsort"
                        else []
                    )
                )
            ),
        }

    @staticmethod
    def _source_kind(media_path: Path) -> str:
        if media_path.is_dir():
            return "frame_batch"
        if media_path.suffix.lower() in IMAGE_EXTENSIONS:
            return "image"
        return "video"

    @staticmethod
    def _output_path(video_id: int, source_kind: str) -> Path:
        suffix = ".jpg" if source_kind == "image" else ".mp4"
        return settings.outputs_dir / f"annotated_media_{video_id}{suffix}"

    @staticmethod
    def _create_video_writer(output_path: Path, fps: float, width: int, height: int):
        for codec in ("avc1", "mp4v"):
            writer = cv2.VideoWriter(str(output_path), cv2.VideoWriter_fourcc(*codec), fps, (width, height))
            if writer.isOpened():
                return writer, codec
        raise RuntimeError(f"Could not create annotated output video: {output_path}")

    @staticmethod
    def _clear_previous_results(video_id: int, db: Session) -> None:
        event_ids = select(models.Event.id).where(models.Event.video_id == video_id)
        detection_ids = select(models.Detection.id).where(models.Detection.video_id == video_id)
        db.execute(delete(models.Alert).where(models.Alert.event_id.in_(event_ids)))
        db.execute(delete(models.Event).where(models.Event.video_id == video_id))
        db.execute(delete(models.Track).where(models.Track.detection_id.in_(detection_ids)))
        db.execute(delete(models.Detection).where(models.Detection.video_id == video_id))
        db.commit()

    @staticmethod
    def _unique_object_class_counts(video_id: int, db: Session) -> dict[str, int]:
        rows = db.execute(
            select(models.Track.track_id, models.Track.class_name)
            .join(models.Detection)
            .where(models.Detection.video_id == video_id)
        ).all()
        track_class_votes: dict[int, dict[str, int]] = {}
        for track_id, class_name in rows:
            votes = track_class_votes.setdefault(int(track_id), {})
            votes[class_name] = votes.get(class_name, 0) + 1
        counts: dict[str, int] = {}
        for votes in track_class_votes.values():
            class_name = max(votes.items(), key=lambda item: item[1])[0]
            counts[class_name] = counts.get(class_name, 0) + 1
        return counts

    @staticmethod
    def _iter_frames(media_path: Path) -> dict:
        if media_path.is_dir():
            image_paths = sorted(path for path in media_path.iterdir() if path.suffix.lower() in IMAGE_EXTENSIONS)

            def image_frames():
                for image_path in image_paths:
                    frame = cv2.imread(str(image_path))
                    if frame is not None:
                        yield frame

            return {"fps": 4.0, "frames": image_frames(), "total_frames": len(image_paths)}

        if media_path.suffix.lower() in IMAGE_EXTENSIONS:
            frame = cv2.imread(str(media_path))
            return {"fps": 1.0, "frames": iter([frame] if frame is not None else []), "total_frames": 1 if frame is not None else 0}

        capture = cv2.VideoCapture(str(media_path))
        if not capture.isOpened():
            raise RuntimeError(f"Could not open media file: {media_path}")
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
        fps = fps if fps > 0 else 25.0
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        def video_frames():
            try:
                while True:
                    ok, frame = capture.read()
                    if not ok:
                        break
                    yield frame
            finally:
                capture.release()

        return {"fps": fps, "frames": video_frames(), "total_frames": total_frames}
