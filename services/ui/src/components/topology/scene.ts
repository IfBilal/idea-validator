import type * as T from "three";
import { SAMPLE_DIMENSIONS, SOURCES, type Dim } from "./data";

export interface SceneHandle {
  setStage: (stage: number, snap?: boolean) => void;
  setSelected: (d: Dim | null) => void;
  setScrub: (v: number) => void;
  setRunning: (on: boolean) => void;
  renderOnce: () => void;
  dispose: () => void;
}

const css = (name: string, fallback: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;

/**
 * The topology: three particle lanes (sources) flow along x into six scoring nodes, which converge on one
 * crystalline verdict core. Everything is created here and released in dispose(): geometries, materials and the
 * renderer. The loop runs only while `running` is true (the caller pauses it off-screen and in hidden tabs).
 */
export function createScene(THREE_: typeof T, canvas: HTMLCanvasElement, onPick: (d: Dim) => void): SceneHandle {
  const renderer = new THREE_.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const scene = new THREE_.Scene();
  const camera = new THREE_.PerspectiveCamera(38, 1, 0.1, 100);
  const accent = new THREE_.Color(css("--accent", "#5b94f5"));
  const fg = new THREE_.Color(css("--fg", "#e8eaf0"));
  const muted = new THREE_.Color(css("--border-input", "#626a7c"));
  const go = new THREE_.Color(css("--go", "#34d399"));

  const disposables: Array<{ dispose: () => void }> = [];
  const track = <D extends { dispose: () => void }>(d: D): D => (disposables.push(d), d);

  // sources: a lane each, particles drift towards the nodes
  const PER_LANE = 90;
  const lanes = SOURCES.map((_s, i) => new THREE_.Vector3(-6, (i - 1) * 1.6, 0));
  const pos = new Float32Array(SOURCES.length * PER_LANE * 3);
  const seed = new Float32Array(SOURCES.length * PER_LANE);
  for (let i = 0; i < seed.length; i++) seed[i] = Math.random();
  const pGeo = track(new THREE_.BufferGeometry());
  pGeo.setAttribute("position", new THREE_.BufferAttribute(pos, 3));
  const pMat = track(new THREE_.PointsMaterial({ color: accent, size: 0.06, transparent: true, opacity: 0.9, depthWrite: false }));
  scene.add(new THREE_.Points(pGeo, pMat));
  const laneGeo = track(new THREE_.BufferGeometry().setFromPoints(lanes.flatMap((l) => [l, new THREE_.Vector3(-1.2, l.y * 0.55, 0)])));
  const laneMat = track(new THREE_.LineBasicMaterial({ color: muted, transparent: true, opacity: 0.55 }));
  scene.add(new THREE_.LineSegments(laneGeo, laneMat));

  // six dimension nodes on a vertical arc
  const nodes: Array<{ id: Dim; mesh: T.Mesh; base: T.Vector3 }> = [];
  const nodeGeo = track(new THREE_.OctahedronGeometry(0.28));
  SAMPLE_DIMENSIONS.forEach((d, i) => {
    const y = (2.5 - i) * 0.95;
    const mat = track(new THREE_.MeshBasicMaterial({ color: d.score === null ? muted : accent, wireframe: d.score === null }));
    const mesh = new THREE_.Mesh(nodeGeo, mat);
    mesh.position.set(0.4, y, 0);
    mesh.userData.id = d.id;
    scene.add(mesh);
    nodes.push({ id: d.id, mesh, base: mesh.position.clone() });
  });

  // verdict core: wireframe icosahedron around a solid octahedron
  const outerGeo = track(new THREE_.IcosahedronGeometry(1.1, 0));
  const outerMat = track(new THREE_.MeshBasicMaterial({ color: fg, wireframe: true, transparent: true, opacity: 0.75 }));
  const outer = new THREE_.Mesh(outerGeo, outerMat);
  outer.position.set(5.2, 0, 0);
  scene.add(outer);
  const innerGeo = track(new THREE_.OctahedronGeometry(0.5));
  const innerMat = track(new THREE_.MeshBasicMaterial({ color: go }));
  const inner = new THREE_.Mesh(innerGeo, innerMat);
  inner.position.copy(outer.position);
  scene.add(inner);
  const linkGeo = track(new THREE_.BufferGeometry().setFromPoints(nodes.flatMap((n) => [n.base, outer.position])));
  const linkMat = track(new THREE_.LineBasicMaterial({ color: muted, transparent: true, opacity: 0.35 }));
  const links = new THREE_.LineSegments(linkGeo, linkMat);
  scene.add(links);

  const ray = new THREE_.Raycaster();
  const pointer = new THREE_.Vector2();
  const onClick = (e: MouseEvent) => {
    const r = canvas.getBoundingClientRect();
    pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1));
    ray.setFromCamera(pointer, camera);
    const hit = ray.intersectObjects(nodes.map((n) => n.mesh))[0];
    if (hit) onPick(hit.object.userData.id as Dim);
  };
  canvas.addEventListener("click", onClick);

  let stage = 0;
  let selected: Dim | null = null;
  let scrub = 0;
  let running = false;
  let raf = 0;
  const camTarget = new THREE_.Vector3(0, 0, 14);
  const lookTarget = new THREE_.Vector3(0, 0, 0);
  const look = new THREE_.Vector3(0, 0, 0);
  const t0 = performance.now();

  const frame = (t: number) => {
    const time = (t - t0) / 1000;
    // particles: x advances with time and the scrub position; they end at the nodes
    const arr = pGeo.getAttribute("position") as T.BufferAttribute;
    for (let l = 0; l < SOURCES.length; l++) {
      for (let k = 0; k < PER_LANE; k++) {
        const i = l * PER_LANE + k;
        const phase = (seed[i]! + time * 0.07 + scrub * 0.5) % 1;
        const x = -6 + phase * 6.8;
        const spread = (1 - phase) * 0.55;
        const target = nodes[(l * 2 + (k % 2)) % nodes.length]!.base.y;
        const y = lanes[l]!.y * (1 - phase) + target * phase + Math.sin(seed[i]! * 40 + time) * spread * 0.4;
        arr.setXYZ(i, x, y, Math.cos(seed[i]! * 31) * spread);
      }
    }
    arr.needsUpdate = true;
    nodes.forEach((n, i) => {
      const on = selected === n.id;
      n.mesh.scale.setScalar(on ? 1.5 : 1);
      n.mesh.rotation.y = time * (on ? 1.2 : 0.3) + i;
      n.mesh.position.x = n.base.x + (stage === 1 ? 0.15 * Math.sin(time * 1.4 + i) : 0);
    });
    outer.rotation.set(time * 0.25, time * 0.35, 0);
    inner.rotation.set(-time * 0.4, time * 0.2, 0);
    inner.scale.setScalar(stage === 2 ? 1.2 + 0.08 * Math.sin(time * 2) : 1);
    // camera eases to the stage's view (weighted, no overshoot)
    camera.position.lerp(camTarget, 0.06);
    look.lerp(lookTarget, 0.06);
    camera.lookAt(look);
    renderer.render(scene, camera);
    if (running) raf = requestAnimationFrame(frame);
  };

  const resize = () => {
    const w = canvas.clientWidth || 640;
    const h = canvas.clientHeight || 320;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  resize();

  return {
    setStage(s, snap = false) {
      stage = s;
      const view = [
        { cam: new THREE_.Vector3(-0.6, 0, 14.5), look: new THREE_.Vector3(-0.6, 0, 0) },
        { cam: new THREE_.Vector3(2.2, 0, 13), look: new THREE_.Vector3(2.2, 0, 0) },
        { cam: new THREE_.Vector3(4.6, 0, 9.5), look: new THREE_.Vector3(4.6, 0, 0) },
      ][s] ?? { cam: new THREE_.Vector3(0, 0, 14), look: new THREE_.Vector3() };
      camTarget.copy(view.cam);
      lookTarget.copy(view.look);
      if (snap) {
        camera.position.copy(camTarget);
        look.copy(lookTarget);
        camera.lookAt(look);
      }
    },
    setSelected(d) {
      selected = d;
    },
    setScrub(v) {
      scrub = v;
    },
    setRunning(on) {
      if (on === running) return;
      running = on;
      cancelAnimationFrame(raf);
      if (on) raf = requestAnimationFrame(frame);
    },
    renderOnce() {
      frame(performance.now());
    },
    dispose() {
      running = false;
      cancelAnimationFrame(raf);
      ro.disconnect();
      canvas.removeEventListener("click", onClick);
      disposables.forEach((d) => d.dispose());
      renderer.dispose();
      renderer.forceContextLoss();
    },
  };
}
