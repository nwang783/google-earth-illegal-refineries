import type { GeoJsonFeature } from "../../lib/types";

interface DetectionDrawerProps {
  detection: GeoJsonFeature | null;
}

function scoreLabel(label: string, value: number) {
  return (
    <div className="score-row" key={label}>
      <span>{label}</span>
      <strong>{Math.round(value * 100)}%</strong>
    </div>
  );
}

export function DetectionDrawer({ detection }: DetectionDrawerProps) {
  if (!detection) {
    return (
      <aside className="drawer">
        <h2>Detection details</h2>
        <p>Select a candidate polygon on the map to inspect confidence, score breakdowns, and preview imagery.</p>
      </aside>
    );
  }

  const { properties } = detection;
  const isMine = properties.detection_mode === "mine";
  return (
    <aside className="drawer">
      <div className="drawer-header">
        <div>
          <p className="eyebrow">{properties.tier ?? "candidate"}</p>
          <h2>{properties.source_name ?? (isMine ? "Mine candidate" : "Refinery candidate")}</h2>
        </div>
        <span className="pill">{Math.round(properties.combined_confidence * 100)}% confidence</span>
      </div>

      <p className="helper-text">
        {isMine
          ? "Candidates indicate probable mining disturbance, not a legal determination and not proof of active extraction."
          : "Candidates are anomaly leads, not confirmed illegal refineries. The water-surface hydrocarbon proxy is supporting evidence only."}
      </p>

      <div className="preview-grid">
        <figure>
          <img src={properties.preview_before_url} alt="Baseline imagery preview" />
          <figcaption>Baseline window</figcaption>
        </figure>
        <figure>
          <img src={properties.preview_after_url} alt="Detection imagery preview" />
          <figcaption>Detection window</figcaption>
        </figure>
      </div>

      <div className="section">
        <h3>Indicator scores</h3>
        {properties.score_breakdown.map((score) => scoreLabel(score.label, score.value))}
      </div>

      <div className="section metadata">
        <h3>Metadata</h3>
        <p>First detection: {properties.first_detection_at}</p>
        <p>Mode: {isMine ? "Mine" : "Refinery"}</p>
        <p>Source dates: {properties.source_dates.join(" and ")}</p>
        <p>Active indicators: {properties.active_indicator_count}</p>
        <p>Cluster area: {Math.round(properties.cluster_area_m2).toLocaleString()} m²</p>
        {typeof properties.estimated_pixel_count === "number" ? (
          <p>Estimated pixel count: {Math.round(properties.estimated_pixel_count)}</p>
        ) : null}
        <p>Optical confidence: {properties.optical_confidence}</p>
        {typeof properties.water_fraction === "number" ? (
          <p>Water fraction: {Math.round(properties.water_fraction * 100)}%</p>
        ) : null}
        {typeof properties.new_pond_fraction === "number" && properties.new_pond_fraction > 0 ? (
          <p>New pond fraction: {Math.round(properties.new_pond_fraction * 100)}%</p>
        ) : null}
        {typeof properties.river_distance_m === "number" && properties.river_distance_m > 0 ? (
          <p>River distance: {Math.round(properties.river_distance_m).toLocaleString()} m</p>
        ) : null}
        {properties.preview_source ? <p>Preview source: {properties.preview_source}</p> : null}
      </div>

      {properties.notes ? (
        <div className="section notes">
          <h3>Notes</h3>
          <p>{properties.notes}</p>
        </div>
      ) : null}
    </aside>
  );
}
