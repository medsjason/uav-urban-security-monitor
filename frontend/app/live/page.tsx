import { getLivePlaceholder } from "../../lib/api";

export default async function LivePage() {
  let result;
  let error = "";
  try {
    result = await getLivePlaceholder();
  } catch (err) {
    error = err instanceof Error ? err.message : "Could not reach live endpoint.";
  }

  return (
    <div className="stack">
      <div className="page-header">
        <h1>Live Monitoring</h1>
        <p>Placeholder for RTSP, USB, or network camera processing. The backend route is already scaffolded.</p>
      </div>

      <div className="video-box">Live camera stream area</div>

      <div className="panel">
        <h2>Live Processing Endpoint</h2>
        <div className="code">{error || JSON.stringify(result, null, 2)}</div>
      </div>
    </div>
  );
}
