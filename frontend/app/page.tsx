import { getDashboardSummary, type DashboardSummary } from "../lib/api";
import { StatusBadge } from "../components/StatusBadge";

const monitoredClasses = [
  { name: "pedestrian", label: "Pedestrian", color: "#4da3ff" },
  { name: "people", label: "People", color: "#45c6a3" },
  { name: "bicycle", label: "Bicycle", color: "#9b7cff" },
  { name: "car", label: "Car", color: "#7a68e8" },
  { name: "van", label: "Van", color: "#e85d37" },
  { name: "truck", label: "Truck", color: "#f5a623" },
  { name: "tricycle", label: "Tricycle", color: "#e6c84f" },
  { name: "awning-tricycle", label: "Awning tricycle", color: "#ff7aa8" },
  { name: "bus", label: "Bus", color: "#35d0ba" },
  { name: "motor", label: "Motor", color: "#8a949e" }
];

const zonePoints = [
  { label: "Zone B", type: "intrusion", x: 38, y: 36, color: "#ff5d6c" },
  { label: "Main St", type: "congestion", x: 52, y: 62, color: "#4da3ff" },
  { label: "Plaza A", type: "crowd", x: 74, y: 48, color: "#f5a623" },
  { label: "UAV coverage", type: "scan", x: 92, y: 42, color: "#4da3ff" }
];

function formatNumber(value: number) {
  return new Intl.NumberFormat("en-US").format(value);
}

function eventTime(event: { timestamp: number }) {
  const baseHour = 14;
  const minutes = Math.floor(event.timestamp / 60) % 60;
  return `${baseHour}:${String(minutes).padStart(2, "0")}`;
}

function classValue(summary: DashboardSummary | undefined, name: string) {
  return summary?.class_counts?.[name] ?? 0;
}

