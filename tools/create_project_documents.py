from __future__ import annotations

from pathlib import Path
import json
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>"""

STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
  <w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:qFormat/><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:qFormat/><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:qFormat/><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Code"><w:name w:val="Code"/><w:basedOn w:val="Normal"/><w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/><w:sz w:val="19"/></w:rPr></w:style>
</w:styles>"""


def para(text: object = "", style: str | None = None, bold: bool = False) -> str:
    style_xml = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    bold_xml = "<w:b/>" if bold else ""
    runs: list[str] = []
    for index, line in enumerate(str(text).split("\n")):
        if index:
            runs.append("<w:r><w:br/></w:r>")
        runs.append(f'<w:r><w:rPr>{bold_xml}</w:rPr><w:t xml:space="preserve">{escape(line)}</w:t></w:r>')
    return f"<w:p>{style_xml}{''.join(runs)}</w:p>"


def bullet(text: object) -> str:
    return para(f"- {text}")


def code(text: object) -> str:
    return para(text, style="Code")


def table(rows: list[list[object]]) -> str:
    xml = [
        '<w:tbl><w:tblPr><w:tblBorders><w:top w:val="single" w:sz="4"/>'
        '<w:left w:val="single" w:sz="4"/><w:bottom w:val="single" w:sz="4"/>'
        '<w:right w:val="single" w:sz="4"/><w:insideH w:val="single" w:sz="4"/>'
        '<w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>'
    ]
    for row_index, row in enumerate(rows):
        xml.append("<w:tr>")
        for cell in row:
            xml.append('<w:tc><w:tcPr><w:tcW w:w="3200" w:type="dxa"/></w:tcPr>')
            xml.append(para(cell, bold=row_index == 0))
            xml.append("</w:tc>")
        xml.append("</w:tr>")
    xml.append("</w:tbl>")
    return "".join(xml)


def write_docx(path: Path, parts: list[str]) -> None:
    body = "".join(parts)
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<w:body>{body}<w:sectPr><w:pgSz w:w=\"12240\" w:h=\"15840\"/>"
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr></w:body></w:document>'
    )
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", RELS)
        archive.writestr("word/_rels/document.xml.rels", DOC_RELS)
        archive.writestr("word/styles.xml", STYLES)
        archive.writestr("word/document.xml", document)


