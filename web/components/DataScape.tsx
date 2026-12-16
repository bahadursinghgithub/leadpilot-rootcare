"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

/**
 * 3D hero: a field of data bars whose heights move like a live chart, with a few
 * floating "data points" above. Pure three.js, no extra libraries.
 * - Pauses when off screen or when the tab is hidden (saves battery).
 * - Visitors who turn off motion get one still frame.
 */

const GRID = 18;
const GAP = 1.15;
const LOW = new THREE.Color("#14b8a6"); // teal
const MID = new THREE.Color("#38bdf8"); // sky
const HIGH = new THREE.Color("#f59e0b"); // amber

function heightAt(x: number, z: number, t: number): number {
  const wave = Math.sin(x * 0.45 + t * 0.9) * 0.9 + Math.cos(z * 0.38 - t * 0.7) * 0.8;
  const hill = 2.4 * Math.exp(-((x - 2) ** 2 + (z + 1) ** 2) / 22);
  return Math.max(0.15, 1.4 + wave + hill + Math.sin((x + z) * 0.2 + t * 0.5) * 0.4);
}

function colorFor(h: number, out: THREE.Color): THREE.Color {
  const k = Math.min(1, h / 5);
  return k < 0.5 ? out.copy(LOW).lerp(MID, k * 2) : out.copy(MID).lerp(HIGH, (k - 0.5) * 2);
}

export default function DataScape() {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = host.current;
    if (!el) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    } catch {
      return; // no WebGL: the CSS gradient behind stays visible
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setClearColor(0x000000, 0);
    el.appendChild(renderer.domElement);
    renderer.domElement.setAttribute("aria-hidden", "true");

    const scene = new THREE.Scene();
    scene.fog = new THREE.Fog(0x0b1220, 26, 46);
    const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);

    scene.add(new THREE.AmbientLight(0xffffff, 0.55));
    const sun = new THREE.DirectionalLight(0xffffff, 1.6);
    sun.position.set(8, 14, 6);
    scene.add(sun);
    const rim = new THREE.DirectionalLight(0x38bdf8, 0.8);
    rim.position.set(-10, 6, -8);
    scene.add(rim);

    // Bars: one instanced mesh, a unit box scaled per bar.
    const geo = new THREE.BoxGeometry(0.82, 1, 0.82);
    geo.translate(0, 0.5, 0); // grow from the floor
    const mat = new THREE.MeshStandardMaterial({ roughness: 0.35, metalness: 0.15 });
    const bars = new THREE.InstancedMesh(geo, mat, GRID * GRID);
    const board = new THREE.Group();
    board.add(bars);

    // Floor grid lines.
    const floor = new THREE.GridHelper(GRID * GAP + 2, GRID + 2, 0x1e3a5f, 0x16263f);
    floor.position.y = -0.01;
    board.add(floor);

    // Floating data points + a trend line above the bars.
    const pts: THREE.Vector3[] = [];
    for (let i = 0; i < 14; i++) {
      const x = -9 + i * 1.4;
      pts.push(new THREE.Vector3(x, 6.4 + Math.sin(i * 0.7) * 0.9 + i * 0.12, -3 + Math.cos(i * 0.5) * 2));
    }
    const line = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.8 }),
    );
    board.add(line);
    const dotGeo = new THREE.SphereGeometry(0.16, 16, 16);
    const dotMat = new THREE.MeshBasicMaterial({ color: 0xfde68a });
    const dots = pts.map((p) => {
      const d = new THREE.Mesh(dotGeo, dotMat);
      d.position.copy(p);
      board.add(d);
      return d;
    });
    scene.add(board);

    const m = new THREE.Matrix4();
    const c = new THREE.Color();
    const half = ((GRID - 1) * GAP) / 2;
    function updateBars(t: number) {
      let i = 0;
      for (let gx = 0; gx < GRID; gx++) {
        for (let gz = 0; gz < GRID; gz++) {
          const h = heightAt(gx - GRID / 2, gz - GRID / 2, t);
          m.makeScale(1, h, 1).setPosition(gx * GAP - half, 0, gz * GAP - half);
          bars.setMatrixAt(i, m);
          bars.setColorAt(i, colorFor(h, c));
          i++;
        }
      }
      bars.instanceMatrix.needsUpdate = true;
      if (bars.instanceColor) bars.instanceColor.needsUpdate = true;
      dots.forEach((d, k) => (d.position.y = pts[k].y + Math.sin(t * 1.4 + k) * 0.18));
    }

    // Mouse / touch tilt (smoothed).
    const pointer = { x: 0, y: 0 };
    const tilt = { x: 0, y: 0 };
    function onMove(e: PointerEvent) {
      const r = el!.getBoundingClientRect();
      pointer.x = ((e.clientX - r.left) / r.width) * 2 - 1;
      pointer.y = ((e.clientY - r.top) / r.height) * 2 - 1;
    }
    window.addEventListener("pointermove", onMove, { passive: true });

    function resize() {
      const w = el!.clientWidth || 1;
      const h = el!.clientHeight || 1;
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = "100%";
      renderer.domElement.style.height = "100%";
      camera.aspect = w / h;
      // Pull back on narrow screens so the whole board fits.
      const dist = w < 640 ? 34 : 27;
      camera.position.set(0, dist * 0.55, dist);
      camera.lookAt(0, 1.5, 0);
      camera.updateProjectionMatrix();
    }
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(el);

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let visible = true;
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
    });
    io.observe(el);

    const start = performance.now();
    let frame = 0;
    function render() {
      const t = still ? 2 : (performance.now() - start) / 1000;
      tilt.x += (pointer.x - tilt.x) * 0.05;
      tilt.y += (pointer.y - tilt.y) * 0.05;
      board.rotation.y = (still ? 0.6 : t * 0.08) + tilt.x * 0.35;
      board.rotation.x = tilt.y * 0.08;
      updateBars(t);
      renderer.render(scene, camera);
    }
    function loop() {
      frame = requestAnimationFrame(loop);
      if (visible && !document.hidden) render();
    }
    if (still) render();
    else loop();

    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("pointermove", onMove);
      ro.disconnect();
      io.disconnect();
      geo.dispose();
      mat.dispose();
      dotGeo.dispose();
      dotMat.dispose();
      line.geometry.dispose();
      (line.material as THREE.Material).dispose();
      floor.geometry.dispose();
      (floor.material as THREE.Material).dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);

  return <div ref={host} className="absolute inset-0" />;
}
