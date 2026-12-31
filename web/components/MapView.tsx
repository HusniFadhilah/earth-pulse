"use client";

import * as maplibregl from "maplibre-gl";
import type { Map as MLMap, StyleSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";

export type Img = { url: string; corners: [number, number][]; opacity?: number };
export type MapProps = {
  bounds: [number, number, number, number];
  image?: Img | null;
  compare?: Img | null;
  basemap?: boolean;
  terrain?: number; // exaggeration; 0 = flat
  vectors?: GeoJSON.FeatureCollection | null;
  outline?: GeoJSON.FeatureCollection | null;
  onClick?: (lon: number, lat: number) => void;
  onMap?: (map: MLMap) => void;
  height?: string;
};

maplibregl.setWorkerUrl("/maplibre/maplibre-gl-worker.mjs");

const style: StyleSpecification = {
  version: 8,
  sources: {
    osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, maxzoom: 19,
      attribution: "© OpenStreetMap contributors" },
    dem: { type: "raster-dem", tiles: ["https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{x}/{y}.png"],
      tileSize: 256, maxzoom: 13, encoding: "terrarium", attribution: "Terrain Tiles (Mapzen, AWS Open Data): SRTM and others" },
  },
  layers: [
    { id: "bg", type: "background", paint: { "background-color": "#0b2335" } },
    { id: "osm", type: "raster", source: "osm", paint: { "raster-saturation": -0.7, "raster-brightness-max": 0.65 } },
  ],
};

function setImage(map: MLMap, img: Img | null | undefined) {
  if (map.getLayer("img")) map.removeLayer("img");
  if (map.getSource("img")) map.removeSource("img");
  if (!img) return;
  map.addSource("img", { type: "image", url: img.url, coordinates: img.corners as any });
  map.addLayer({ id: "img", type: "raster", source: "img",
    paint: { "raster-opacity": img.opacity ?? 1, "raster-resampling": "nearest", "raster-fade-duration": 0 } },
    ["outline", "vectors", "vectors-pt"].find((l) => map.getLayer(l)));
}

function setLines(map: MLMap, id: string, data: GeoJSON.FeatureCollection | null | undefined, color: string, width: number) {
  if (map.getLayer(id)) map.removeLayer(id);
  if (map.getLayer(`${id}-pt`)) map.removeLayer(`${id}-pt`);
  if (map.getSource(id)) map.removeSource(id);
  if (!data) return;
  map.addSource(id, { type: "geojson", data });
  const paint: any = ["coalesce", ["get", "color"], color]; // features may carry their own colour
  map.addLayer({ id, type: "line", source: id, paint: { "line-color": paint, "line-width": width } });
  map.addLayer({ id: `${id}-pt`, type: "circle", source: id, filter: ["==", ["geometry-type"], "Point"],
    paint: { "circle-color": paint, "circle-radius": 4, "circle-stroke-color": "#07131b", "circle-stroke-width": 1 } });
}

/** Remounts when the number of maps or the extent changes, so no effect ever touches a removed or unloaded map. */
export default function MapView(props: MapProps) {
  return <MapInstance key={`${!!props.compare}|${props.bounds.join(",")}`} {...props} />;
}

function MapInstance(props: MapProps) {
  const a = useRef<HTMLDivElement>(null);
  const b = useRef<HTMLDivElement>(null);
  const maps = useRef<MLMap[]>([]);
  const [ready, setReady] = useState(0);
  const [split, setSplit] = useState(50);
  const [failed, setFailed] = useState(false);
  const click = useRef(props.onClick);
  click.current = props.onClick;
  const comparing = !!props.compare;

  useEffect(() => {
    const list: MLMap[] = [];
    let syncing = false;
    const make = (el: HTMLDivElement, camera?: MLMap) => {
      const m = new maplibregl.Map({
        container: el, style: structuredClone(style), attributionControl: { compact: true }, maxPitch: 75,
        ...(camera ? { center: camera.getCenter(), zoom: camera.getZoom() } : { bounds: props.bounds, fitBoundsOptions: { padding: 20 } }),
      });
      m.on("load", () => setReady((n) => n + 1));
      m.on("click", (e: maplibregl.MapMouseEvent) => click.current?.(e.lngLat.lng, e.lngLat.lat));
      m.on("move", () => {
        if (syncing) return;
        syncing = true;
        for (const o of list) if (o !== m) o.jumpTo({ center: m.getCenter(), zoom: m.getZoom(), bearing: m.getBearing(), pitch: m.getPitch() });
        syncing = false;
      });
      list.push(m);
      return m;
    };
    try {
      const first = make(a.current!);
      first.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
      first.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
      if (comparing) make(b.current!, first);
      props.onMap?.(first);
    } catch {
      setFailed(true); // no WebGL
    }
    maps.current = list;
    return () => { list.forEach((m) => m.remove()); maps.current = []; setReady(0); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [comparing, props.bounds.join(",")]);

  const loaded = ready >= (comparing ? 2 : 1);
  useEffect(() => {
    if (!loaded) return;
    maps.current.forEach((m, i) => {
      setImage(m, i === 0 ? props.image : props.compare);
      m.setLayoutProperty("osm", "visibility", props.basemap === false ? "none" : "visible");
    });
  }, [loaded, props.image?.url, props.image?.opacity, props.compare?.url, props.compare?.opacity, props.basemap]); // eslint-disable-line

  useEffect(() => {
    if (!loaded) return;
    maps.current.forEach((m) => {
      setLines(m, "outline", props.outline, "#f8fafc", 1);
      setLines(m, "vectors", props.vectors, "#38bdf8", 2);
    });
  }, [loaded, props.outline, props.vectors]);

  useEffect(() => {
    if (!loaded) return;
    maps.current.forEach((m) => {
      m.setTerrain(props.terrain ? { source: "dem", exaggeration: props.terrain } : null);
      if (props.terrain && m.getPitch() < 20) m.easeTo({ pitch: 62, bearing: -12, duration: 900 });
    });
  }, [loaded, props.terrain]);

  return (
    <div className="relative w-full overflow-hidden rounded-xl border border-white/10" style={{ height: props.height ?? "68vh" }}>
      {/* positioned inline: maplibre's own CSS would otherwise override position */}
      <div ref={a} style={{ position: "absolute", inset: 0 }} />
      {comparing && (
        <>
          <div style={{ position: "absolute", inset: 0, clipPath: `inset(0 0 0 ${split}%)` }}>
            <div ref={b} style={{ position: "absolute", inset: 0 }} />
          </div>
          <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-cloud" style={{ left: `${split}%` }} />
          <input aria-label="swipe" type="range" min={0} max={100} value={split} onChange={(e) => setSplit(+e.target.value)}
            className="absolute bottom-8 left-1/4 z-10 w-1/2 accent-sat" />
        </>
      )}
      {failed && <div className="absolute inset-0 grid place-items-center p-6 text-center text-sm">WebGL tidak tersedia / WebGL is not available in this browser.</div>}
    </div>
  );
}