def build_full_document() -> list[str]:
    classes = [
        [0, "pedestrian", "A walking person; the most important safety/security class."],
        [1, "people", "Person-like VisDrone class for people that may be difficult to distinguish individually."],
        [2, "bicycle", "Non-motor vehicle for street activity monitoring."],
        [3, "car", "Main vehicle class for traffic and parking analysis."],
        [4, "van", "Larger passenger/commercial vehicle."],
        [5, "truck", "Heavy/commercial vehicle for logistics and restricted-area monitoring."],
        [6, "tricycle", "Three-wheeled vehicle."],
        [7, "awning-tricycle", "Covered three-wheeled vehicle common in urban UAV scenes."],
        [8, "bus", "Public transport or large passenger vehicle."],
        [9, "motor", "Motorcycle or motorbike class."],
    ]
    parts: list[str] = [para("Urban Security Monitoring System Documentation", "Title")]
    parts += [para("Project folder: C:\\Users\\USER\\Downloads\\urban-security-monitoring")]
    parts += [para("1. Purpose Of The Website", "Heading1")]
    parts += [
        para(
            "This website is a local UAV/urban-security monitoring dashboard. It lets a user upload image frames, "
            "single images, or video files, then sends that media to a backend service that runs YOLO detection, "
            "tracking, event analysis, database storage, and alert generation. The visual interface is the frontend; "
            "the backend is the processing engine."
        )
    ]
    parts += [para("2. Step-By-Step User Workflow", "Heading1")]
    for item in [
        "Open the frontend at http://127.0.0.1:3001.",
        "Use Dashboard Overview to see summary counts and recent event activity.",
        "Open Video Upload. Although the name says video, it now accepts videos, one image, or multiple image frames.",
        "Select your frame images or media file.",
        "Click Upload Media. The browser sends the files to the backend.",
        "Click Start Processing. The backend reads the frames, runs YOLO, stores results, and returns feedback.",
        "Review the result JSON on the upload page.",
        "Return to Dashboard Overview, Alerts, and Event History to inspect stored results.",
    ]:
        parts.append(bullet(item))
    parts += [para("3. Frontend And Backend Roles", "Heading1")]
    parts += [
        para(
            "Frontend: runs at http://127.0.0.1:3001. It displays the dashboard, navigation, upload controls, status "
            "messages, metric cards, tables, and result JSON. This is the page the user should interact with."
        ),
        para(
            "Backend: runs at http://127.0.0.1:8000. It is an API, so opening it directly shows JSON. That is normal. "
            "Its job is to receive uploads, load the YOLO model, process frames, track objects, detect events, save to "
            "SQLite, and return structured responses to the frontend."
        ),
    ]
    parts += [para("4. Pages And Sections", "Heading1")]
    for item in [
        "Dashboard Overview: now styled as an operations dashboard with total detections, pedestrian/people count, vehicle-class count, active alerts, recent events, horizontal class breakdown bars, zone activity map, and alert table.",
        "Video Upload: upload videos, one image, or multiple image frames, then start processing. It keeps the original upload/status/metric/result JSON sections and now also shows a richer processing pipeline and output routing panel.",
        "Live Monitoring: placeholder for future RTSP/USB/drone live feed processing.",
        "Alerts: table of alerts generated from stored events.",
        "Event History: table of all generated event records.",
    ]:
        parts.append(bullet(item))
    parts += [para("5. Actual YOLO Classes Counted", "Heading1")]
    parts.append(table([["YOLO Class ID", "Class Name", "Urban Monitoring Meaning"], *classes]))
    parts += [
        para(
            "The dashboard was changed from generic COCO labels such as person and motorcycle to the actual VisDrone-style "
            "classes listed above. pedestrian and people are grouped together as Pedestrian / People. bicycle, car, van, "
            "truck, tricycle, awning-tricycle, bus, and motor are grouped as Vehicle Classes. A Class Breakdown section "
            "shows all ten classes individually."
        )
    ]
    parts += [para("6. What We Did To Make It Work", "Heading1")]
    for item in [
        "Inspected the frontend and backend folders to understand the project structure.",
        "Confirmed the backend is FastAPI and the frontend is Next.js.",
        "Created a Windows-compatible Python virtual environment named .venv-win because the existing .venv came from Linux and could not run properly on Windows.",
        "Installed FastAPI, Uvicorn, SQLAlchemy, Pydantic, python-multipart, NumPy, OpenCV, Pillow, Ultralytics, Torch, TorchVision, and DeepSORT support.",
        "Downloaded the temporary normal YOLO model to backend/models/yolov8n.pt.",
        "Kept backend/models/best.pt as the future trained-model location.",
        "Changed backend defaults so best.pt is preferred and yolov8n.pt is the local fallback.",
        "Added media upload support for a single image, multiple frame images, or a video.",
        "Added /api/media/upload while preserving /api/videos/upload.",
        "Changed video processing so a folder of images is processed as ordered frames.",
        "Adjusted event logic and dashboard counts to use the real target classes.",
        "Added a class_counts field to the dashboard API response.",
        "Added a frontend Class Breakdown panel.",
        "Expanded the dashboard into a richer operations view based on the supplied mockup: summary metrics, recent events, class bars, zone activity, and alert table.",
        "Enhanced the upload page without removing existing features by adding a Processing Pipeline panel and Output Preview Route panel.",
        "Fixed stale Next.js build-cache errors by deleting/rebuilding .next and running the frontend with next start.",
        "Verified backend API, frontend HTTP response, YOLO model loading, dependency consistency, and upload/process route.",
        "Built the frontend with npm run build after the latest changes and verified the running dashboard and upload pages over HTTP.",
    ]:
        parts.append(bullet(item))
    parts += [para("7. Backend Files", "Heading1")]
    for item in [
        "main.py: FastAPI app and routes for upload, process, dashboard, alerts, events, and live placeholder.",
        "config.py: settings, upload/model folders, model paths, confidence threshold, event thresholds, and monitored class names.",
        "detection.py: loads YOLO and converts model outputs into DetectionResult objects.",
        "video_processor.py: reads media, runs detection/tracking/event analysis, and writes database rows.",
        "tracking.py: DeepSORT wrapper and simple IoU fallback tracker.",
        "event_analysis.py: crowd, intrusion, congestion, and possible accident logic.",
        "models.py: SQLAlchemy table definitions.",
        "schemas.py: Pydantic response models.",
        "database.py: SQLite engine/session setup.",
        "alerts.py: creates alert rows from event rows.",
    ]:
        parts.append(bullet(item))
    parts += [para("8. Frontend Files", "Heading1")]
    for item in [
        "layout.tsx: sidebar navigation and shared layout.",
        "page.tsx: operations dashboard, metric cards, recent event stream, class breakdown bars, zone activity map, and alert table.",
        "upload/page.tsx and upload/UploadClient.tsx: upload workflow, process button, status, metrics, annotated preview, detected counts, result JSON, processing pipeline, and output routing panel.",
        "alerts/page.tsx: alert table.",
        "events/page.tsx: event history table.",
        "live/page.tsx: live endpoint placeholder display.",
        "lib/api.ts: frontend API helper functions.",
        "globals.css: visual styling.",
    ]:
        parts.append(bullet(item))
    parts += [para("9. Backend Dependencies, Libraries, Imports, And Alternatives", "Heading1")]
    parts.append(table([
        ["Dependency / Import", "Where Used", "Why Used / Why Not Alternative"],
        ["fastapi: FastAPI, Depends, File, HTTPException, UploadFile", "main.py", "Creates API routes, receives file uploads, injects database sessions, and returns HTTP errors. Flask is simpler but gives less built-in validation and typing."],
        ["fastapi.middleware.cors.CORSMiddleware", "main.py", "Allows frontend port 3001 to call backend port 8000. Without CORS, browser requests may be blocked."],
        ["uvicorn[standard]", "server command", "Runs FastAPI locally. Gunicorn is more common on Linux production, but Uvicorn is direct and Windows-friendly here."],
        ["sqlalchemy: create_engine, sessionmaker, select, func, mapped_column, relationship", "database.py, models.py, main.py, video_processor.py", "Defines and queries database tables. Raw sqlite3 is smaller but harder to maintain and migrate."],
        ["pydantic: BaseModel, ConfigDict, Field", "schemas.py", "Validates and documents JSON response shapes. Manual dictionaries are easier to break."],
        ["python-multipart", "FastAPI upload internals", "Required for multipart/form-data file uploads. There is no practical alternative for FastAPI UploadFile endpoints."],
        ["ultralytics: YOLO", "detection.py", "Loads .pt YOLO models and performs inference. Manual PyTorch inference would require custom preprocessing/postprocessing."],
        ["torch / torchvision", "Ultralytics dependency", "YOLO .pt inference depends on PyTorch. ONNX Runtime could be a deployment alternative later after exporting the model."],
        ["cv2 from OpenCV", "detection.py, video_processor.py, event_analysis.py", "Reads images/videos and performs polygon tests. Pillow alone is not enough for video/frame processing."],
        ["opencv-python-headless", "requirements.txt", "Backend processing does not need GUI windows. opencv-python includes GUI bindings and is heavier for server use."],
        ["numpy", "event_analysis.py and OpenCV/Ultralytics internals", "Efficient array handling. Pure Python lists are not suitable for image matrices."],
        ["Pillow", "test image generation and image utility", "Useful for simple image creation/inspection. OpenCV is still used for processing pipeline."],
        ["deep-sort-realtime", "tracking.py", "Improves tracking on real video. The simple IoU tracker remains as fallback and is enough for still-frame batches."],
        ["pathlib.Path", "config.py, main.py, video_processor.py", "Safe cross-platform path construction. String concatenation is more error-prone."],
        ["shutil", "main.py", "Copies uploaded file streams to disk reliably."],
        ["dataclasses.dataclass", "config.py, detection.py, tracking.py", "Simple structured settings/results without extra boilerplate."],
        ["functools.lru_cache", "detection.py", "Caches the YOLO detector so the model is not reloaded on every request."],
        ["collections.Counter, deque, defaultdict", "event_analysis.py, video_processor.py", "Counts classes and tracks recent movement windows for event detection."],
        ["itertools.count", "tracking.py", "Creates stable increasing track IDs for simple tracking."],
        ["math.hypot", "tracking.py", "Computes object movement distance for tracker matching."],
        ["SQLite", "database file", "Simple local database. PostgreSQL is better for multi-user production but unnecessary for local demonstration."],
    ]))
    parts += [para("10. Frontend Dependencies, Libraries, Imports, And Alternatives", "Heading1")]
    parts.append(table([
        ["Dependency / Import", "Where Used", "Why Used / Why Not Alternative"],
        ["next", "package.json and app folder", "Provides routing, build/start commands, server rendering, and app structure. Vite is lighter but less full-stack by default."],
        ["react", "all .tsx components", "Builds component-based UI. Plain HTML/JS would be harder to maintain as pages grow."],
        ["react-dom", "Next.js runtime", "Required to render React in the browser."],
        ["typescript", "build/type checking", "Catches API-shape and component errors before runtime. Plain JavaScript is faster initially but easier to break."],
        ["@types/node, @types/react, @types/react-dom", "dev dependencies", "Type definitions needed for TypeScript builds."],
        ["next/link: Link", "layout.tsx", "Client-side navigation between pages."],
        ["ReactNode", "layout.tsx", "Types the layout children."],
        ["useState", "UploadClient.tsx", "Tracks selected files, upload result, processing result, busy state, and status text."],
        ["fetch", "lib/api.ts", "Calls backend REST endpoints. Axios could work, but native fetch is enough and avoids another dependency."],
        ["FormData", "lib/api.ts", "Sends selected files to backend as multipart uploads."],
        ["CSS Grid and Flexbox", "globals.css", "Builds the dashboard, pipeline, upload panels, bars, and responsive layout without an extra charting or layout library."],
    ]))
    parts += [para("10.1 Frontend Libraries We Did Not Add", "Heading2")]
    parts.append(table([
        ["Library Not Added", "Why It Was Not Used"],
        ["Chart.js or Recharts", "The class breakdown only needs simple horizontal bars. CSS bars are faster, lighter, and easier to control for this local dashboard."],
        ["Material UI, Chakra UI, or Bootstrap", "The project already has custom styling. Adding a full component framework would increase size and force a different visual language."],
        ["Axios", "Native fetch already handles the required GET, POST, and multipart upload calls."],
        ["Redux or Zustand", "The application state is small and page-local. React useState and server-rendered API calls are enough."],
        ["Tailwind CSS", "The project already uses plain global CSS. Switching would require configuration and broad class rewrites without enough benefit for this scope."],
    ]))
    parts += [para("11. Model Handling", "Heading1")]
    parts += [
        para("Temporary model: backend/models/yolov8n.pt"),
        para("Final trained model: backend/models/best.pt"),
        para("When best.pt exists and loads correctly, the backend uses it. If it fails or is missing, the backend uses yolov8n.pt so the app can still run."),
    ]
    parts += [para("12. Current Local URLs", "Heading1"), code("Frontend: http://127.0.0.1:3001\nBackend:  http://127.0.0.1:8000")]
    parts += [para("12.1 Latest Verification Performed", "Heading2")]
    for item in [
        "Ran npm run build in the frontend folder and the production build completed successfully.",
        "Restarted the frontend on http://127.0.0.1:3001.",
        "Checked http://127.0.0.1:3001/ and confirmed the new Operations Dashboard, Class Breakdown, and Zone Activity text exists in the live page response.",
        "Checked http://127.0.0.1:3001/upload and confirmed Processing Pipeline, Output Preview Route, and YOLO Annotated Result exist in the live page response.",
        "Checked http://127.0.0.1:8000/ and confirmed the backend returned HTTP 200 OK.",
    ]:
        parts.append(bullet(item))
    parts += [para("13. Actual Installed Python Packages", "Heading1")]
    pip_python = ROOT / ".venv-win" / "Scripts" / "python.exe"
    try:
        pip_freeze = subprocess.check_output(
            [str(pip_python), "-m", "pip", "list", "--format=freeze"],
            text=True,
            stderr=subprocess.STDOUT,
        ).strip()
    except Exception as exc:
        pip_freeze = f"Could not read pip package list: {exc}"
    parts += [code(pip_freeze)]
    parts += [para("14. Actual Frontend package.json Dependencies", "Heading1")]
    try:
        package_json = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
        frontend_lines = ["dependencies:"]
        frontend_lines.extend(f"  {name}: {version}" for name, version in package_json.get("dependencies", {}).items())
        frontend_lines.append("devDependencies:")
        frontend_lines.extend(f"  {name}: {version}" for name, version in package_json.get("devDependencies", {}).items())
        frontend_deps = "\n".join(frontend_lines)
    except Exception as exc:
        frontend_deps = f"Could not read package.json: {exc}"
    parts += [code(frontend_deps)]
    return parts


