Place your trained YOLO model here as:

`backend/models/best.pt`

The backend first tries to load `best.pt` from this folder.
If it is not present, it automatically falls back to `yolov8n.pt`.

This lets the system run immediately during development while still making it easy to replace the temporary model
with your final trained UAV detection model later.
