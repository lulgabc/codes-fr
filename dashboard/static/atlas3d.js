import {
  AdditiveBlending,
  AmbientLight,
  AxesHelper,
  BufferAttribute,
  BufferGeometry,
  Color,
  DirectionalLight,
  DoubleSide,
  Float32BufferAttribute,
  GridHelper,
  Group,
  HemisphereLight,
  Line,
  LineBasicMaterial,
  Mesh,
  MeshBasicMaterial,
  MeshPhongMaterial,
  MeshStandardMaterial,
  OrbitControls,
  PerspectiveCamera,
  Points,
  PointsMaterial,
  QuadraticBezierCurve3,
  Raycaster,
  RingGeometry,
  Scene,
  SphereGeometry,
  TorusGeometry,
  Vector2,
  Vector3,
  WebGLRenderer,
} from "./vendor/three.bundle.min.js";

const DOMAIN_META = {
  constitution: { label: "Constitution (1958)", color: 0xfacc15 },
  social_health: { label: "Social, Labor & Health", color: 0x10b981 },
  tax_finance: { label: "Tax, Finance & Insurance", color: 0xf59e0b },
  civil_commerce: { label: "Civil, Commerce & IP", color: 0x38bdf8 },
  penal_justice: { label: "Penal & Justice", color: 0xf43f5e },
  environment_rural: { label: "Environment, Rural & Urban", color: 0x34d399 },
  admin_public: { label: "Public Admin & Territories", color: 0xa78bfa },
  education_defense_other: { label: "Education, Defense & Other", color: 0x94a3b8 },
};

function heatColor(ratio) {
  const t = Math.max(0, Math.min(1, ratio));
  const c = new Color();
  if (t < 0.5) {
    c.lerpColors(new Color(0x14b8a6), new Color(0xf59e0b), t * 2);
  } else {
    c.lerpColors(new Color(0xf59e0b), new Color(0xef4444), (t - 0.5) * 2);
  }
  return c;
}

// Exact mirror of French statutory formulas in Lean 4 / FrLaw.SeveranceSlice & InaptitudeSlice (for visual surface)
function post2017SeveranceEur(months, salaryEur) {
  if (months < 8) return 0;
  if (months <= 120) return salaryEur * (months / 48);
  return salaryEur * (2.5 + (months - 120) / 36);
}

function pre2017SeveranceEur(months, salaryEur) {
  if (months < 12) return 0;
  if (months <= 120) return salaryEur * (months / 60);
  return salaryEur * (2.0 + (months - 120) / 36);
}

function inaptitudeSeveranceEur(months, salaryEur) {
  // L. 1226-14: waives 8m cliff, doubles R. 1234-2 formula
  const baseMonths = months <= 120 ? months / 48 : 2.5 + (months - 120) / 36;
  return 2 * salaryEur * baseMonths;
}

