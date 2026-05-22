export type EventRow = {
  id: number;
  video_id: number;
  event_type: string;
  description: string;
  severity: string;
  frame_number: number;
  timestamp: number;
};

export type AlertRow = {
  id: number;
  event_id: number | null;
  alert_type: string;
  severity: string;
  message: string;
  created_at: string;
  acknowledged: boolean;
  track_id: number | null;
  class_name: string | null;
  zone: string | null;
  confidence: number | null;
  snapshot_path: string | null;
  analysis_text: string | null;
  recommended_action: string | null;
  status: string;
  rule_key: string | null;
};

export type DashboardSummary = {
  total_detections: number;
  people_count: number;
  vehicle_count: number;
  class_counts: Record<string, number>;
  active_alerts: number;
  recent_events: EventRow[];
  alerts_by_severity: Record<string, number>;
  alerts_by_type: Record<string, number>;
  latest_alerts: AlertRow[];
};

export type AnalyticsSummary = {
  total_detections: number;
  active_tracked_objects: number;
  total_alerts: number;
  active_alerts: number;
  alerts_by_severity: Record<string, number>;
  alerts_by_type: Record<string, number>;
  object_counts: Record<string, number>;
};

export type ZoneAnalytics = {
  zone_counts: Record<string, Record<string, number>>;
  configured_zones: Array<Record<string, unknown>>;
};

export type VideoRow = {
  id: number;
  filename: string;
  upload_time: string;
  status: string;
};

export type UploadResponse = {
  video: VideoRow;
  upload_path: string;
};

export type ProcessResponse = {
  video_id: number;
  filename: string;
  status: string;
  frames_processed: number;
  fps: number;
  detections: number;
  tracks: number;
  events: number;
  alerts: number;
  model_used: string;
  tracker_used: string;
  allowed_classes: string[];
  class_counts: Record<string, number>;
  output_url: string | null;
  output_media_type: "image" | "video" | null;
  event_counts: Record<string, number>;
  notes: string[];
};

export type ProcessingProgress = {
  video_id: number;
  status: string;
  current_frame: number;
  total_frames: number;
  percent: number;
  message: string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000/api";
export const API_ORIGIN = API_BASE.replace(/\/api\/?$/, "");

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store"
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function getDashboardSummary() {
  return fetchJson<DashboardSummary>("/dashboard");
}

export async function getAlerts() {
  return fetchJson<AlertRow[]>("/alerts");
}

export async function getLatestAlerts() {
  return fetchJson<AlertRow[]>("/alerts/latest");
}

export async function getActiveAlerts() {
  return fetchJson<AlertRow[]>("/alerts/active");
}

export async function resolveAlert(alertId: number) {
  return fetchJson<AlertRow>(`/alerts/${alertId}/resolve`, { method: "POST" });
}

export async function getAnalyticsSummary() {
  return fetchJson<AnalyticsSummary>("/analytics/summary");
}

export async function getZoneAnalytics() {
  return fetchJson<ZoneAnalytics>("/analytics/zones");
}

export async function getObjectCounts() {
  return fetchJson<Record<string, number>>("/analytics/object-counts");
}

export async function getEvents() {
  return fetchJson<EventRow[]>("/events");
}

export async function getVideos() {
  return fetchJson<VideoRow[]>("/videos");
}

export async function getLivePlaceholder() {
  return fetchJson<{ status: string; message: string; source: string }>("/live/process", {
    method: "POST"
  });
}

export async function uploadMedia(files: File[]) {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  const response = await fetch(`${API_BASE}/media/upload`, { method: "POST", body: form });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json() as Promise<UploadResponse>;
}

export function uploadMediaWithProgress(files: File[], onProgress: (percent: number) => void) {
  return new Promise<UploadResponse>((resolve, reject) => {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    const request = new XMLHttpRequest();
    request.open("POST", `${API_BASE}/media/upload`);
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    request.onload = () => {
      if (request.status >= 200 && request.status < 300) {
        onProgress(100);
        resolve(JSON.parse(request.responseText) as UploadResponse);
        return;
      }
      reject(new Error(request.responseText || `Upload failed: ${request.status}`));
    };
    request.onerror = () => reject(new Error("Upload failed because the browser could not reach the backend."));
    request.send(form);
  });
}

export async function uploadVideo(file: File) {
  return uploadMedia([file]);
}

export async function processVideo(videoId: number) {
  return fetchJson<ProcessResponse>(`/videos/${videoId}/process`, { method: "POST" });
}

export async function getVideoResult(videoId: number) {
  return fetchJson<ProcessResponse>(`/videos/${videoId}/result`);
}

export async function getProcessingProgress(videoId: number) {
  return fetchJson<ProcessingProgress>(`/videos/${videoId}/progress`);
}
