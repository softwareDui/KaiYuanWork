import * as THREE from "three";
import { locate } from "./regions";

// Intersect each triangle with the same area classifier used by ray picking.
// Shared edge IDs let us carry the dash phase across neighbouring triangles.
export function createBoundaries(geometry) {
  const points = geometry.attributes.position;
  const indices = geometry.index.array;
  const vertices = Array.from({ length: points.count }, (_, i) =>
    new THREE.Vector3().fromBufferAttribute(points, i));
  const zones = vertices.map(locate);
  const line = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineDashedMaterial({
    color: 0xe1fbff, transparent: true, opacity: 0.85, depthWrite: false,
  }));
  line.renderOrder = 2;
  let current;
  function update(focus) {
    if (current === focus) return;
    current = focus;
    const labels = zones.map(zone => zone.area === focus ? zone.detail : zone.area);
    const nodes = new Map();
    function crossing(a, b) {
      const key = Math.min(a,b) * points.count + Math.max(a,b);
      if (!nodes.has(key)) {
        const low = vertices[a].clone();
        const high = vertices[b].clone();
        const middle = new THREE.Vector3();
        for (let i = 0; i < 6; i++) {
          middle.lerpVectors(low, high, 0.5);
          const zone = locate(middle);
          const label = zone.area === focus ? zone.detail : zone.area;
          if (label === labels[a]) low.copy(middle);
          else high.copy(middle);
        }
        nodes.set(key, { point: middle, links: new Set() });
      }
      return nodes.get(key);
    }
    for (let i = 0; i < indices.length; i += 3) {
      const a = indices[i], b = indices[i+1], c = indices[i+2];
      if (labels[a] === labels[b] && labels[a] === labels[c]) continue;
      if (focus && ![a,b,c].some(j => zones[j].area === focus)) continue;
      const ends = [];
      if (labels[a] !== labels[b]) ends.push(crossing(a,b));
      if (labels[b] !== labels[c]) ends.push(crossing(b,c));
      if (labels[c] !== labels[a]) ends.push(crossing(c,a));
      for (const end of ends.slice(1)) {
        ends[0].links.add(end);
        end.links.add(ends[0]);
      }
    }
    const coords = [], distances = [];
    for (const start of nodes.values()) {
      let node = start;
      let distance = 0;
      while (node.links.size) {
        const next = node.links.values().next().value;
        node.links.delete(next);
        next.links.delete(node);
        coords.push(...node.point.toArray(), ...next.point.toArray());
        distances.push(distance);
        distance += node.point.distanceTo(next.point);
        distances.push(distance);
        node = next;
      }
    }
    line.geometry.dispose();
    line.geometry = new THREE.BufferGeometry();
    line.geometry.setAttribute("position", new THREE.Float32BufferAttribute(coords, 3));
    line.geometry.setAttribute("lineDistance", new THREE.Float32BufferAttribute(distances, 1));
  }
  return { line, update };
}
