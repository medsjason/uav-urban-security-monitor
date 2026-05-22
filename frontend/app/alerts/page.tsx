import { getAlerts, type AlertRow } from "../../lib/api";
import { StatusBadge } from "../../components/StatusBadge";

export default async function AlertsPage() {
  let alerts: AlertRow[] = [];
  let error = "";
  try {
    alerts = await getAlerts();
  } catch (err) {
    error = err instanceof Error ? err.message : "Could not reach backend.";
  }

  return (
    <div className="stack">
      <div className="page-header">
        <h1>Alerts</h1>
        <p>Rule-engine alerts with analysis feedback, tracked object context, and recommended actions.</p>
      </div>

      <section className="alert-card-grid">
        {alerts.slice(0, 6).map((alert) => (
          <article className="alert-card" key={alert.id}>
            <div className="alert-card-top">
              <StatusBadge value={alert.severity} />
              <strong>{alert.alert_type}</strong>
            </div>
            <h3>{alert.message}</h3>
            <p>{alert.analysis_text ?? "No analysis text recorded."}</p>
            <div className="recommendation-box">
              <span>Recommended action</span>
              <p>{alert.recommended_action ?? "Review this alert and decide whether to escalate."}</p>
            </div>
            <div className="alert-meta-line">
              <span>Track {alert.track_id ?? "-"}</span>
              <span>{alert.class_name ?? "unknown"}</span>
              <span>{alert.zone ?? "no zone"}</span>
              <span>{alert.status}</span>
            </div>
          </article>
        ))}
      </section>

      <section className="panel">
        <h2>Alert Table</h2>
        {error ? <div>{error}</div> : null}
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Alert Type</th>
                <th>Severity</th>
                <th>Created</th>
                <th>Track</th>
                <th>Class</th>
                <th>Zone</th>
                <th>Status</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {alerts.map((alert) => (
                <tr key={alert.id}>
                  <td>{alert.alert_type}</td>
                  <td><StatusBadge value={alert.severity} /></td>
                  <td>{new Date(alert.created_at).toLocaleString()}</td>
                  <td>{alert.track_id ?? "-"}</td>
                  <td>{alert.class_name ?? "-"}</td>
                  <td>{alert.zone ?? "-"}</td>
                  <td><StatusBadge value={alert.status ?? (alert.acknowledged ? "resolved" : "active")} /></td>
                  <td>{alert.message}</td>
                </tr>
              ))}
              {alerts.length === 0 && (
                <tr>
                  <td colSpan={8}>No alerts available yet.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
