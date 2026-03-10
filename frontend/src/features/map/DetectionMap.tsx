import { useEffect } from "react";
import { CircleMarker, GeoJSON, LayerGroup, LayersControl, MapContainer, TileLayer, useMap } from "react-leaflet";
import type { LatLngBoundsExpression, Layer } from "leaflet";
import type {
  DetectionResultResponse,
  GeoJsonFeature,
  MapLayerDefinition,
  ValidationCatalogResponse,
} from "../../lib/types";

interface DetectionMapProps {
  result: DetectionResultResponse | null;
  validationSites: ValidationCatalogResponse | null;
  selectedSiteId: string | null;
  onSelectSite: (feature: GeoJsonFeature) => void;
}

function confidenceColor(confidence: number) {
  if (confidence >= 0.75) {
    return "#ef4444";
  }
  if (confidence >= 0.6) {
    return "#f97316";
  }
  return "#eab308";
}

function FitToResults({ result }: Pick<DetectionMapProps, "result">) {
  const map = useMap();

  useEffect(() => {
    if (!result || result.features.length === 0) {
      return;
    }

    const bounds: LatLngBoundsExpression = result.features.flatMap((feature) => {
      const [minLon, minLat, maxLon, maxLat] = feature.properties.bbox;
      return [
        [minLat, minLon] as [number, number],
        [maxLat, maxLon] as [number, number],
      ];
    });
    map.fitBounds(bounds, { padding: [28, 28] });
  }, [map, result]);

  return null;
}

export function DetectionMap({
  result,
  validationSites,
  selectedSiteId,
  onSelectSite,
}: DetectionMapProps) {
  const mapLayers: MapLayerDefinition[] = result?.summary.mapLayers ?? [];

  return (
    <MapContainer
      center={[-4.35, -74.65]}
      zoom={8}
      className="map"
      scrollWheelZoom
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitToResults result={result} />
      <LayersControl position="topright">
        {mapLayers.map((layer) => (
          <LayersControl.Overlay
            key={layer.id}
            checked={layer.defaultVisible}
            name={layer.name}
          >
            <TileLayer
              attribution={layer.attribution ?? "Google Earth Engine"}
              url={layer.url}
              opacity={layer.opacity}
            />
          </LayersControl.Overlay>
        ))}
        <LayersControl.Overlay checked name="Detections">
          <LayerGroup>
            {result && (
              <GeoJSON
                data={result as GeoJSON.GeoJsonObject}
                style={(feature) => {
                  const typedFeature = feature as GeoJSON.Feature;
                  const confidence = Number(
                    typedFeature.properties?.combined_confidence ?? 0.5,
                  );
                  const siteId = String(typedFeature.properties?.site_id ?? "");
                  const isSelected = siteId === selectedSiteId;
                  return {
                    color: confidenceColor(confidence),
                    weight: isSelected ? 3 : 2,
                    fillOpacity: isSelected ? 0.45 : 0.28,
                  };
                }}
                onEachFeature={(feature, layer: Layer) => {
                  layer.on("click", () => onSelectSite(feature as unknown as GeoJsonFeature));
                }}
              />
            )}
          </LayerGroup>
        </LayersControl.Overlay>
        <LayersControl.Overlay checked name="Validation Sites">
          <LayerGroup>
            {validationSites?.features.map((feature, index) => {
              if (feature.geometry.type !== "Point") {
                return null;
              }
              const [lon, lat] = feature.geometry.coordinates as [number, number];
              return (
                <CircleMarker
                  key={`${lon}-${lat}-${index}`}
                  center={[lat, lon]}
                  radius={6}
                  pathOptions={{
                    color: "#38bdf8",
                    fillColor: "#38bdf8",
                    fillOpacity: 0.85,
                    weight: 1,
                  }}
                />
              );
            })}
          </LayerGroup>
        </LayersControl.Overlay>
      </LayersControl>
    </MapContainer>
  );
}