def build_restart_document() -> list[str]:
    parts: list[str] = [para("Restart Guide After Adding best.pt", "Title")]
    parts += [para("Use this after the trained model is ready and copied into the project.")]
    parts += [para("1. Copy best.pt", "Heading1")]
    parts += [code(r"C:\Users\USER\Downloads\urban-security-monitoring\backend\models\best.pt")]
    parts += [para("2. Open PowerShell In The Project Folder", "Heading1")]
    parts += [code(r"cd C:\Users\USER\Downloads\urban-security-monitoring")]
    parts += [para("3. Stop Backend On Port 8000", "Heading1")]
    parts += [code("$backend = netstat -ano | Select-String ':8000'\n$backend\n# Replace <PID> with the LISTENING PID shown above:\ntaskkill /PID <PID> /T /F")]
    parts += [para("4. Start Backend In Foreground", "Heading1")]
    parts += [code(r"cd C:\Users\USER\Downloads\urban-security-monitoring\backend" + "\n" + r"..\.venv-win\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000")]
    parts += [para("5. Or Start Backend In Background", "Heading1")]
    parts += [code(r"cd C:\Users\USER\Downloads\urban-security-monitoring" + "\n" + r"Start-Job -ScriptBlock { Set-Location 'C:\Users\USER\Downloads\urban-security-monitoring\backend'; & 'C:\Users\USER\Downloads\urban-security-monitoring\.venv-win\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 *> 'C:\Users\USER\Downloads\urban-security-monitoring\backend\backend.job.log' }")]
    parts += [para("6. Confirm Backend", "Heading1")]
    parts += [code("Invoke-RestMethod http://127.0.0.1:8000/ | ConvertTo-Json -Depth 5")]
    parts += [para("7. Stop Frontend On Port 3001", "Heading1")]
    parts += [code("$frontend = netstat -ano | Select-String ':3001'\n$frontend\n# Replace <PID> with the LISTENING PID shown above:\ntaskkill /PID <PID> /T /F")]
    parts += [para("8. Rebuild Frontend", "Heading1")]
    parts += [code(r"cd C:\Users\USER\Downloads\urban-security-monitoring\frontend" + "\n" + "npm run build")]
    parts += [para("9. Start Frontend In Foreground", "Heading1")]
    parts += [code(r"cd C:\Users\USER\Downloads\urban-security-monitoring\frontend" + "\n" + "npm run start -- -p 3001 -H 127.0.0.1")]
    parts += [para("10. Or Start Frontend In Background", "Heading1")]
    parts += [code(r"cd C:\Users\USER\Downloads\urban-security-monitoring" + "\n" + r"Start-Job -ScriptBlock { Set-Location 'C:\Users\USER\Downloads\urban-security-monitoring\frontend'; & 'C:\Program Files\nodejs\npm.cmd' run start -- -p 3001 -H 127.0.0.1 *> 'C:\Users\USER\Downloads\urban-security-monitoring\frontend\frontend.job.log' }")]
    parts += [para("11. Confirm Frontend", "Heading1")]
    parts += [code("Invoke-WebRequest http://127.0.0.1:3001/ -UseBasicParsing | Select-Object StatusCode,StatusDescription")]
    parts += [para("12. Browser Test", "Heading1")]
    for item in [
        "Open http://127.0.0.1:3001.",
        "Go to Video Upload.",
        "Upload one image, multiple image frames, or a video.",
        "Click Start Processing.",
        "Check the result JSON. model_used should point to backend/models/best.pt.",
        "Open Dashboard Overview to see total detections, grouped counts, and class breakdown.",
    ]:
        parts.append(bullet(item))
    parts += [para("13. Troubleshooting Commands", "Heading1")]
    parts += [code(r"Get-Content C:\Users\USER\Downloads\urban-security-monitoring\backend\backend.job.log -Tail 80" + "\n" + r"Get-Content C:\Users\USER\Downloads\urban-security-monitoring\frontend\frontend.job.log -Tail 80" + "\n" + "netstat -ano | Select-String ':8000|:3001'")]
    return parts


