# Urban Security Monitoring

Full-stack UAV urban monitoring system built around YOLO detection, DeepSORT tracking, event analysis, a relational
database, and a Next.js dashboard.

## Stack

- Backend: FastAPI
- Detection: Ultralytics YOLO
- Tracking: DeepSORT, with a clean IoU tracker fallback if DeepSORT is unavailable
- Video processing: OpenCV
- Data handling: NumPy, Pandas-ready backend structure
- Database: SQLite by default, SQLAlchemy schema designed to migrate to PostgreSQL later
- Frontend: Next.js App Router
- API: REST

## Project Structure

```text
urban-security-monitoring/
  backend/
    app/
      main.py
      database.py
      models.py
      schemas.py
      detection.py
      tracking.py
      event_analysis.py
      video_processor.py
      alerts.py
      config.py
    models/
      best.pt
    uploads/
    requirements.txt
  frontend/
```

## Backend Features

- Upload a UAV video file, a single image, or multiple ordered image frames
- Process uploaded media with YOLO inference
- Live camera feed placeholder endpoint
- YOLO model loaded from `backend/models/best.pt`
- Automatic fallback to `yolov8n.pt` if `best.pt` is not available
- Object tracking with DeepSORT when installed
- Clean fallback tracker when DeepSORT is not available
- Event analysis for:
  - crowd monitoring
  - restricted-zone intrusion
  - traffic congestion
  - possible accident placeholder logic
  - future violence/theft placeholder
- SQLite storage for videos, detections, tracks, events, and alerts
- JSON API responses for the frontend

## Frontend Features

- Dashboard overview
- Media upload and processing page for videos or image-frame batches
- Live monitoring placeholder page
- Alerts page
- Event history page
- Cards, tables, badges, and JSON feedback panels

## Detection Classes

The backend filters detections down to these classes:

- person
- car
- bus
- truck
- motorcycle
- bicycle

## Database Tables

- cameras
- videos
- detections
- tracks
- events
- alerts

These are implemented with SQLAlchemy so moving from SQLite to PostgreSQL later mainly becomes a configuration change
plus a migration workflow.

## Setup

### 1. Backend

Create or activate a Python environment, then install dependencies:

```bash
cd backend
pip install -r requirements.txt
```

Copy the environment example:

```bash
cp .env.example .env
```

Run the backend:

```bash
uvicorn app.main:app --reload
```

Backend default URL:

```text
http://127.0.0.1:8000
```

### 2. Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Frontend default URL:

```text
http://127.0.0.1:3000
```

## Model Placement

Put your trained UAV model here:

```text
backend/models/best.pt
```

The backend is already configured to try that model path first.

If `best.pt` is not present, it falls back to the temporary normal YOLO model:

```text
backend/models/yolov8n.pt
```

That makes development easier while the final trained model is still being prepared.

## Replacing the Temporary YOLO Model

1. Train your final YOLO model.
2. Copy the trained weights file into:

```text
backend/models/best.pt
```

3. If needed, set a custom path in the environment:

```text
MODEL_PATH=./models/best.pt
```

4. Restart the backend.

## DeepSORT

The backend is built to prefer DeepSORT for tracking.

Current code path:

- if `deep_sort_realtime` is installed, the backend uses DeepSORT
- if it is missing or fails to initialize, the backend falls back to a clean IoU-based tracker

Install DeepSORT support with:

```bash
pip install deep-sort-realtime
```

The API response includes `tracker_used`, so you can confirm whether the run used:

- `deepsort`
- `simple_iou_tracker`

## Important Environment Variables

- `DATABASE_URL`
- `MODEL_PATH`
- `FALLBACK_MODEL_NAME`
- `CROWD_THRESHOLD`
- `CONGESTION_THRESHOLD`
- `CONGESTION_FRAME_WINDOW`
- `STOPPED_VEHICLE_FRAMES`
- `SUDDEN_STOP_DISTANCE`
- `OVERLAP_IOU_THRESHOLD`
- `CONFIDENCE_THRESHOLD`
- `RESTRICTED_ZONES_JSON`
- `NEXT_PUBLIC_API_BASE_URL`

## Main API Endpoints

- `POST /api/videos/upload`
- `POST /api/media/upload`
- `POST /api/videos/{video_id}/process`
- `POST /api/live/process`
- `GET /api/dashboard`
- `GET /api/alerts`
- `GET /api/events`
- `GET /api/videos`

## Notes

- The backend performs real YOLO inference on uploaded video frames.
- Video results are stored in the database rather than hardcoded.
- Restricted zones are configurable through environment variables.
- The violence/theft module is intentionally a future placeholder, not fake behavior logic.

## Suggested Next Steps

1. Install dependencies and run both services.
2. Place your trained `best.pt` inside `backend/models/`.
3. Upload a sample UAV video, a single image, or a batch of ordered frame images through the dashboard.
4. Confirm whether DeepSORT is active by checking the returned `tracker_used`.
5. Expand live feed ingestion for RTSP or onboard camera sources.
