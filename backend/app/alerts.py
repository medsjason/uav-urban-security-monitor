from __future__ import annotations

from datetime import datetime

from . import models


def build_alert_from_event(event: models.Event) -> models.Alert:
    return models.Alert(
        event=event,
        alert_type=event.event_type,
        severity=event.severity,
        message=event.description,
        acknowledged=False,
        status="active",
    )


def build_alert_from_candidate(event: models.Event, candidate) -> models.Alert:
    return models.Alert(
        event=event,
        alert_type=candidate.alert_type,
        severity=candidate.severity,
        message=candidate.message,
        created_at=datetime.utcnow(),
        acknowledged=False,
        track_id=candidate.track_id,
        class_name=candidate.class_name,
        zone=candidate.zone,
        confidence=candidate.confidence,
        analysis_text=candidate.analysis_text,
        recommended_action=candidate.recommended_action,
        status="active",
        rule_key=candidate.rule_key,
    )