def build_annotation_document() -> list[str]:
    parts: list[str] = [para("Annotated YOLO Result Display Guide", "Title")]
    parts += [
        para(
            "This document explains the new feature that displays YOLO-style bounding boxes and labels on processed "
            "uploads. The feature works for a single image, multiple image frames, and videos."
        )
    ]
    parts += [para("1. Where The Annotated Result Shows", "Heading1")]
    parts += [
        para(
            "The annotated result appears on the Video Upload page, inside the panel titled YOLO Annotated Result. "
            "This is the correct place because annotation is tied to the specific upload that was just processed. "
            "The Dashboard Overview remains for summary counts, class breakdown, alerts, and recent events."
        )
    ]
    parts += [para("2. How It Works For A Single Image", "Heading1")]
    for item in [
        "User selects one image on the Video Upload page.",
        "User clicks Upload Media.",
        "User clicks Start Processing.",
        "Backend runs YOLO on the image.",
        "Backend draws bounding boxes and class/confidence labels on a copy of the image.",
        "Backend saves the annotated image in backend/outputs.",
        "Frontend receives output_media_type = image and displays the annotated image in the YOLO Annotated Result panel.",
    ]:
        parts.append(bullet(item))
    parts += [para("3. How It Works For Multiple Image Frames", "Heading1")]
    for item in [
        "User selects multiple image frames from the same scene.",
        "Backend stores them as one frame-batch folder.",
        "During processing, each frame is read in order.",
        "YOLO detections are drawn on each frame.",
        "The annotated frames are written into one MP4 video.",
        "Frontend receives output_media_type = video and displays the generated video player in the YOLO Annotated Result panel.",
        "The video plays the frames one after another, showing bounding boxes and labels on each frame.",
    ]:
        parts.append(bullet(item))
    parts += [para("4. How It Works For A Video Upload", "Heading1")]
    for item in [
        "User selects a video file.",
        "Backend reads the video frame by frame using OpenCV.",
        "YOLO detects objects in each frame.",
        "Bounding boxes and labels are drawn on each frame.",
        "The frames are written into an annotated MP4 output video.",
        "Frontend displays the annotated video player after processing.",
    ]:
        parts.append(bullet(item))
    parts += [para("5. Backend Output Location", "Heading1")]
    parts += [
        code(
            "backend/outputs/annotated_media_<media_id>.jpg\n"
            "backend/outputs/annotated_media_<media_id>.mp4"
        ),
        para(
            "The backend exposes this folder at the /outputs URL path. For example, if processing returns "
            "/outputs/annotated_media_4.mp4, the browser can load it from http://127.0.0.1:8000/outputs/annotated_media_4.mp4."
        ),
    ]
    parts += [para("6. API Response Fields Added", "Heading1")]
    parts += [
        table(
            [
                ["Field", "Meaning"],
                ["output_url", "Relative backend URL for the annotated image or video."],
                ["output_media_type", "Either image or video, telling the frontend which HTML element to render."],
                ["class_counts", "Detected count per class for that processed upload."],
            ]
        )
    ]
    parts += [para("7. Why It Is Shown On Upload Page And Not Only Dashboard", "Heading1")]
    parts += [
        para(
            "The dashboard is for system-wide summaries. The annotated image/video is an output of one specific processing "
            "job, so it belongs beside the upload workflow. After processing, the upload page shows the visual evidence, "
            "while Dashboard Overview, Alerts, and Event History show accumulated database results."
        )
    ]
    parts += [para("8. New Upload Page Supporting Panels", "Heading1")]
    for item in [
        "Processing Pipeline: shows whether media has been selected, uploaded to the backend, and processed by YOLO.",
        "Output Preview Route: shows the input type, expected/generated output type, and model used.",
        "These panels were added without removing the original upload button, processing button, workflow status, metric cards, annotated preview, detected class counts, or processed result JSON.",
    ]:
        parts.append(bullet(item))
    parts += [para("9. Dashboard Relationship", "Heading1")]
    parts += [
        para(
            "The dashboard was enhanced separately from the upload page. It now presents system-level evidence in a richer "
            "operations layout: key performance indicators, recent events, class breakdown bars, a zone activity map, and "
            "an alert table. This does not replace the upload-page preview. The upload page is still where the user sees "
            "the actual YOLO annotated image or generated annotated video for the specific processed media."
        )
    ]
    parts += [para("10. Important Notes", "Heading1")]
    for item in [
        "If the temporary yolov8n.pt model is used, detections may not match the custom VisDrone classes well.",
        "After best.pt is added and the backend is restarted, the annotations should use the trained model classes.",
        "If an image/video has no detections, the output still displays, but without boxes.",
        "The backend still records counts and events even while creating annotated media.",
    ]:
        parts.append(bullet(item))
    return parts