export default async function DashboardPage() {
  let summary: DashboardSummary | undefined;
  let error = "";
  try {
    summary = await getDashboardSummary();
  } catch (err) {
    error = err instanceof Error ? err.message : "Could not reach backend.";
  }

  const classRows = monitoredClasses.map((item) => ({
    ...item,
    count: classValue(summary, item.name)
  }));
  const maxClassCount = Math.max(1, ...classRows.map((item) => item.count));
  const recentEvents = summary?.recent_events ?? [];
  const eventRows = recentEvents.slice(0, 5);
  const alertRows = recentEvents.slice(0, 6);

  return (
    <div className="dashboard-shell">
      <div className="dashboard-title">
        <p>Urban Security Monitoring System</p>
        <h1>Operations Dashboard</h1>
        <span>Unique tracked objects, monitored classes, events, alerts, and zone activity.</span>
      </div>

      {error ? <div className="panel">{error}</div> : null}

      <div className="dashboard-kpis" aria-label="Dashboard metrics">
        <section className="kpi-card">
          <span>Total unique objects</span>
          <strong>{formatNumber(summary?.total_detections ?? 0)}</strong>
          <em>counted once per tracked object</em>
        </section>
        <section className="kpi-card">
          <span>Pedestrians</span>
          <strong>{formatNumber(summary?.people_count ?? 0)}</strong>
          <em>pedestrian + people</em>
        </section>
        <section className="kpi-card">
          <span>Vehicles</span>
          <strong>{formatNumber(summary?.vehicle_count ?? 0)}</strong>
          <em>8 vehicle classes</em>
        </section>
        <section className="kpi-card alert-kpi">
          <span>Active alerts</span>
          <strong>{formatNumber(summary?.active_alerts ?? 0)}</strong>
          <em>security, traffic, safety</em>
        </section>
      </div>

      <div className="dashboard-grid">
        <section className="dashboard-panel recent-panel">
          <div className="panel-heading">
            <h2>Recent Events</h2>
            <span>{eventRows.length ? `${eventRows.length} latest` : "waiting for processed media"}</span>
          </div>
          <div className="event-stream">
            {eventRows.map((event) => (
              <article className="event-item" key={event.id}>
                <div>
                  <h3>{event.description}</h3>
                  <p>Frame {event.frame_number} · {event.event_type}</p>
                </div>
                <div className="event-meta">
                  <strong>{eventTime(event)}</strong>
                  <StatusBadge value={event.severity} />
                </div>
              </article>
            ))}
            {eventRows.length === 0 ? (
              <div className="empty-state">No events yet. Upload and process UAV frames or video to populate this area.</div>
            ) : null}
          </div>
        </section>

        <section className="dashboard-panel analytics-panel">
          <div className="panel-heading">
            <h2>Class Breakdown</h2>
            <span>YOLO monitored classes</span>
          </div>
          <div className="bar-list">
            {classRows.map((item) => (
              <div className="bar-row" key={item.name}>
                <span>{item.label}</span>
                <div className="bar-track">
                  <div
                    className="bar-fill"
                    style={{
                      width: `${Math.max(4, (item.count / maxClassCount) * 100)}%`,
                      backgroundColor: item.color
                    }}
                  />
                </div>
                <strong>{formatNumber(item.count)}</strong>
              </div>
            ))}
          </div>
        </section>

        <section className="dashboard-panel zone-panel">
          <div className="panel-heading">
            <h2>Zone Activity</h2>
            <span>coverage and event points</span>
          </div>
          <div className="zone-map" aria-label="Zone activity map">
            {zonePoints.map((point) => (
              <div
                className={`zone-point zone-${point.type}`}
                key={point.label}
                style={{ left: `${point.x}%`, top: `${point.y}%`, backgroundColor: point.color }}
                title={`${point.label}: ${point.type}`}
              >
                <span>{point.label}</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className="dashboard-grid secondary-dashboard-grid">
        <section className="dashboard-panel">
          <div className="panel-heading">
            <h2>Alerts By Severity</h2>
            <span>rule engine output</span>
          </div>
          <div className="class-count-grid">
            {Object.entries(summary?.alerts_by_severity ?? {}).map(([severity, count]) => (
              <div className="class-pill" key={severity}>
                <span>{severity}</span>
                <strong>{formatNumber(count)}</strong>
              </div>
            ))}
            {Object.keys(summary?.alerts_by_severity ?? {}).length === 0 ? <div className="empty-state">No alert severity data yet.</div> : null}
          </div>
        </section>

        <section className="dashboard-panel">
          <div className="panel-heading">
            <h2>Alerts By Type</h2>
            <span>security, traffic, safety, emergency</span>
          </div>
          <div className="class-count-grid">
            {Object.entries(summary?.alerts_by_type ?? {}).map(([type, count]) => (
              <div className="class-pill" key={type}>
                <span>{type}</span>
                <strong>{formatNumber(count)}</strong>
              </div>
            ))}
            {Object.keys(summary?.alerts_by_type ?? {}).length === 0 ? <div className="empty-state">No alert type data yet.</div> : null}
          </div>
        </section>
      </div>

      <section className="dashboard-panel">
        <div className="panel-heading">
          <h2>Analysis Feedback</h2>
          <span>latest rule-engine alerts</span>
        </div>
        <div className="alert-card-grid">
          {(summary?.latest_alerts ?? []).slice(0, 4).map((alert) => (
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
              </div>
            </article>
          ))}
          {(!summary || summary.latest_alerts.length === 0) ? <div className="empty-state">No alert analysis available yet.</div> : null}
        </div>
      </section>

      <section className="dashboard-panel">
        <div className="panel-heading">
          <h2>Alert Table</h2>
          <span>generated from backend events</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Type</th>
                <th>Location</th>
                <th>Classes</th>
                <th>Frame</th>
                <th>Time</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {alertRows.map((event) => (
                <tr key={event.id}>
                  <td>#ALT-{String(event.id).padStart(3, "0")}</td>
                  <td>{event.event_type}</td>
                  <td>{event.event_type === "intrusion" ? "Zone B perimeter" : event.event_type === "crowd" ? "Plaza A" : "Main St"}</td>
                  <td>{event.description.includes("pedestrian") ? "pedestrian" : "vehicle classes"}</td>
                  <td>{event.frame_number}</td>
                  <td>{eventTime(event)}</td>
                  <td><StatusBadge value={event.severity} /></td>
                </tr>
              ))}
              {alertRows.length === 0 && (
                <tr>
                  <td colSpan={6}>No alerts yet. Process media to generate backend events and alerts.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
