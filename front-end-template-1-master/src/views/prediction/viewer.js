import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { locate } from "./regions";
import { createBoundaries } from "./boundaries";

export async function createViewer(canvas, notify, hover) {
  const gltf = await new GLTFLoader().loadAsync(process.env.BASE_URL + "anatomy/body.glb?v=4");
  if (!canvas.isConnected) return;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  const camera = new THREE.OrthographicCamera(-900, 900, 900, -900, 1, 6000);
  const scene = new THREE.Scene();
  const controls = new OrbitControls(camera, canvas);
  controls.enablePan = false;
  controls.minZoom = 1;
  controls.maxZoom = 12;
  controls.minPolarAngle = 0.35;
  controls.maxPolarAngle = Math.PI - 0.35;
  const source = gltf.scene.getObjectByProperty("isMesh", true);
  const geometry = source.geometry;
  const indices = geometry.index.array;
  source.material.dispose();
  const positions = geometry.attributes.position;
  const marks = new THREE.BufferAttribute(new Float32Array(positions.count), 1);
  const uses = new Uint16Array(positions.count);
  geometry.setAttribute("mark", marks);
  const zones = [];
  const bounds = new Map();
  const v = new THREE.Vector3();
  for (let i = 0; i < indices.length; i += 3) {
    const center = new THREE.Vector3();
    for (let j = i; j < i + 3; j++) {
      uses[indices[j]]++;
      center.add(v.fromBufferAttribute(positions, indices[j]));
    }
    center.divideScalar(3);
    const zone = locate(center);
    zones.push(zone);
    if (!bounds.has(zone.area)) bounds.set(zone.area, new THREE.Box3());
    bounds.get(zone.area).expandByPoint(center);
    if (!bounds.has(zone.detail)) bounds.set(zone.detail, new THREE.Box3());
    bounds.get(zone.detail).expandByPoint(center);
  }
  const material = new THREE.ShaderMaterial({
    transparent: true,
    polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 2,
    vertexShader: `
      attribute float mark;
      varying float selectionStrength;
      varying vec3 n;
      varying vec3 p;
      void main() {
        selectionStrength = mark;
        n = normalMatrix * normal;
        p = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }`,
    fragmentShader: `
      varying vec3 n;
      varying vec3 p;
      varying float selectionStrength;
      void main() {
        vec3 normal = normalize(n);
        float edge = pow(1. - abs(normal.z), 2.3);
        float light = max(dot(normal, normalize(vec3(-.46,.78,.55))),0.);
        float fill = max(dot(normal, normalize(vec3(.7,.15,.6))),0.);
        vec3 color = vec3(.20,.34,.32) + vec3(.36,.43,.40)*light + vec3(.11,.16,.14)*fill;
        float sheen = pow(max(dot(normal,normalize(vec3(-.32,.46,.83))),0.),18.);
        color += edge * vec3(.19,.27,.25) + sheen * vec3(.083,.092,.09);
        float opacity = .84 + edge * .16;
        if (p.y > 1545. && p.z > 47.) {
          vec2 face = vec2(abs(p.x), p.y + 33.);
          float eyeX = (face.x - 31.) / 17.;
          float eyelid = face.y - 1680. - 3. * eyeX * eyeX - 1.2 * eyeX;
          float brow = face.y - 1699. + 3. * eyeX * eyeX;
          float lip = face.y - 1626. - .006 * face.x * face.x + .8 * exp(-pow(abs(face.x-6.)/4.,2.));
          float lidMask = (1. - smoothstep(.5, 1.8, abs(eyelid))) * (1. - smoothstep(.72, 1., abs(eyeX)));
          float browMask = (1. - smoothstep(.5, 2.8, abs(brow))) * (1. - smoothstep(.7, 1.22, abs(eyeX)));
          float lipMask = (1. - smoothstep(.3, 1.6, abs(lip))) * (1. - smoothstep(14., 22., face.x));
          color *= 1. - .38 * lidMask - .23 * browMask - .28 * lipMask;
        }
        float waist = 1056. - 18. * pow(min(abs(p.x)/150., 1.), 2.);
        float hem = 779. + 18. * abs(p.x)/160.;
        if (p.y > hem && p.y < waist && abs(p.x) < 177.) {
          float seam = 1. - smoothstep(1., 3., min(waist-p.y,p.y-hem));
          color = color * vec3(.56,.64,.61) + seam * vec3(.19,.29,.25);
          opacity = 1.;
        }
        gl_FragColor = vec4(mix(color, vec3(.32,.85,.73),selectionStrength), max(opacity,selectionStrength));
      }`,
  });
  const body = new THREE.Mesh(geometry, material);
  scene.add(body);
  const borders = createBoundaries(geometry);
  scene.add(borders.line);
  let pinned = null;
  let preview = null;
  function draw() {
    const unit = 1950 / (camera.zoom * Math.max(1, canvas.clientHeight));
    borders.line.material.dashSize = 4 * unit;
    borders.line.material.gapSize = 3 * unit;
    renderer.render(scene, camera);
    const tag = preview || pinned;
    if (!tag) return hover(null);
    const point = tag.point.clone().project(camera);
    if (Math.abs(point.x) > 1 || Math.abs(point.y) > 1) return hover(null);
    hover({ name: tag.name, x: (1 + point.x) * canvas.clientWidth / 2,
      y: (1 - point.y) * canvas.clientHeight / 2 });
  }
  function anchor(name, point) {
    const box = bounds.get(name) || bounds.get(focus);
    return name && box ? { name, point: point || box.getCenter(new THREE.Vector3()) } : null;
  }
  function mark(name, point, persist = false) {
    preview = persist ? null : anchor(name, point);
    if (persist) pinned = anchor(name, point);
    highlight((preview || pinned || {}).name || "");
  }
  let focus = "";
  let hoverName = "";
  function highlight(name) {
    if (name === hoverName) return draw();
    hoverName = name;
    marks.array.fill(0);
    zones.forEach((zone, index) => {
      if (zone.detail !== name && zone.area !== name) return;
      for (let i = index * 3; i < index * 3 + 3; i++) {
        const vertex = indices[i];
        marks.array[vertex] += 0.85 / uses[vertex];
      }
    });
    marks.needsUpdate = true;
    draw();
  }
  function frame(area, angle) {
    if (focus !== area) pinned = null;
    preview = null;
    focus = area;
    borders.update(area);
    const box = bounds.get(area);
    const target = box ? box.getCenter(new THREE.Vector3()) : new THREE.Vector3(0, 884, 0);
    const offset = camera.position.clone().sub(controls.target);
    if (angle !== undefined) offset.set(Math.sin(angle), 0, Math.cos(angle)).multiplyScalar(2600);
    camera.position.copy(target).add(offset);
    camera.zoom = box ? Math.min(7, 1480 / Math.max(215, box.max.y - box.min.y,
      (box.max.x - box.min.x) * canvas.clientHeight / canvas.clientWidth)) : 1;
    controls.target.copy(target);
    camera.updateProjectionMatrix();
    controls.update();
    mark("");
  }
  function resize() {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!height || !width) return;
    renderer.setSize(width, height, false);
    camera.right = 975 * width / height;
    camera.left = -camera.right;
    camera.top = 975;
    camera.bottom = -975;
    camera.updateProjectionMatrix();
    draw();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  controls.addEventListener("change", draw);
  resize();
  frame("", 0);
  const ray = new THREE.Raycaster();
  function pick(event) {
    const rect = canvas.getBoundingClientRect();
    ray.setFromCamera({
      x: (event.clientX - rect.left) / rect.width * 2 - 1,
      y: 1 - (event.clientY - rect.top) / rect.height * 2,
    }, camera);
    const hit = ray.intersectObject(body, false)[0];
    return hit && { ...locate(hit.point), point: hit.point };
  }
  let start;
  canvas.onpointerdown = event => {
    start = event.isPrimary ? [event.clientX, event.clientY] : null;
  };
  canvas.onpointerup = event => {
    if (start && Math.hypot(start[0] - event.clientX, start[1] - event.clientY) < 6) {
      const zone = pick(event);
      if (zone) notify(zone);
    }
    start = null;
  };
  canvas.onpointermove = event => {
    if (event.buttons || event.pointerType === "touch") return;
    const zone = pick(event);
    const name = zone ? (zone.area === focus ? zone.detail : zone.area) : "";
    canvas.style.cursor = name ? "pointer" : "grab";
    mark(name, zone && zone.point);
  };
  canvas.onpointerleave = () => mark("");
  return {
    frame, mark,
    showBorders(enabled) { borders.line.visible = enabled; draw(); },
    dispose() {
      observer.disconnect();
      controls.dispose();
      canvas.onpointerdown = canvas.onpointerup = canvas.onpointermove = canvas.onpointerleave = null;
      for (const mesh of scene.children) {
        mesh.geometry.dispose();
        mesh.material.dispose();
      }
      renderer.dispose();
    },
  };
}