def build_rule_engine_document() -> list[str]:
    parts: list[str] = [para("Urban Monitoring Rule Engine Documentation", "Title")]
    parts += [para("Project folder: C:\\Users\\USER\\Downloads\\urban-security-monitoring")]
    parts += [para("1. What Was Added", "Heading1")]
    parts += [
        para(
            "A full urban monitoring rule-engine layer was added on top of the existing YOLO detection, tracking, "
            "FastAPI backend, SQLite database, and Next.js frontend. The system now follows this pipeline: YOLO Detection "
            "to Tracking to Object History Buffer to Rule Engine to Alert Generator to Database Storage to Frontend Dashboard Feedback."
        )
    ]
    parts += [para("2. Current Processing Pipeline", "Heading1")]
    for item in [
        "YOLO detects urban objects such as pedestrian, people, bicycle, car, van, truck, tricycle, awning-tricycle, bus, and motor.",
        "The tracker assigns a stable object ID so the same object is not counted repeatedly across frames.",
        "The object history buffer stores centroid, bounding box, zone, timestamp, speed, movement direction, zone dwell time, and trajectory points.",
        "The rule engine evaluates security, traffic, safety, and emergency conditions using persistence thresholds.",
        "The alert generator stores structured alerts with analysis text and recommended action.",
        "The frontend dashboard and alerts page show alert cards, severity/type summaries, analysis feedback, and recommended action.",
    ]:
        parts.append(bullet(item))
    parts += [para("3. Files Changed Or Added", "Heading1")]
    for item in [
        "backend/config/monitoring_rules.json: editable zones and thresholds.",
        "backend/app/config.py: loads the rule configuration.",
        "backend/app/database.py: startup migration for new alert columns.",
        "backend/app/models.py: extended Alert table fields.",
        "backend/app/schemas.py: richer alert and analytics response models.",
        "backend/app/event_analysis.py: object history buffer and rule engine.",
        "backend/app/alerts.py: creates structured alert rows from rule candidates.",
        "backend/app/video_processor.py: connects tracking output to the rule engine.",
        "backend/app/main.py: new alert and analytics API endpoints.",
        "frontend/lib/api.ts: new alert and analytics types/functions.",
        "frontend/app/page.tsx: dashboard alert analytics and feedback panels.",
        "frontend/app/alerts/page.tsx: rich alert cards and expanded table.",
        "frontend/app/globals.css: styles for alert cards and feedback panels.",
    ]:
        parts.append(bullet(item))
    parts += [para("4. Rule Engine Alerts Implemented", "Heading1")]
    parts.append(table([
        ["Rule", "Alert Type", "Severity", "Persistence / Logic"],
        ["Restricted Zone Intrusion", "SECURITY", "HIGH", "Person remains inside restricted zone for more than configured seconds."],
        ["Wrong-Way Vehicle Movement", "TRAFFIC", "HIGH", "Vehicle moves against zone allowed_direction vector."],
        ["Illegal Parking / Stopped Vehicle", "TRAFFIC", "MEDIUM", "Vehicle stays nearly stationary inside no-parking zone."],
        ["Traffic Congestion", "TRAFFIC", "MEDIUM", "Vehicle count inside congestion zone exceeds threshold for configured duration."],
        ["Crowd Gathering", "SECURITY", "MEDIUM", "People count inside a zone exceeds threshold for configured duration."],
        ["Loitering", "SECURITY", "MEDIUM", "Person stays in same zone for a long time with low movement."],
        ["Pedestrian Near Moving Vehicle", "SAFETY", "HIGH", "Pedestrian centroid is too close to a moving vehicle."],
        ["Vehicle in Pedestrian Zone", "SAFETY", "HIGH", "Vehicle enters pedestrian-only zone."],
        ["Motorcycle or Tricycle on Sidewalk", "TRAFFIC", "MEDIUM", "motor, tricycle, or awning-tricycle enters sidewalk zone."],
        ["Possible Accident / Sudden Stop", "EMERGENCY", "CRITICAL", "Two vehicles overlap or come close and remain nearly stationary."],
    ]))
    parts += [para("5. Alert Table Fields", "Heading1")]
    for item in [
        "id: database primary key.",
        "timestamp/created_at: when the alert was stored.",
        "alert_type: SECURITY, TRAFFIC, SAFETY, or EMERGENCY for new rule-engine alerts.",
        "severity: HIGH, MEDIUM, or CRITICAL depending on rule.",
        "message: short user-facing warning.",
        "track_id: tracked object ID when applicable.",
        "class_name: object class associated with the alert.",
        "zone: polygon zone name associated with the rule.",
        "confidence: detector confidence when applicable.",
        "snapshot_path: reserved for future saved frame snapshot path.",
        "analysis_text: human-readable explanation of why the alert was generated.",
        "recommended_action: operational response guidance.",
        "status: active or resolved.",
    ]:
        parts.append(bullet(item))
    parts += [para("6. API Endpoints Added", "Heading1")]
    parts.append(code(
        "GET /alerts\n"
        "GET /alerts/latest\n"
        "GET /alerts/active\n"
        "POST /alerts/{id}/resolve\n"
        "GET /analytics/summary\n"
        "GET /analytics/zones\n"
        "GET /analytics/object-counts\n"
        "The same endpoints are also available under /api, for example /api/alerts/latest."
    ))
    parts += [para("7. How To Edit Alert Thresholds", "Heading1")]
    parts += [
        para("Open this file:"),
        code(r"C:\Users\USER\Downloads\urban-security-monitoring\backend\config\monitoring_rules.json"),
        para("Edit values under thresholds, then restart the backend. Examples:"),
        code(
            '"restricted_zone_seconds": 3.0\n'
            '"illegal_parking_seconds": 30.0\n'
            '"crowd_people_threshold": 15\n'
            '"alert_cooldown_seconds": 30.0'
        ),
    ]
    parts += [para("8. How To Edit Zone Coordinates", "Heading1")]
    parts += [
        para("In monitoring_rules.json, edit the zones array. Each zone uses pixel coordinates from the processed frame."),
        code(
            '{\n'
            '  "name": "restricted_zone",\n'
            '  "type": "restricted_zone",\n'
            '  "points": [[50, 50], [450, 50], [450, 350], [50, 350]]\n'
            '}'
        ),
        para("For wrong-way rules, vehicle_lane zones may also include allowed_direction such as [1, 0] for left-to-right movement."),
    ]
    parts += [para("9. Libraries And Why They Were Used", "Heading1")]
    parts.append(table([
        ["Library", "Used For", "Why Used Instead Of Alternatives"],
        ["Ultralytics YOLO", "Object detection from frames/video.", "Directly loads best.pt and handles YOLO preprocessing/postprocessing. Manual PyTorch inference would be slower to build."],
        ["DeepSORT / deep-sort-realtime", "Object identity tracking for real video.", "Provides appearance and motion-based IDs. Simpler centroid tracking is less robust for video."],
        ["Stable IoU tracker", "Ordered UAV frame batches.", "For small UAV frame objects from the same scene, overlap/position continuity can be more stable than appearance embeddings."],
        ["OpenCV", "Reading frames, writing annotated videos, drawing boxes, polygon tests.", "Pillow does not handle video processing and polygon point tests as directly."],
        ["NumPy", "Polygon and array operations.", "Required by OpenCV-style image processing."],
        ["FastAPI", "Backend REST API.", "Typed, fast, and integrates well with Pydantic models."],
        ["SQLAlchemy", "SQLite database models and queries.", "More maintainable than raw sqlite3 as tables evolve."],
        ["Pydantic", "Request/response schemas.", "Keeps API responses structured and documented."],
        ["Next.js and React", "Frontend dashboard and upload workflow.", "Gives clean routes and reusable UI components."],
        ["Native fetch/XMLHttpRequest", "API calls and upload progress.", "Avoids adding Axios because native browser APIs are enough."],
    ]))
    parts += [para("10. Why We Did Not Use Some Alternatives", "Heading1")]
    for item in [
        "A full message queue was not added because processing is still local and synchronous enough for development.",
        "PostgreSQL was not added because SQLite is simpler for local testing; PostgreSQL is a good production upgrade.",
        "A charting package was not added because current dashboard summaries are simple cards and CSS bars.",
        "A separate geospatial library was not added because polygon tests are frame-pixel based and OpenCV already provides pointPolygonTest.",
    ]:
        parts.append(bullet(item))
    parts += [para("11. How To Run Backend", "Heading1")]
    parts.append(code(
        r"cd C:\Users\USER\Downloads\urban-security-monitoring\backend" + "\n"
        r"..\.venv-win\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    ))
    parts += [para("12. How To Run Frontend", "Heading1")]
    parts.append(code(
        r"cd C:\Users\USER\Downloads\urban-security-monitoring\frontend" + "\n"
        "npm run build\n"
        "npm run start -- -p 3001 -H 127.0.0.1"
    ))
    parts += [para("13. Sample Test Scenarios", "Heading1")]
    for item in [
        "Restricted intrusion: define a restricted_zone over an area where pedestrians appear, then process at least several seconds of frames.",
        "Wrong-way movement: define vehicle_lane allowed_direction opposite to visible vehicle movement and process moving vehicle frames.",
        "Illegal parking: reduce illegal_parking_seconds temporarily to 3 seconds and process a stationary vehicle in no_parking_zone.",
        "Congestion: reduce congestion_vehicle_threshold temporarily and process frames with vehicles inside congestion_zone.",
        "Crowd: reduce crowd_people_threshold temporarily and process frames with several pedestrians inside the same zone.",
        "Loitering: reduce loitering_seconds temporarily and process a person staying in one zone.",
        "Pedestrian near vehicle: process frames where a pedestrian centroid is close to a moving vehicle centroid.",
        "Vehicle in pedestrian zone: draw pedestrian_zone over a visible vehicle area and process frames.",
        "Sidewalk vehicle: draw sidewalk_zone over a motor/tricycle area and process frames.",
        "Possible accident: reduce accident_stop_seconds and process two close or overlapping stationary vehicles.",
    ]:
        parts.append(bullet(item))
    parts += [para("14. Latest Verification", "Heading1")]
    for item in [
        "Backend Python files compiled successfully.",
        "Frontend npm run build completed successfully.",
        "GET /api/analytics/summary returned alert and object-count analytics.",
        "GET /alerts/latest returned structured alerts with analysis_text and recommended_action.",
        "A fresh processed frame batch generated SECURITY and SAFETY alerts from the new rule engine.",
    ]:
        parts.append(bullet(item))
    return parts


def build_complete_system_document() -> list[str]:
    parts: list[str] = [para("Complete Urban Security Monitoring System Documentation", "Title")]
    parts += [para("Project folder: C:\\Users\\USER\\Downloads\\urban-security-monitoring")]
    parts += [para("1. System Overview", "Heading1")]
    parts += [
        para(
            "The completed system is a local urban security and traffic monitoring application. It allows a user to upload "
            "one image, many ordered image frames, or a video. The backend processes the media with a trained YOLO model, "
            "tracks objects, draws annotated bounding boxes with stable object IDs, creates an annotated image or MP4 video, "
            "stores detections/events/alerts in SQLite, and sends structured analysis back to a Next.js dashboard."
        )
    ]
    parts += [para("2. Main Workflow", "Heading1")]
    for item in [
        "User opens the frontend at http://127.0.0.1:3001.",
        "User goes to the upload page and selects media.",
        "Frontend uploads files to the FastAPI backend and shows upload progress.",
        "Backend stores the upload as one media record. Multiple frames are treated as one frame-batch media item.",
        "User starts processing. Frontend shows frame-by-frame processing progress.",
        "YOLO detects objects on each frame.",
        "The tracker assigns object IDs so the same object is not counted once per frame.",
        "The backend draws labels such as ID 12 pedestrian 0.87 on the output frame.",
        "Multiple frames are written into an annotated MP4 video. One image is written into an annotated image.",
        "The rule engine checks zones and object history for security, traffic, safety, and emergency conditions.",
        "Structured alerts are stored with analysis feedback and recommended actions.",
        "Dashboard and alerts pages show counts, class breakdowns, latest alerts, analysis, and recommended action.",
    ]:
        parts.append(bullet(item))
    parts += [para("3. What We Built From Beginning To End", "Heading1")]
    for item in [
        "Inspected the existing frontend and backend folders.",
        "Confirmed the backend was FastAPI and the frontend was Next.js.",
        "Created and used a Windows Python environment named .venv-win.",
        "Installed backend dependencies needed for API, model inference, image/video handling, tracking, and database work.",
        "Downloaded a normal YOLO fallback model, yolov8n.pt, so the app could run before the trained best.pt was ready.",
        "Later placed the trained best.pt into backend/models/best.pt and restarted the backend so it became the active model.",
        "Updated backend model configuration so best.pt is preferred and yolov8n.pt remains a fallback.",
        "Added support for one image, many image frames, or a video upload.",
        "Added multi-frame processing so ordered frame images become an annotated MP4 video.",
        "Added YOLO annotated image/video display on the frontend upload page.",
        "Added upload progress and processing progress indicators.",
        "Added a recovery tool that loads an already processed media ID without reprocessing.",
        "Changed generic people/vehicle counts to the actual trained classes: pedestrian, people, bicycle, car, van, truck, tricycle, awning-tricycle, bus, and motor.",
        "Changed dashboard counts from raw frame detections to unique tracked objects, so the same object is not counted once per frame.",
        "Added stable object ID labels to annotated media.",
        "Improved tracking for ordered UAV frames using a stable IoU tracker and kept DeepSORT available for real video.",
        "Built a richer dashboard inspired by the user's mockup.",
        "Added the full urban monitoring rule engine with zones, thresholds, object history, alert persistence, cooldowns, analysis text, and recommended actions.",
        "Generated multiple Word documents documenting the system, restart guide, annotated display, and rule engine.",
    ]:
        parts.append(bullet(item))
    parts += [para("4. Frontend", "Heading1")]
    parts += [
        para(
            "The frontend is a Next.js application. It is the part the user sees. It provides the sidebar navigation, "
            "dashboard overview, upload workflow, live monitoring placeholder, alerts page, and event history page."
        )
    ]
    parts += [para("Frontend Pages", "Heading2")]
    for item in [
        "Dashboard Overview: operations dashboard with unique object counts, class breakdown, recent events, alert severity/type summaries, zone activity, analysis feedback, and recommended action cards.",
        "Video Upload: accepts videos, one image, or many frame images; shows upload progress, processing progress, YOLO annotated result, class counts, JSON result, and load-existing-result tool.",
        "Alerts: shows alert cards with severity, type, message, track ID, object class, zone, analysis feedback, recommended action, and status.",
        "Event History: shows stored event records from backend processing.",
        "Live Monitoring: placeholder page for future camera or RTSP feed integration.",
    ]:
        parts.append(bullet(item))
    parts += [para("Important Frontend Files", "Heading2")]
    for item in [
        "frontend/app/layout.tsx: shared app layout and sidebar navigation.",
        "frontend/app/page.tsx: dashboard overview and alert feedback panels.",
        "frontend/app/upload/UploadClient.tsx: upload, progress, processing, result display, and stored result loading.",
        "frontend/app/alerts/page.tsx: rich alert cards and alert table.",
        "frontend/app/events/page.tsx: event history table.",
        "frontend/lib/api.ts: all API calls and TypeScript response types.",
        "frontend/app/globals.css: styling for dashboard, upload workflow, progress bars, alert cards, and responsive layout.",
    ]:
        parts.append(bullet(item))
    parts += [para("5. Backend", "Heading1")]
    parts += [
        para(
            "The backend is a FastAPI application. It receives uploads, stores files, runs YOLO, tracks objects, writes "
            "annotated media, analyzes events, stores database records, and exposes API endpoints for the frontend."
        )
    ]
    parts += [para("Important Backend Files", "Heading2")]
    for item in [
        "backend/app/main.py: FastAPI app, upload/process routes, dashboard, alerts, analytics, and progress endpoints.",
        "backend/app/config.py: paths, model configuration, class groups, thresholds, and monitoring rule config loading.",
        "backend/app/detection.py: loads YOLO and returns detection boxes/classes/confidence; draws boxes and track labels.",
        "backend/app/tracking.py: DeepSORT wrapper and stable IoU tracker for frame batches.",
        "backend/app/video_processor.py: reads media, runs detection/tracking/rule engine, writes annotated output, and stores database rows.",
        "backend/app/event_analysis.py: object history buffer and urban monitoring rule engine.",
        "backend/app/alerts.py: creates structured alert records.",
        "backend/app/models.py: SQLAlchemy database tables.",
        "backend/app/schemas.py: Pydantic API response schemas.",
        "backend/app/database.py: SQLite connection and startup migration.",
        "backend/config/monitoring_rules.json: editable polygon zones and alert thresholds.",
    ]:
        parts.append(bullet(item))
    parts += [para("6. Model Handling", "Heading1")]
    parts += [
        para("The active trained model is stored here:"),
        code(r"C:\Users\USER\Downloads\urban-security-monitoring\backend\models\best.pt"),
        para("The fallback model is stored here:"),
        code(r"C:\Users\USER\Downloads\urban-security-monitoring\backend\models\yolov8n.pt"),
        para(
            "The backend tries to load best.pt first. If it is missing or cannot load, the fallback YOLO model can keep "
            "the app running for testing. The final trained model has the expected 10 urban monitoring classes."
        ),
    ]
    parts += [para("7. Detection Classes", "Heading1")]
    parts.append(table([
        ["Class ID", "Class Name", "Meaning"],
        [0, "pedestrian", "Walking person."],
        [1, "people", "Person-like class for harder-to-separate people."],
        [2, "bicycle", "Non-motor vehicle."],
        [3, "car", "Main vehicle class."],
        [4, "van", "Larger passenger or commercial vehicle."],
        [5, "truck", "Heavy or commercial vehicle."],
        [6, "tricycle", "Three-wheeled vehicle."],
        [7, "awning-tricycle", "Covered three-wheeled vehicle."],
        [8, "bus", "Public transport or large passenger vehicle."],
        [9, "motor", "Motorcycle or motorbike."],
    ]))
    parts += [para("8. Tracking", "Heading1")]
    parts += [
        para(
            "Tracking is needed because object detection happens frame by frame. Without tracking, the same person in 30 "
            "frames can be counted as 30 detections. Tracking gives that object an ID so the system can count it once and "
            "follow its movement over time."
        ),
        para(
            "DeepSORT is used for real video because it combines motion and appearance information. For ordered UAV frame "
            "batches, a stable IoU tracker is used because small objects in fixed-scene UAV frames can be more consistently "
            "matched by position and overlap than by appearance embeddings."
        ),
    ]
    parts += [para("9. Unique Object Counting", "Heading1")]
    parts += [
        para(
            "The system still stores raw per-frame detections internally, because they are useful for drawing boxes and "
            "debugging. However, user-facing counts now use unique tracked objects. This means one object across many frames "
            "is counted once, not once per frame."
        )
    ]
    parts += [para("10. Annotated Output", "Heading1")]
    for item in [
        "Single image upload produces an annotated image.",
        "Multiple frame upload produces an annotated MP4 video.",
        "Video upload produces an annotated MP4 video.",
        "Annotated labels include object ID, class name, and confidence.",
        "The frontend displays the annotated result in the YOLO Annotated Result panel.",
    ]:
        parts.append(bullet(item))
    parts += [para("11. Progress Feedback", "Heading1")]
    for item in [
        "Upload progress shows browser upload progress while files are sent to backend.",
        "Processing progress shows how many frames have been processed out of the total.",
        "A load-existing-result box lets the user type a media ID and load a completed result without reprocessing.",
    ]:
        parts.append(bullet(item))
    parts += [para("12. Rule Engine", "Heading1")]
    parts += [
        para(
            "The rule engine is in event_analysis.py. It uses object history, zone membership, movement direction, speed, "
            "time spent in zones, and cooldown rules to create meaningful alerts rather than single-frame warnings."
        )
    ]
    parts.append(table([
        ["Rule", "Type", "Severity"],
        ["Restricted Zone Intrusion", "SECURITY", "HIGH"],
        ["Wrong-Way Vehicle Movement", "TRAFFIC", "HIGH"],
        ["Illegal Parking / Stopped Vehicle", "TRAFFIC", "MEDIUM"],
        ["Traffic Congestion", "TRAFFIC", "MEDIUM"],
        ["Crowd Gathering", "SECURITY", "MEDIUM"],
        ["Loitering", "SECURITY", "MEDIUM"],
        ["Pedestrian Near Moving Vehicle", "SAFETY", "HIGH"],
        ["Vehicle in Pedestrian Zone", "SAFETY", "HIGH"],
        ["Motorcycle or Tricycle on Sidewalk", "TRAFFIC", "MEDIUM"],
        ["Possible Accident / Sudden Stop", "EMERGENCY", "CRITICAL"],
    ]))
    parts += [para("13. Object History Buffer", "Heading1")]
    for item in [
        "track_id",
        "class_name",
        "confidence",
        "bounding box",
        "centroid position",
        "zone name",
        "timestamp",
        "movement direction",
        "estimated speed",
        "time spent in each zone",
        "trajectory points",
    ]:
        parts.append(bullet(item))
    parts += [para("14. Alert Storage", "Heading1")]
    for item in [
        "id",
        "created_at timestamp",
        "alert_type",
        "severity",
        "message",
        "track_id",
        "class_name",
        "zone",
        "confidence",
        "snapshot_path reserved for future frame snapshots",
        "analysis_text",
        "recommended_action",
        "status active or resolved",
    ]:
        parts.append(bullet(item))
    parts += [para("15. API Endpoints", "Heading1")]
    parts.append(code(
        "GET /api/dashboard\n"
        "POST /api/media/upload\n"
        "POST /api/videos/{id}/process\n"
        "GET /api/videos/{id}/progress\n"
        "GET /api/videos/{id}/result\n"
        "GET /api/alerts\n"
        "GET /api/alerts/latest\n"
        "GET /api/alerts/active\n"
        "POST /api/alerts/{id}/resolve\n"
        "GET /api/analytics/summary\n"
        "GET /api/analytics/zones\n"
        "GET /api/analytics/object-counts\n"
        "Non-/api aliases also exist for alert and analytics endpoints."
    ))
    parts += [para("16. Configuration", "Heading1")]
    parts += [
        para("Edit thresholds and zones here:"),
        code(r"C:\Users\USER\Downloads\urban-security-monitoring\backend\config\monitoring_rules.json"),
        para("After editing the JSON file, restart the backend."),
    ]
    parts += [para("17. Libraries Used And Why", "Heading1")]
    parts.append(table([
        ["Library", "Purpose", "Reason"],
        ["FastAPI", "Backend API", "Typed and efficient REST API framework."],
        ["Uvicorn", "Backend server", "Runs FastAPI locally on Windows."],
        ["SQLAlchemy", "Database models and queries", "Cleaner and safer than raw SQLite statements."],
        ["SQLite", "Development database", "Simple local database with no server setup."],
        ["Pydantic", "API schemas", "Validates and documents response structures."],
        ["python-multipart", "File upload support", "Required by FastAPI for multipart form uploads."],
        ["Ultralytics YOLO", "Object detection", "Loads best.pt directly and handles YOLO inference."],
        ["Torch/TorchVision", "YOLO runtime", "Required by Ultralytics model inference."],
        ["OpenCV", "Image/video processing", "Reads frames, writes videos, draws boxes, tests polygons."],
        ["NumPy", "Array and geometry operations", "Works with OpenCV frame and polygon arrays."],
        ["deep-sort-realtime", "DeepSORT tracking", "Provides stable identities for real video tracking."],
        ["Next.js", "Frontend app", "Provides routing, pages, build/start flow."],
        ["React", "Frontend components", "Reusable dashboard and upload UI."],
        ["TypeScript", "Frontend type safety", "Catches API and UI shape mistakes during build."],
        ["XMLHttpRequest", "Upload progress", "Browser API that exposes upload progress events."],
    ]))
    parts += [para("18. Alternatives Not Used", "Heading1")]
    for item in [
        "Flask was not used because FastAPI gives better typing and validation for this API.",
        "Raw PyTorch inference was not used because Ultralytics YOLO already handles model loading and postprocessing.",
        "Raw sqlite3 was not used because SQLAlchemy makes schema and query work cleaner.",
        "Axios was not added because native fetch and XMLHttpRequest already cover API calls and upload progress.",
        "A charting library was not added because CSS cards and bars are enough for the current dashboard.",
        "PostgreSQL was not used because SQLite is simpler for local development; PostgreSQL is a future production option.",
    ]:
        parts.append(bullet(item))
    parts += [para("19. How To Run Backend", "Heading1")]
    parts.append(code(
        r"cd C:\Users\USER\Downloads\urban-security-monitoring\backend" + "\n"
        r"..\.venv-win\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    ))
    parts += [para("20. How To Run Frontend", "Heading1")]
    parts.append(code(
        r"cd C:\Users\USER\Downloads\urban-security-monitoring\frontend" + "\n"
        "npm run build\n"
        "npm run start -- -p 3001 -H 127.0.0.1"
    ))
    parts += [para("21. Verification Completed", "Heading1")]
    for item in [
        "Frontend build completed successfully.",
        "Backend Python compile checks completed successfully.",
        "Backend is running on http://127.0.0.1:8000.",
        "Frontend is running on http://127.0.0.1:3001.",
        "Latest alerts endpoint returns analysis text and recommended action.",
        "Dashboard contains the Analysis Feedback section.",
        "Multiple frame uploads produce MP4 output.",
        "Unique object counting is used for displayed counts.",
    ]:
        parts.append(bullet(item))
    return parts


def main() -> None:
    full_path = ROOT / "Urban_Security_Monitoring_System_Documentation.docx"
    restart_path = ROOT / "Restart_Guide_After_Adding_best_pt.docx"
    annotation_path = ROOT / "Annotated_Result_Display_Guide.docx"
    rule_engine_path = ROOT / "Urban_Monitoring_Rule_Engine_Documentation.docx"
    complete_path = ROOT / "Complete_Urban_Security_Monitoring_System_Documentation.docx"
    write_docx(full_path, build_full_document())
    write_docx(restart_path, build_restart_document())
    write_docx(annotation_path, build_annotation_document())
    write_docx(rule_engine_path, build_rule_engine_document())
    write_docx(complete_path, build_complete_system_document())
    print(full_path)
    print(restart_path)
    print(annotation_path)
    print(rule_engine_path)
    print(complete_path)


if __name__ == "__main__":
    main()
