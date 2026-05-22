import { UploadClient } from "./UploadClient";

export default function UploadPage() {
  return (
    <div className="stack">
      <div className="page-header">
        <h1>Media Upload and Processing</h1>
        <p>Upload a UAV video or ordered image frames, then run YOLO detection, tracking, and event analysis.</p>
      </div>
      <UploadClient />
    </div>
  );
}
