"use client";

import { useState } from "react";
import {
  API_ORIGIN,
  getProcessingProgress,
  getVideoResult,
  processVideo,
  uploadMediaWithProgress,
  type ProcessResponse,
  type ProcessingProgress,
  type UploadResponse
} from "../../lib/api";

export function UploadClient() {
  const [files, setFiles] = useState<File[]>([]);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [processResult, setProcessResult] = useState<ProcessResponse | null>(null);
  const [status, setStatus] = useState("Choose a UAV video or one/more image frames to upload.");
  const [busy, setBusy] = useState(false);
  const [resultMediaId, setResultMediaId] = useState("");
  const [uploadPercent, setUploadPercent] = useState(0);
  const [processingProgress, setProcessingProgress] = useState<ProcessingProgress | null>(null);
  const selectedFileLabel = files.length === 0 ? "No file selected" : files.length === 1 ? files[0].name : `${files.length} frames selected`;
  const outputSrc = processResult?.output_url ? `${API_ORIGIN}${processResult.output_url}?v=${processResult.video_id}-${processResult.frames_processed}` : "";
  const mediaMode = files.length === 0 ? "Waiting" : files.length === 1 && files[0].type.startsWith("video/") ? "Video" : files.length === 1 ? "Single image" : "Frame sequence";

  async function handleUpload() {
    if (files.length === 0) {
      setStatus("Select a video or image frame files first.");
      return;
    }
    setBusy(true);
    setUploadPercent(0);
    setProcessingProgress(null);
    setStatus(`Uploading ${files.length === 1 ? "media file" : `${files.length} image frames`}...`);
    try {
      const result = await uploadMediaWithProgress(files, setUploadPercent);
      setUploadResult(result);
      setProcessResult(null);
      setStatus(`Uploaded media ${result.video.id}. Ready to process.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleProcess() {
    if (!uploadResult) {
      setStatus("Upload media before processing.");
      return;
    }
    setBusy(true);
    setStatus("Processing with YOLO detection, tracking, and event analysis. This can take time.");
    setProcessingProgress({
      video_id: uploadResult.video.id,
      status: "processing",
      current_frame: 0,
      total_frames: files.length,
      percent: 0,
      message: "Starting YOLO processing."
    });
    const progressTimer = window.setInterval(async () => {
      try {
        const progress = await getProcessingProgress(uploadResult.video.id);
        setProcessingProgress(progress);
        setStatus(progress.message);
      } catch {
        // The process endpoint can start before the first progress record exists.
      }
    }, 1500);
    try {
      const result = await processVideo(uploadResult.video.id);
      setProcessResult(result);
      setStatus(`Processing finished for media ${result.video_id}.`);
      setProcessingProgress({
        video_id: result.video_id,
        status: result.status,
        current_frame: result.frames_processed,
        total_frames: result.frames_processed,
        percent: 100,
        message: "Processing complete."
      });
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Processing failed.");
    } finally {
      window.clearInterval(progressTimer);
      setBusy(false);
    }
  }

  async function handleLoadResult() {
    const mediaId = Number(resultMediaId);
    if (!Number.isInteger(mediaId) || mediaId <= 0) {
      setStatus("Enter a valid processed media ID, for example 7.");
      return;
    }
    setBusy(true);
    setStatus(`Loading stored result for media ${mediaId}...`);
    try {
      const result = await getVideoResult(mediaId);
      setProcessResult(result);
      setProcessingProgress({
        video_id: result.video_id,
        status: result.status,
        current_frame: result.frames_processed,
        total_frames: result.frames_processed,
        percent: 100,
        message: "Loaded stored processed result."
      });
      setUploadResult({
        video: {
          id: result.video_id,
          filename: result.filename,
          upload_time: new Date().toISOString(),
          status: result.status
        },
        upload_path: result.filename
      });
      setStatus(`Loaded stored annotated result for media ${mediaId}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not load stored media result.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <div className="upload-workbench">
        <label className="dropzone">
          <span className="dropzone-title">Select UAV media</span>
          <span className="dropzone-copy">Choose one image, multiple ordered frames, or a video file.</span>
          <span className="dropzone-file">{selectedFileLabel}</span>
          <input
            type="file"
            accept="video/*,image/*"
            multiple
            onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
          />
        </label>
        <div className="action-strip">
          <button className="button" onClick={handleUpload} disabled={busy}>
            Upload Media
          </button>
          <button className="button secondary" onClick={handleProcess} disabled={busy || !uploadResult}>
            Start Processing
          </button>
        </div>
      </div>

      <div className="panel recover-panel">
        <h2>Load Existing Processed Result</h2>
        <div className="recover-row">
          <input
            className="input"
            value={resultMediaId}
            onChange={(event) => setResultMediaId(event.target.value)}
            placeholder="Enter media ID, for example 7"
            inputMode="numeric"
          />
          <button className="button secondary" onClick={handleLoadResult} disabled={busy}>
            Load Result
          </button>
        </div>
      </div>

      <div className="panel status-panel">
        <h2>Workflow Status</h2>
        <div>{status}</div>
        <div className="progress-stack">
          <div className="progress-line">
            <div className="progress-label">
              <span>Upload progress</span>
              <strong>{uploadPercent}%</strong>
            </div>
            <div className="progress-track">
              <div className="progress-fill upload-progress-fill" style={{ width: `${uploadPercent}%` }} />
            </div>
          </div>
          <div className="progress-line">
            <div className="progress-label">
              <span>Processing progress</span>
              <strong>{processingProgress ? `${processingProgress.percent}%` : "0%"}</strong>
            </div>
            <div className="progress-track">
              <div className="progress-fill process-progress-fill" style={{ width: `${processingProgress?.percent ?? 0}%` }} />
            </div>
            <div className="progress-detail">
              {processingProgress
                ? `${processingProgress.current_frame} of ${processingProgress.total_frames || "?"} frames · ${processingProgress.status}`
                : "Waiting for processing to start"}
            </div>
          </div>
        </div>
      </div>

      <div className="grid cards">
        <div className="card">
          <div className="metric-label">Uploaded Media ID</div>
          <div className="metric-value">{uploadResult?.video.id ?? "-"}</div>
        </div>
        <div className="card">
          <div className="metric-label">Unique Objects</div>
          <div className="metric-value">{processResult?.detections ?? "-"}</div>
        </div>
        <div className="card">
          <div className="metric-label">Object Tracks</div>
          <div className="metric-value">{processResult?.tracks ?? "-"}</div>
        </div>
        <div className="card">
          <div className="metric-label">Alerts</div>
          <div className="metric-value">{processResult?.alerts ?? "-"}</div>
        </div>
      </div>

      <div className="upload-insight-grid">
        <section className="panel pipeline-panel">
          <h2>Processing Pipeline</h2>
          <div className="pipeline-steps">
            <div className={`pipeline-step ${files.length ? "active" : ""}`}>
              <span>1</span>
              <div>
                <strong>Media selected</strong>
                <p>{mediaMode}: {selectedFileLabel}</p>
              </div>
            </div>
            <div className={`pipeline-step ${uploadResult ? "active" : ""}`}>
              <span>2</span>
              <div>
                <strong>Backend upload</strong>
                <p>{uploadResult ? `Stored as media ${uploadResult.video.id}` : "Waiting for upload"}</p>
              </div>
            </div>
            <div className={`pipeline-step ${processResult ? "active" : ""}`}>
              <span>3</span>
              <div>
                <strong>YOLO annotation</strong>
                <p>{processResult ? `${processResult.frames_processed} frames processed` : "Run processing to draw boxes and labels"}</p>
              </div>
            </div>
          </div>
        </section>

        <section className="panel output-routing-panel">
          <h2>Output Preview Route</h2>
          <div className="route-card">
            <span>Input type</span>
            <strong>{mediaMode}</strong>
          </div>
          <div className="route-card">
            <span>Annotated output</span>
            <strong>{processResult?.output_media_type ?? "Not generated yet"}</strong>
          </div>
          <div className="route-card">
            <span>Model used</span>
            <strong>{processResult?.model_used ?? "YOLO ready"}</strong>
          </div>
        </section>
      </div>

      <div className="panel result-panel">
        <h2>YOLO Annotated Result</h2>
        {outputSrc && processResult?.output_media_type === "image" ? (
          <img className="annotated-media" src={outputSrc} alt="YOLO annotated detection result" />
        ) : null}
        {outputSrc && processResult?.output_media_type === "video" ? (
          <video key={outputSrc} className="annotated-media" src={outputSrc} controls muted playsInline preload="metadata" />
        ) : null}
        {!outputSrc ? <div className="empty-preview">Process an upload to see bounding boxes and labels here.</div> : null}
      </div>

      {processResult ? (
        <div className="panel">
          <h2>Unique Object Counts</h2>
          <div className="class-count-grid">
            {Object.entries(processResult.class_counts).length > 0 ? (
              Object.entries(processResult.class_counts).map(([className, count]) => (
                <div className="class-pill" key={className}>
                  <span>{className}</span>
                  <strong>{count}</strong>
                </div>
              ))
            ) : (
              <div className="empty-preview">No detected classes for this media.</div>
            )}
          </div>
        </div>
      ) : null}

      <div className="panel">
        <h2>Processed Result JSON</h2>
        <div className="code">{processResult ? JSON.stringify(processResult, null, 2) : "No processed result yet."}</div>
      </div>
    </div>
  );
}
