import { useEffect, useMemo, useState } from "react";
import { createDetectionJob, getDetectionJob, getDetectionResult, getValidationSites } from "../lib/api";
import type {
  DetectionMode,
  DetectionJobRequest,
  DetectionResultResponse,
  GeoJsonFeature,
  ValidationCatalogResponse,
} from "../lib/types";
import { DetectionDrawer } from "../features/detections/DetectionDrawer";
import { DetectionMap } from "../features/map/DetectionMap";

const MODE_DEFAULTS = {
  refinery: {
    minLon: "-75.4",
    minLat: "-4.95",
    maxLon: "-73.9",
    maxLat: "-3.35",
    startDate: "2025-05-01",
    endDate: "2025-05-30",
    preset: "loreto_mvp",
    detectionMode: "refinery" as DetectionMode,
  },
  mine: {
    minLon: "-69.74",
    minLat: "-13.10",
    maxLon: "-69.35",
    maxLat: "-12.78",
    startDate: "2024-06-01",
    endDate: "2024-08-15",
    preset: "la_pampa_mvp",
    detectionMode: "mine" as DetectionMode,
  },
};

const DEFAULT_FORM = {
  minLon: "-75.4",
  minLat: "-4.95",
  maxLon: "-73.9",
  maxLat: "-3.35",
  startDate: "2025-05-01",
  endDate: "2025-05-30",
  preset: "loreto_mvp",
  detectionMode: "refinery" as DetectionMode,
};

export function App() {
  const [form, setForm] = useState(DEFAULT_FORM);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobMessage, setJobMessage] = useState("Ready to run a refinery detection scan.");
  const [result, setResult] = useState<DetectionResultResponse | null>(null);
  const [selectedDetection, setSelectedDetection] = useState<GeoJsonFeature | null>(null);
  const [validationSites, setValidationSites] = useState<ValidationCatalogResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    getValidationSites(form.detectionMode)
      .then(setValidationSites)
      .catch((requestError: Error) => {
        setError(requestError.message);
      });
  }, [form.detectionMode]);

  useEffect(() => {
    if (!jobId) {
      return;
    }

    let cancelled = false;
    const interval = window.setInterval(async () => {
      try {
        const status = await getDetectionJob(jobId);
        if (cancelled) {
          return;
        }
        setJobMessage(status.progressMessage);
        if (status.status === "failed") {
          setError(status.error ?? "Detection run failed.");
          window.clearInterval(interval);
          setSubmitting(false);
          return;
        }
        if (status.status === "succeeded") {
          const nextResult = await getDetectionResult(jobId);
          if (cancelled) {
            return;
          }
          setResult(nextResult);
          setSelectedDetection(nextResult.features[0] ?? null);
          setSubmitting(false);
          window.clearInterval(interval);
        }
      } catch (requestError) {
        if (!cancelled) {
          setError((requestError as Error).message);
          setSubmitting(false);
          window.clearInterval(interval);
        }
      }
    }, 1500);

    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, [jobId]);

  const summaryLines = useMemo(() => {
    if (!result) {
      return [];
    }
    const modeLabel =
      result.summary.runParameters.detectionMode === "mine" ? "Mine" : "Refinery";
    return [
      `${modeLabel} mode`,
      `${result.summary.totalDetections} candidate sites`,
      `Optical coverage: ${result.summary.imageryCoverage.opticalCoveragePct}%`,
      `SAR coverage: ${result.summary.imageryCoverage.sarCoveragePct}%`,
      `Thermal coverage: ${result.summary.imageryCoverage.thermalCoveragePct}%`,
      `${result.summary.mapLayers.length} imagery layers`,
    ];
  }, [result]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setResult(null);
    setSelectedDetection(null);
    setJobMessage(`Submitting ${form.detectionMode} detection job...`);

    const payload: DetectionJobRequest = {
      bbox: [
        Number(form.minLon),
        Number(form.minLat),
        Number(form.maxLon),
        Number(form.maxLat),
      ],
      startDate: form.startDate,
      endDate: form.endDate,
      preset: form.preset,
      detectionMode: form.detectionMode,
    };

    try {
      const created = await createDetectionJob(payload);
      setJobId(created.jobId);
      setJobMessage(`${form.detectionMode} job ${created.jobId.slice(0, 8)} queued.`);
    } catch (requestError) {
      setSubmitting(false);
      setError((requestError as Error).message);
    }
  }

  return (
    <div className="page-shell">
      <header className="hero">
        <div>
          <p className="eyebrow">Google Earth Engine-backed MVP architecture</p>
          <h1>Refinery And Mine Detection Demo</h1>
          <p className="lede">
            Submit a bounded AOI and date range, choose refinery or mine mode, then
            review candidate disturbance signals before drawing any conclusions.
          </p>
        </div>
        <div className="status-card">
          <span className="status-label">{submitting ? "Processing" : "Status"}</span>
          <strong>{jobMessage}</strong>
          {error ? <p className="error-text">{error}</p> : null}
        </div>
      </header>

      <section className="controls-card">
        <form className="controls-grid" onSubmit={handleSubmit}>
          <label>
            Min Lon
            <input value={form.minLon} onChange={(event) => setForm({ ...form, minLon: event.target.value })} />
          </label>
          <label>
            Min Lat
            <input value={form.minLat} onChange={(event) => setForm({ ...form, minLat: event.target.value })} />
          </label>
          <label>
            Max Lon
            <input value={form.maxLon} onChange={(event) => setForm({ ...form, maxLon: event.target.value })} />
          </label>
          <label>
            Max Lat
            <input value={form.maxLat} onChange={(event) => setForm({ ...form, maxLat: event.target.value })} />
          </label>
          <label>
            Start Date
            <input type="date" value={form.startDate} onChange={(event) => setForm({ ...form, startDate: event.target.value })} />
          </label>
          <label>
            End Date
            <input type="date" value={form.endDate} onChange={(event) => setForm({ ...form, endDate: event.target.value })} />
          </label>
          <label className="wide-field">
            Preset
            <input value={form.preset} onChange={(event) => setForm({ ...form, preset: event.target.value })} />
          </label>
          <label>
            Detection Mode
            <select
              value={form.detectionMode}
              onChange={(event) =>
                setForm(MODE_DEFAULTS[event.target.value as DetectionMode])
              }
            >
              <option value="refinery">Refinery</option>
              <option value="mine">Mine</option>
            </select>
          </label>
          <button type="submit" disabled={submitting}>
            {submitting ? "Running..." : `Run ${form.detectionMode === "mine" ? "Mine" : "Refinery"} Detection`}
          </button>
        </form>
      </section>

      <main className="workspace">
        <section className="map-panel">
          <div className="panel-header">
            <div>
              <h2>Map review</h2>
              <p>
                Toggle mode-specific imagery layers and validation sites from the layer
                control in the upper-right corner.
              </p>
            </div>
            {summaryLines.length > 0 ? (
              <div className="summary-strip">
                {summaryLines.map((line) => (
                  <span key={line}>{line}</span>
                ))}
              </div>
            ) : null}
          </div>
          <DetectionMap
            result={result}
            validationSites={validationSites}
            selectedSiteId={selectedDetection?.properties.site_id ?? null}
            onSelectSite={setSelectedDetection}
          />
        </section>

        <DetectionDrawer detection={selectedDetection} />
      </main>
    </div>
  );
}
