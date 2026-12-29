// Map of outbreak alerts: one circle per postal area, sized by how many people reported problems there.
// Red = your area, orange = nearby, dashed = sample data. Uses Leaflet with OpenStreetMap tiles (no API key).
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import type { LatLng, OutbreakAlert } from "../api/types";

const ONTARIO: L.LatLngTuple = [44.5, -79.5];
const COLOURS = { yours: "#b3261e", nearby: "#d9822b" };

interface Area {
  prefix: string;
  location: LatLng;
  alerts: OutbreakAlert[];
}

/** One map marker per postal area, with all its alerts. */
export function groupByArea(alerts: OutbreakAlert[]): Area[] {
  const areas = new Map<string, Area>();
  for (const alert of alerts) {
    if (!alert.location) continue;
    const area = areas.get(alert.postal_prefix) ?? { prefix: alert.postal_prefix, location: alert.location, alerts: [] };
    area.alerts.push(alert);
    areas.set(alert.postal_prefix, area);
  }
  return [...areas.values()];
}

/** Popup content built from DOM nodes (not HTML strings), so names can't inject markup. */
function popup(area: Area): HTMLElement {
  const root = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = `${area.prefix} · ${area.alerts[0].area === "yours" ? "your area" : "nearby"}`;
  root.appendChild(title);
  const list = document.createElement("ul");
  list.className = "map-popup-list";
  for (const alert of area.alerts) {
    const item = document.createElement("li");
    item.textContent = `${alert.display_name} (${alert.report_count})${alert.is_sample ? " · sample" : ""}`;
    list.appendChild(item);
  }
  root.appendChild(list);
  return root;
}

export function OutbreakMap({ center, alerts, selected, onSelect }: {
  center: LatLng | null;
  alerts: OutbreakAlert[];
  selected: string | null;
  onSelect: (prefix: string) => void;
}) {
  const element = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const layer = useRef<L.LayerGroup | null>(null);
  const markers = useRef(new Map<string, L.CircleMarker>());
  const select = useRef(onSelect);
  select.current = onSelect;

  // Create the map once.
  useEffect(() => {
    if (!element.current) return;
    const created = L.map(element.current, { scrollWheelZoom: false }).setView(ONTARIO, 6);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(created);
    layer.current = L.layerGroup().addTo(created);
    map.current = created;
    return () => {
      created.remove();
      map.current = null;
      layer.current = null;
    };
  }, []);

  // Draw the areas whenever the results change.
  useEffect(() => {
    const current = map.current;
    const group = layer.current;
    if (!current || !group) return;
    group.clearLayers();
    markers.current.clear();
    const points: L.LatLngTuple[] = [];

    if (center) {
      L.circle([center.lat, center.lng], { radius: 2500, color: "#2f6b3a", weight: 2, fillOpacity: 0.08 })
        .bindTooltip("Your area")
        .addTo(group);
      points.push([center.lat, center.lng]);
    }
    for (const area of groupByArea(alerts)) {
      const reports = area.alerts.reduce((sum, a) => sum + a.report_count, 0);
      const yours = area.alerts.some((a) => a.area === "yours");
      const allSamples = area.alerts.every((a) => a.is_sample);
      const point: L.LatLngTuple = [area.location.lat, area.location.lng];
      const marker = L.circleMarker(point, {
        radius: 10 + Math.min(16, reports * 1.5),
        color: "#ffffff",
        weight: 2,
        dashArray: allSamples ? "4 3" : undefined,
        fillColor: yours ? COLOURS.yours : COLOURS.nearby,
        fillOpacity: 0.8,
      })
        .bindPopup(popup(area))
        .on("click", () => select.current(area.prefix))
        .addTo(group);
      markers.current.set(area.prefix, marker);
      points.push(point);
    }

    if (points.length > 1) current.fitBounds(L.latLngBounds(points).pad(0.25), { maxZoom: 12 });
    else if (points.length === 1) current.setView(points[0], 11);
    else current.setView(ONTARIO, 6);
  }, [center, alerts]);

  // Show the area picked in the list.
  useEffect(() => {
    const marker = selected ? markers.current.get(selected) : undefined;
    if (!marker || !map.current) return;
    map.current.flyTo(marker.getLatLng(), Math.max(map.current.getZoom(), 11), { duration: 0.6 });
    marker.openPopup();
  }, [selected]);

  return <div ref={element} className="outbreak-map" role="region" aria-label="Map of disease reports near you" />;
}