function buildSurfaceMesh(mList, sList, fnAmount, material) {
  const cols = mList.length;
  const rows = sList.length;
  const positions = new Float32Array(cols * rows * 3);
  const indices = [];

  for (let i = 0; i < cols; i++) {
    const m = mList[i];
    const x = (m - 120) / 10;
    for (let j = 0; j < rows; j++) {
      const s = sList[j];
      const z = (s - 4750) / 360;
      const amt = fnAmount(m, s);
      const y = amt / 4800 - 4.0;
      const idx = (i * rows + j) * 3;
      positions[idx] = x;
      positions[idx + 1] = y;
      positions[idx + 2] = z;
    }
  }

  for (let i = 0; i < cols - 1; i++) {
    // Skip bridging across explicit cliff jump vertices (m=7.99->8.0 and m=11.99->12.0)
    if (Math.abs(mList[i + 1] - mList[i]) < 0.05) continue;
    for (let j = 0; j < rows - 1; j++) {
      const a = i * rows + j;
      const b = (i + 1) * rows + j;
      const c = (i + 1) * rows + (j + 1);
      const d = i * rows + (j + 1);
      indices.push(a, b, d, b, c, d);
    }
  }

  const geo = new BufferGeometry();
  geo.setAttribute("position", new BufferAttribute(positions, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return new Mesh(geo, material);
}

function buildSurfaceGridLines(mList, sList, fnAmount, color, opacity) {
  const verts = [];
  const sampleMs = mList.filter((m) => Number.isInteger(m) && (m % 24 === 0 || m === 8 || m === 12 || m === 120));
  for (const m of sampleMs) {
    const x = (m - 120) / 10;
    for (let j = 0; j < sList.length - 1; j++) {
      const s0 = sList[j];
      const s1 = sList[j + 1];
      verts.push(x, fnAmount(m, s0) / 4800 - 4.0 + 0.02, (s0 - 4750) / 360);
      verts.push(x, fnAmount(m, s1) / 4800 - 4.0 + 0.02, (s1 - 4750) / 360);
    }
  }
  const geo = new BufferGeometry();
  geo.setAttribute("position", new Float32BufferAttribute(verts, 3));
  return new Line(geo, new LineBasicMaterial({ color, transparent: true, opacity }));
}

export function initAtlas3D(appData, callbacks) {
  const stageWrap = document.getElementById("atlas-stage-wrap");
  const canvasHost = document.getElementById("atlas-canvas-host");
  const tooltipEl = document.getElementById("atlas-tooltip");
  const inspectorEl = document.getElementById("atlas-inspector");
  const legendEl = document.getElementById("atlas-legend");

  const btnGalaxy = document.getElementById("atlas-scene-galaxy");
  const btnSurfaces = document.getElementById("atlas-scene-surfaces");
  const galaxyControlsEl = document.getElementById("atlas-galaxy-controls");
  const surfaceControlsEl = document.getElementById("atlas-surface-controls");
  const colorSelect = document.getElementById("atlas-color-mode");
  const edgesSelect = document.getElementById("atlas-edge-limit");
  const toggle2008 = document.getElementById("atlas-layer-2008");
  const toggle2017 = document.getElementById("atlas-layer-2017");
  const toggleInapt = document.getElementById("atlas-layer-inapt");
  const motionBtn = document.getElementById("atlas-motion-toggle");
  const resetBtn = document.getElementById("atlas-reset-cam");

  if (!stageWrap || !canvasHost || !appData?.atlas_3d) {
    return { setActive() {}, setScene() {} };
  }

  let renderer;
  try {
    renderer = new WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  } catch (err) {
    canvasHost.textContent = `WebGL unavailable in this browser (${err.message}). Use the 2D audit tables and REST inspector tabs above.`;
    canvasHost.classList.add("atlas-fallback-msg");
    return { setActive() {}, setScene() {} };
  }

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  renderer.setPixelRatio(dpr);
  renderer.setClearColor(0x0b101b, 1);
  canvasHost.replaceChildren(renderer.domElement);

  const scene = new Scene();
  const camera = new PerspectiveCamera(46, 16 / 9, 0.1, 250);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.maxDistance = 85;
  controls.minDistance = 6;

  // Lighting
  scene.add(new AmbientLight(0xdbeafe, 0.72));
  scene.add(new HemisphereLight(0xf8fafc, 0x1e293b, 0.55));
  const dirLight = new DirectionalLight(0xffffff, 1.15);
  dirLight.position.set(18, 28, 22);
  scene.add(dirLight);
  const rimLight = new DirectionalLight(0x38bdf8, 0.45);
  rimLight.position.set(-20, 10, -18);
  scene.add(rimLight);

  // Subtle ambient starfield
  const starVerts = [];
  for (let i = 0; i < 420; i++) {
    const theta = (i * 2.39996) % (Math.PI * 2);
    const r = 34 + (i % 27) * 1.4;
    const y = ((i * 7) % 40) - 18;
    starVerts.push(r * Math.cos(theta), y, r * Math.sin(theta));
  }
  const starGeo = new BufferGeometry();
  starGeo.setAttribute("position", new Float32BufferAttribute(starVerts, 3));
  scene.add(new Points(starGeo, new PointsMaterial({ color: 0x64748b, size: 0.18, transparent: true, opacity: 0.5 })));

  /* ==================== SCENE 1: 77-CODE GALAXY ==================== */
  const galaxyGroup = new Group();
  scene.add(galaxyGroup);
  const gridGalaxy = new GridHelper(48, 24, 0x1e293b, 0x131c2e);
  gridGalaxy.position.y = -5.2;
  galaxyGroup.add(gridGalaxy);

  const galaxyData = appData.atlas_3d.galaxy;
  const nodeMeshes = [];
  const sphereGeo = new SphereGeometry(1, 24, 20);
  const maxDangling1k = Math.max(1, ...galaxyData.nodes.map((n) => n.dangling_per_1k || 0));
  const maxAbrog = Math.max(1, ...galaxyData.nodes.map((n) => n.abrogated_targets || 0));

  for (const n of galaxyData.nodes) {
    const scale = n.domain === "constitution" ? 0.92 : 0.32 + 0.19 * Math.log10((n.active_articles || 1) + 10);
    const mat = new MeshStandardMaterial({
      color: DOMAIN_META[n.domain]?.color ?? 0x94a3b8,
      emissive: 0x090d16,
      emissiveIntensity: 0.45,
      roughness: 0.35,
      metalness: 0.15,
    });
    const mesh = new Mesh(sphereGeo, mat);
    mesh.position.set(n.pos[0], n.pos[1], n.pos[2]);
    mesh.scale.setScalar(scale);
    mesh.userData = { kind: "code", node: n, baseScale: scale };
    galaxyGroup.add(mesh);
    nodeMeshes.push(mesh);

    if (n.domain === "constitution") {
      const crown = new Mesh(
        new TorusGeometry(1.45, 0.06, 12, 48),
        new MeshBasicMaterialColor(0xfacc15)
      );
      crown.rotation.x = Math.PI / 2;
      crown.position.copy(mesh.position);
      galaxyGroup.add(crown);
    } else if ((n.cross_in || 0) + (n.cross_out || 0) > 1200) {
      const halo = new Mesh(
        new RingGeometry(scale * 1.25, scale * 1.45, 32),
        new MeshBasicMaterial({ color: 0x38bdf8, side: DoubleSide, transparent: true, opacity: 0.42 })
      );
      halo.rotation.x = -Math.PI / 2;
      halo.position.set(n.pos[0], n.pos[1] - 0.05, n.pos[2]);
      galaxyGroup.add(halo);
    }
  }

  function MeshBasicMaterialColor(hex) {
    return new MeshStandardMaterial({ color: hex, emissive: hex, emissiveIntensity: 0.8 });
  }

  // Build elevated 3D quadratic Bezier cross-code arcs
  const edgeRecords = [];
  const edgesContainer = new Group();
  galaxyGroup.add(edgesContainer);
  const maxEdgeCount = Math.max(1, galaxyData.edges[0]?.[2] || 1);

  for (let i = 0; i < galaxyData.edges.length; i++) {
    const [sIdx, dIdx, count] = galaxyData.edges[i];
    const srcNode = galaxyData.nodes[sIdx];
    const dstNode = galaxyData.nodes[dIdx];
    if (!srcNode || !dstNode) continue;

    const p0 = new Vector3(...srcNode.pos);
    const p2 = new Vector3(...dstNode.pos);
    const mid = new Vector3().addVectors(p0, p2).multiplyScalar(0.5);
    const dist = p0.distanceTo(p2);
    mid.y += Math.min(7.5, 1.4 + dist * 0.22);

    const curve = new QuadraticBezierCurve3(p0, mid, p2);
    const pts = curve.getPoints(18);
    const geo = new BufferGeometry().setFromPoints(pts);
    const weight = Math.log10(count + 1) / Math.log10(maxEdgeCount + 1);
    const mat = new LineBasicMaterial({
      color: 0x475569,
      transparent: true,
      opacity: 0.12 + 0.34 * weight,
      blending: AdditiveBlending,
      depthWrite: false,
    });
    const line = new Line(geo, mat);
    edgesContainer.add(line);
    edgeRecords.push({ rank: i, srcIdx: sIdx, dstIdx: dIdx, count, weight, line, baseOpacity: 0.12 + 0.34 * weight });
  }

  let selectedCodeIdx = null;
  let hoveredMesh = null;

  function applyGalaxyStyling() {
    const mode = colorSelect?.value || "domain";
    const edgeLimit = Number(edgesSelect?.value || 200);

    for (const m of nodeMeshes) {
      const n = m.userData.node;
      let col;
      if (mode === "dangling_per_1k") {
        col = heatColor(Math.sqrt((n.dangling_per_1k || 0) / maxDangling1k));
      } else if (mode === "abrogated") {
        col = heatColor(Math.sqrt((n.abrogated_targets || 0) / maxAbrog));
      } else {
        col = new Color(DOMAIN_META[n.domain]?.color ?? 0x94a3b8);
      }

      const isSelected = selectedCodeIdx === n.idx;
      const connected =
        selectedCodeIdx === null ||
        isSelected ||
        edgeRecords.some(
          (e) =>
            e.rank < edgeLimit &&
            ((e.srcIdx === selectedCodeIdx && e.dstIdx === n.idx) || (e.dstIdx === selectedCodeIdx && e.srcIdx === n.idx))
        );

      m.material.color.copy(col);
      m.material.emissive.copy(col);
      m.material.emissiveIntensity = isSelected ? 1.15 : connected ? 0.38 : 0.08;
      m.material.opacity = connected ? 1.0 : 0.25;
      m.material.transparent = !connected;
      m.scale.setScalar(m.userData.baseScale * (isSelected ? 1.38 : 1.0));
    }

    for (const e of edgeRecords) {
      const withinLimit = e.rank < edgeLimit;
      if (selectedCodeIdx === null) {
        e.line.visible = withinLimit;
        e.line.material.color.setHex(0x64748b);
        e.line.material.opacity = e.baseOpacity;
      } else {
        const isOut = e.srcIdx === selectedCodeIdx;
        const isIn = e.dstIdx === selectedCodeIdx;
        e.line.visible = isOut || isIn || withinLimit;
        if (isOut) {
          e.line.material.color.setHex(0xf59e0b);
          e.line.material.opacity = 0.88;
        } else if (isIn) {
          e.line.material.color.setHex(0x38bdf8);
          e.line.material.opacity = 0.88;
        } else {
          e.line.material.color.setHex(0x334155);
          e.line.material.opacity = 0.04;
        }
      }
    }
  }

  /* ==================== SCENE 2: LABOR LAW 3D SURFACES ==================== */
  const surfacesGroup = new Group();
  surfacesGroup.visible = false;
  scene.add(surfacesGroup);

  const gridSurf = new GridHelper(28, 14, 0x334155, 0x162032);
  gridSurf.position.y = -4.02;
  surfacesGroup.add(gridSurf);
  const axes = new AxesHelper(4);
  axes.position.set(-12.5, -4.0, -9.5);
  surfacesGroup.add(axes);

  // Build M values with crisp discontinuous split points at m=7.99/8.0 (2017 cliff) and m=11.99/12.0 (2008 cliff)
  const mList = [];
  for (let m = 0; m <= 240; m += 4) {
    mList.push(m);
    if (m === 4) {
      mList.push(7.99, 8.0);
    }
    if (m === 8) {
      mList.push(11.99, 12.0);
    }
  }
  const sList = [];
  for (let s = 1500; s <= 8000; s += 260) {
    sList.push(s);
  }

  const mesh2017 = buildSurfaceMesh(
    mList,
    sList,
    post2017SeveranceEur,
    new MeshPhongMaterial({
      color: 0x10b981,
      emissive: 0x064e3b,
      emissiveIntensity: 0.32,
      shininess: 40,
      side: DoubleSide,
      transparent: true,
      opacity: 0.88,
    })
  );
  const wire2017 = buildSurfaceGridLines(mList, sList, post2017SeveranceEur, 0x6ee7b7, 0.35);

  const mesh2008 = buildSurfaceMesh(
    mList,
    sList,
    pre2017SeveranceEur,
    new MeshPhongMaterial({
      color: 0xf59e0b,
      emissive: 0x78350f,
      emissiveIntensity: 0.28,
      shininess: 25,
      side: DoubleSide,
      transparent: true,
      opacity: 0.62,
    })
  );
  const wire2008 = buildSurfaceGridLines(mList, sList, pre2017SeveranceEur, 0xfcd34d, 0.32);

  const meshInapt = buildSurfaceMesh(
    mList,
    sList,
    inaptitudeSeveranceEur,
    new MeshPhongMaterial({
      color: 0x3b82f6,
      emissive: 0x1e3a8a,
      emissiveIntensity: 0.35,
      shininess: 50,
      side: DoubleSide,
      transparent: true,
      opacity: 0.62,
    })
  );
  const wireInapt = buildSurfaceGridLines(mList, sList, inaptitudeSeveranceEur, 0x93c5fd, 0.3);

  surfacesGroup.add(mesh2017, wire2017, mesh2008, wire2008, meshInapt, wireInapt);

  // Witness markers on the 3D proof surfaces
  const witnessMeshes = [];
  const pinGeo = new SphereGeometry(0.28, 16, 14);
  for (const w of appData.atlas_3d.witnesses || []) {
    const colorHex =
      w.regime === "ieee754" ? 0xfbbf24 : w.regime === "inaptitude" ? 0x60a5fa : 0xf43f5e;
    const mat = new MeshStandardMaterial({
      color: colorHex,
      emissive: colorHex,
      emissiveIntensity: 0.85,
      roughness: 0.25,
    });
    const m = new Mesh(pinGeo, mat);
    const clampedSal = Math.max(1500, Math.min(8000, Number(w.salary_eur || 3000)));
    const x = (Number(w.months) - 120) / 10;
    const z = (clampedSal - 4750) / 360;
    const y = Number(w.amount_eur || 0) / 4800 - 4.0 + 0.35;
    m.position.set(x, y, z);
    m.userData = { kind: "witness", witness: w, baseScale: 1.0 };
    surfacesGroup.add(m);
    witnessMeshes.push(m);
  }

  function applySurfaceLayers() {
    const show2017 = toggle2017 ? toggle2017.checked : true;
    const show2008 = toggle2008 ? toggle2008.checked : true;
    const showInapt = toggleInapt ? toggleInapt.checked : true;
    mesh2017.visible = wire2017.visible = show2017;
    mesh2008.visible = wire2008.visible = show2008;
    meshInapt.visible = wireInapt.visible = showInapt;
  }

  /* ==================== SCENE SWITCHING, CAMERA & INSPECTOR ==================== */
  let currentScene = "galaxy";
  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  let autoRotate = !reducedMotionQuery.matches;

  function syncMotionButton() {
    controls.autoRotate = autoRotate && isActiveTab && !isSkipped && !document.hidden;
    controls.autoRotateSpeed = 0.55;
    if (motionBtn) {
      motionBtn.textContent = autoRotate ? "Pause rotation" : "Resume rotation";
    }
  }

  function resetCamera() {
    if (currentScene === "galaxy") {
      camera.position.set(0, 17, 34);
      controls.target.set(0, 2, 0);
    } else {
      camera.position.set(17, 13, 21);
      controls.target.set(0, 2.5, 0);
    }
    controls.update();
  }

  function renderLegend() {
    if (!legendEl) return;
    if (currentScene === "galaxy") {
      const mode = colorSelect?.value || "domain";
      if (mode === "domain") {
        legendEl.replaceChildren(
          ...Object.entries(DOMAIN_META).map(([, meta]) => {
            const chip = document.createElement("span");
            chip.className = "atlas-legend-chip";
            const dot = document.createElement("span");
            dot.className = "atlas-swatch";
            dot.style.backgroundColor = `#${meta.color.toString(16).padStart(6, "0")}`;
            chip.append(dot, document.createTextNode(meta.label));
            return chip;
          })
        );
      } else {
        legendEl.replaceChildren(
          makeChip("#14b8a6", "Low fault rate"),
          makeChip("#f59e0b", "Elevated"),
          makeChip("#ef4444", mode === "dangling_per_1k" ? "Highest dangling / 1k" : "Highest abrogated"),
          makeChip("#38bdf8", "Selected incoming arcs"),
          makeChip("#f59e0b", "Selected outgoing arcs")
        );
      }
    } else {
      legendEl.replaceChildren(
        makeChip("#10b981", "2017 Macron Regime (L. 1234-9 >= 8m)"),
        makeChip("#f59e0b", "2008 Pre-Reform (>= 12m, strictly beneath)"),
        makeChip("#3b82f6", "L. 1226-14 Inaptitude (0m waiver, 2x)"),
        makeChip("#f43f5e", "Lean 4 Theorem Witnesses"),
        makeChip("#fbbf24", "Publicodes .5c Rounding Diffs")
      );
    }
  }

  function makeChip(color, text) {
    const chip = document.createElement("span");
    chip.className = "atlas-legend-chip";
    const dot = document.createElement("span");
    dot.className = "atlas-swatch";
    dot.style.backgroundColor = color;
    chip.append(dot, document.createTextNode(text));
    return chip;
  }

  function renderDefaultInspector() {
    if (!inspectorEl) return;
    inspectorEl.replaceChildren();
    const h = document.createElement("h3");
    const p = document.createElement("p");
    if (currentScene === "galaxy") {
      h.textContent = "77 Active French Texts · Cross-Code Citation Galaxy";
      p.textContent =
        `Showing Top ${edgesSelect?.value || 200} directed code pairs across ${galaxyData.total_cross_edges.toLocaleString("en-US")} active-to-active links (${galaxyData.total_cross_pairs.toLocaleString("en-US")} pairs). Click any node to isolate its cross-code links and inspect its top cited article.`;
    } else {
      h.textContent = "Code du travail Formal Proof Surfaces (T3, T4, T7, T8)";
      p.textContent =
        "Visualizing L. 1234-9 (7m -> 8m statutory cliff), 10-year continuity at 120m, strict dominance of 2017 Macron reform over 2008 law, and L. 1226-14 occupational inaptitude 2x waiver. Click any glowing witness pin to load it into the 3-engine lab.";
    }
    inspectorEl.append(h, p);
  }

  function inspectCode(node) {
    if (!inspectorEl) return;
    selectedCodeIdx = node.idx;
    applyGalaxyStyling();

    const outbound = edgeRecords
      .filter((e) => e.srcIdx === node.idx)
      .sort((a, b) => b.count - a.count)
      .slice(0, 5);
    const inbound = edgeRecords
      .filter((e) => e.dstIdx === node.idx)
      .sort((a, b) => b.count - a.count)
      .slice(0, 5);

    inspectorEl.replaceChildren();
    const h = document.createElement("h3");
    h.textContent = node.titre;
    const cidLine = document.createElement("p");
    cidLine.className = "mono";
    cidLine.textContent = `${node.code_cid} · ${DOMAIN_META[node.domain]?.label || node.domain}`;

    const stats = document.createElement("p");
    stats.textContent = `Active: ${node.active_articles.toLocaleString("en-US")} | Internal dangling: ${node.internal_dangling.toLocaleString("en-US")} (${node.dangling_per_1k}/1k) | Abrogated targets: ${node.abrogated_targets.toLocaleString("en-US")} | Cross-code in/out: ${node.cross_in.toLocaleString("en-US")} / ${node.cross_out.toLocaleString("en-US")}`;

    inspectorEl.append(h, cidLine, stats);

    if (node.top_hub && callbacks?.openArticleModal) {
      const hubBtn = document.createElement("button");
      hubBtn.type = "button";
      hubBtn.className = "article-btn";
      hubBtn.textContent = `Inspect most-cited article: ${node.top_hub.raw_num} (${node.top_hub.in_degree} refs)`;
      hubBtn.addEventListener("click", () => callbacks.openArticleModal(node.top_hub.legi_id, node.top_hub.raw_num));
      inspectorEl.append(hubBtn);
    }

    if (outbound.length || inbound.length) {
      const rel = document.createElement("p");
      rel.className = "hint";
      const outTxt = outbound.map((e) => `${galaxyData.nodes[e.dstIdx]?.titre} (${e.count})`).join(", ");
      const inTxt = inbound.map((e) => `${galaxyData.nodes[e.srcIdx]?.titre} (${e.count})`).join(", ");
      rel.textContent =
        (outTxt ? `Top cites -> ${outTxt}. ` : "") + (inTxt ? `Top cited by <- ${inTxt}.` : "");
      inspectorEl.append(rel);
    }

    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.className = "preset-btn";
    clearBtn.textContent = "Clear node selection";
    clearBtn.addEventListener("click", () => {
      selectedCodeIdx = null;
      applyGalaxyStyling();
      renderDefaultInspector();
    });
    inspectorEl.append(clearBtn);
  }

  function inspectWitness(w) {
    if (!inspectorEl) return;
    inspectorEl.replaceChildren();
    const h = document.createElement("h3");
    h.textContent = w.label;
    const thm = document.createElement("p");
    thm.className = "mono";
    thm.textContent = `Lean theorem: ${w.theorem}`;
    const vals = document.createElement("p");
    vals.textContent = `Seniority: ${w.months} months | Ref salary: ${Number(w.salary_eur).toLocaleString("en-US")} EUR/mo | Exact statutory amount: ${Number(w.amount_eur).toLocaleString("en-US")} EUR${w.diff_cents ? ` (Publicodes float diff: ${w.diff_cents} cent)` : ""}`;
    inspectorEl.append(h, thm, vals);

    if (w.lab_input && callbacks?.loadLabVector && callbacks?.selectLabTab) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "primary-btn";
      btn.textContent = "Load witness in 3-engine Lab";
      btn.addEventListener("click", () => {
        callbacks.selectLabTab();
        callbacks.loadLabVector(w.lab_input);
      });
      inspectorEl.append(btn);
    }
  }

  function setScene(nextScene) {
    currentScene = nextScene === "surfaces" ? "surfaces" : "galaxy";
    galaxyGroup.visible = currentScene === "galaxy";
    surfacesGroup.visible = currentScene === "surfaces";
    if (btnGalaxy && btnSurfaces) {
      const isGal = currentScene === "galaxy";
      btnGalaxy.classList.toggle("active", isGal);
      btnGalaxy.setAttribute("aria-pressed", String(isGal));
      btnSurfaces.classList.toggle("active", !isGal);
      btnSurfaces.setAttribute("aria-pressed", String(!isGal));
    }
    if (galaxyControlsEl) galaxyControlsEl.hidden = currentScene !== "galaxy";
    if (surfaceControlsEl) surfaceControlsEl.hidden = currentScene !== "surfaces";
    resetCamera();
    renderLegend();
    renderDefaultInspector();
  }

  /* ==================== INTERACTION (HOVER & CLICK) ==================== */
  const raycaster = new Raycaster();
  const pointer = new Vector2();

  function pickInteractive(clientX, clientY) {
    const rect = renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const pool = currentScene === "galaxy" ? nodeMeshes : witnessMeshes;
    const hits = raycaster.intersectObjects(pool, false);
    return hits[0]?.object || null;
  }

  renderer.domElement.addEventListener("pointermove", (ev) => {
    const hit = pickInteractive(ev.clientX, ev.clientY);
    hoveredMesh = hit;
    renderer.domElement.style.cursor = hit ? "pointer" : "grab";
    if (!tooltipEl) return;
    if (!hit) {
      tooltipEl.hidden = true;
      return;
    }
    const rect = stageWrap.getBoundingClientRect();
    tooltipEl.hidden = false;
    tooltipEl.style.left = `${Math.min(rect.width - 230, Math.max(12, ev.clientX - rect.left + 12))}px`;
    tooltipEl.style.top = `${Math.max(12, ev.clientY - rect.top - 12)}px`;
    if (hit.userData.kind === "code") {
      const n = hit.userData.node;
      tooltipEl.textContent = `${n.titre} — ${n.active_articles.toLocaleString("en-US")} art. (${n.dangling_per_1k}/1k dangling)`;
    } else {
      tooltipEl.textContent = hit.userData.witness.label;
    }
  });

  renderer.domElement.addEventListener("pointerleave", () => {
    if (tooltipEl) tooltipEl.hidden = true;
    hoveredMesh = null;
  });

  let downXY = null;
  renderer.domElement.addEventListener("pointerdown", (ev) => {
    downXY = [ev.clientX, ev.clientY];
  });
  renderer.domElement.addEventListener("pointerup", (ev) => {
    if (!downXY) return;
    const dx = ev.clientX - downXY[0];
    const dy = ev.clientY - downXY[1];
    downXY = null;
    if (dx * dx + dy * dy > 36) return; // drag, not click
    const hit = pickInteractive(ev.clientX, ev.clientY);
    if (!hit) return;
    if (hit.userData.kind === "code") {
      inspectCode(hit.userData.node);
    } else if (hit.userData.kind === "witness") {
      inspectWitness(hit.userData.witness);
    }
  });

  /* ==================== LIFECYCLE & RESIZE ==================== */
  let rafId = null;
  let isActiveTab = false;
  let isSkipped = false;

  function resizeCanvas() {
    const w = Math.max(320, canvasHost.clientWidth || stageWrap.clientWidth || 800);
    const h = Math.max(420, Math.min(620, Math.round(w * 0.56)));
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  }

  function renderFrame() {
    rafId = null;
    if (!isActiveTab || isSkipped || document.hidden) return;
    controls.update();
    if (hoveredMesh && hoveredMesh.userData.kind === "witness") {
      hoveredMesh.scale.setScalar(1.35);
    }
    for (const wm of witnessMeshes) {
      if (wm !== hoveredMesh) wm.scale.setScalar(1.0);
    }
    renderer.render(scene, camera);
    rafId = requestAnimationFrame(renderFrame);
  }

  function startOrStopLoop() {
    syncMotionButton();
    if (isActiveTab && !isSkipped && !document.hidden) {
      resizeCanvas();
      controls.update();
      renderer.render(scene, camera);
      if (rafId === null) rafId = requestAnimationFrame(renderFrame);
    } else if (rafId !== null) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
  }

  // Modern Web Guidance: pause heavy WebGL render loop via contentvisibilityautostatechange (+ IntersectionObserver fallback)
  stageWrap.addEventListener("contentvisibilityautostatechange", (event) => {
    isSkipped = Boolean(event.skipped);
    startOrStopLoop();
  });
  if (!("contentVisibility" in document.documentElement.style) && "IntersectionObserver" in window) {
    const io = new IntersectionObserver(
      (entries) => {
        isSkipped = !entries.some((e) => e.isIntersecting);
        startOrStopLoop();
      },
      { rootMargin: "200px" }
    );
    io.observe(stageWrap);
  }

  if ("ResizeObserver" in window) {
    new ResizeObserver(() => {
      if (isActiveTab && !isSkipped) resizeCanvas();
    }).observe(canvasHost);
  }
  document.addEventListener("visibilitychange", startOrStopLoop);

  if (btnGalaxy) btnGalaxy.addEventListener("click", () => setScene("galaxy"));
  if (btnSurfaces) btnSurfaces.addEventListener("click", () => setScene("surfaces"));
  if (colorSelect) colorSelect.addEventListener("change", () => { applyGalaxyStyling(); renderLegend(); });
  if (edgesSelect) edgesSelect.addEventListener("change", applyGalaxyStyling);
  if (toggle2008) toggle2008.addEventListener("change", applySurfaceLayers);
  if (toggle2017) toggle2017.addEventListener("change", applySurfaceLayers);
  if (toggleInapt) toggleInapt.addEventListener("change", applySurfaceLayers);
  if (motionBtn) {
    motionBtn.addEventListener("click", () => {
      autoRotate = !autoRotate;
      syncMotionButton();
    });
  }
  if (resetBtn) resetBtn.addEventListener("click", resetCamera);

  applyGalaxyStyling();
  applySurfaceLayers();
  setScene("galaxy");

  return {
    setActive(active) {
      isActiveTab = Boolean(active);
      if (isActiveTab) {
        isSkipped = false;
      }
      startOrStopLoop();
    },
    setScene,
  };
}
