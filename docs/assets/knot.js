// A trefoil drawn from the characters used to write Uzbek. No external renderer.
(() => {
  const stage = document.getElementById("knot");
  if (!stage) return;
  const canvas = stage.querySelector("canvas");
  const context = canvas.getContext("2d");
  if (!context) return;

  const control = document.getElementById("animate");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const { cos, sin, PI } = Math;
  const tau = 2 * PI;
  const alphabet = Array.from("OʻzbektiliGʻqHЎзбектилиҒқҲ");
  const strips = 342,
    steps = 72,
    count = strips * steps;
  const points = new Float32Array(count * 6);
  const shape = (t) => [sin(t) + 2 * sin(2 * t), cos(t) - 2 * cos(2 * t), -1.15 * sin(3 * t)];
  const curve = Array.from({ length: strips }, (_, i) => shape((tau * i) / strips));
  function unit(x, y, z) {
    const d = Math.hypot(x, y, z);
    return [x / d, y / d, z / d];
  }
  // Sweep a circle in the plane perpendicular to each tangent.
  function geometry() {
    let n = 0;
    for (let i = 0; i < strips; i++) {
      const t = (tau * i) / strips;
      const [x, y, z] = curve[i];
      const [a, b, c] = unit(cos(t) + 4 * cos(2 * t), -sin(t) + 4 * sin(2 * t), -3.45 * cos(3 * t));
      const [u, v] = unit(b, -a, 0);
      for (let j = 0; j < steps; j++) {
        const phi = (tau * j) / steps;
        const dx = u * cos(phi) - c * v * sin(phi),
          dy = v * cos(phi) + c * u * sin(phi),
          dz = (a * v - b * u) * sin(phi);
        points.set([x + 0.73 * dx, y + 0.73 * dy, z + 0.73 * dz, dx, dy, dz], n);
        n += 6;
      }
    }
  }
  // Render a small palette of reusable glyphs once at startup.
  const atlas = document.createElement("canvas");
  const colors = [
    "#3e0c0c",
    "#650f09",
    "#8a1507",
    "#ae1705",
    "#d22605",
    "#ee3006",
    "#ff3c05",
    "#ff4c0c",
    "#ff5816",
    "#ff6b24",
    "#ff7937",
    "#ff8b4b",
  ];
  const cell = 28;
  function ink() {
    atlas.width = cell * alphabet.length;
    atlas.height = cell * colors.length;
    const ctx = atlas.getContext("2d");
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = "bold 23px monospace";
    colors.forEach((c, j) => {
      ctx.fillStyle = c;
      alphabet.forEach((glyph, i) => ctx.fillText(glyph, cell * (i + 0.5), cell * (j + 0.5)));
    });
  }

  let yaw = 0.16,
    pitch = 0.07,
    roll = 0.25,
    time = 0;
  const glyphs = Uint16Array.from(
    { length: count },
    (_, i) => cell * ((i * 17 + Math.floor(i / steps) * 7) % alphabet.length),
  );
  const depths = new Float32Array(count);
  const layers = Array.from({ length: 110 }, () => []);
  function draw() {
    const w = canvas.width,
      h = canvas.height;
    const cx = cos(pitch),
      sx = sin(pitch),
      cy = cos(yaw),
      sy = sin(yaw),
      cz = cos(roll),
      sz = sin(roll);
    const xx = cz * cy - sz * sx * sy,
      xy = -sz * cx,
      xz = cz * sy + sz * sx * cy;
    const yx = sz * cy + cz * sx * sy,
      yy = cz * cx,
      yz = sz * sy - cz * sx * cy;
    const zx = -cx * sy,
      zy = sx,
      zz = cx * cy;
    const scale = Math.min(w / 7.84, h / 7.66);
    const size = scale * 0.16;
    context.clearRect(0, 0, w, h);
    let x0 = 5,
      x1 = -5,
      y0 = 5,
      y1 = -5;
    for (const layer of layers) layer.length = 0;
    // Project the curve first to keep its optical center stable as it turns.
    for (let i = 0; i < strips; i++) {
      const [x, y, z] = curve[i];
      const a = x * xx + y * xy + z * xz,
        b = x * yx + y * yy + z * yz;
      x0 = Math.min(x0, a);
      x1 = Math.max(x1, a);
      y0 = Math.min(y0, b);
      y1 = Math.max(y1, b);
    }
    for (let i = 0; i < count; i++) {
      const n = i * 6;
      if (points[n + 3] * zx + points[n + 4] * zy + points[n + 5] * zz < -0.08) continue;
      const z = points[n] * zx + points[n + 1] * zy + points[n + 2] * zz;
      depths[i] = z;
      layers[Math.floor(54 + z * 12)].push(i);
    }
    const midX = (w - (x0 + x1) * scale) / 2,
      midY = (h - (y0 + y1) * scale) / 2;
    for (const layer of layers) {
      for (const i of layer) {
        const n = i * 6;
        const x = midX + scale * (points[n] * xx + points[n + 1] * xy + points[n + 2] * xz);
        const y = midY + scale * (points[n] * yx + points[n + 1] * yy + points[n + 2] * yz);
        const normalX = points[n + 3] * xx + points[n + 4] * xy + points[n + 5] * xz;
        const normalY = points[n + 3] * yx + points[n + 4] * yy + points[n + 5] * yz;
        const normalZ = points[n + 3] * zx + points[n + 4] * zy + points[n + 5] * zz;
        const light = 3.1 + 1.65 * depths[i] - 2 * normalX - 3.7 * normalY + 2.6 * normalZ;
        const shade = Math.max(0, Math.min(colors.length - 1, Math.round(light)));
        context.drawImage(
          atlas,
          glyphs[i],
          cell * shade,
          cell,
          cell,
          x - size / 2,
          y - size / 2,
          size,
          size,
        );
      }
    }
  }
  let visible = false,
    playing = !reduce.matches,
    drag = null,
    frame = 0,
    last = 0;
  function update(now) {
    if (now - last >= 1000 / 24) {
      const dt = last ? Math.min(80, now - last) / 1000 : 0;
      time += dt;
      yaw += 0.067 * dt * cos(0.42 * time);
      pitch += 0.056 * dt * cos(0.32 * time);
      roll += 0.105 * dt;
      last = now;
      draw();
    }
    frame = requestAnimationFrame(update);
  }
  function sync() {
    cancelAnimationFrame(frame);
    last = 0;
    if (playing && visible && !drag && !document.hidden) frame = requestAnimationFrame(update);
    control.setAttribute("aria-label", playing ? "Pause rotation" : "Play rotation");
    control.title = control.getAttribute("aria-label");
    stage.classList.toggle("spinning", playing);
  }
  function fit() {
    const density = 2;
    canvas.width = Math.round(canvas.clientWidth * density);
    canvas.height = Math.round(canvas.clientHeight * density);
    draw();
  }
  geometry();
  ink();
  fit();
  stage.classList.add("ready");
  new ResizeObserver(fit).observe(canvas);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }).observe(stage);
  document.addEventListener("visibilitychange", sync);
  reduce.addEventListener("change", () => {
    playing = !reduce.matches;
    sync();
  });
  control.onclick = () => {
    playing = !playing;
    sync();
  };
  canvas.onpointerdown = (e) => {
    if (!e.isPrimary || e.button !== 0) return;
    canvas.setPointerCapture(e.pointerId);
    drag = { x: e.clientX, y: e.clientY, yaw, pitch };
    sync();
  };
  canvas.onpointermove = (e) => {
    if (!drag || !canvas.hasPointerCapture(e.pointerId)) return;
    yaw = drag.yaw + (e.clientX - drag.x) * 0.009;
    pitch = drag.pitch - (e.clientY - drag.y) * 0.009;
    draw();
  };
  canvas.onlostpointercapture = () => {
    drag = null;
    sync();
  };
  canvas.onkeydown = (e) => {
    const delta = {
      ArrowLeft: [-0.16, 0],
      ArrowRight: [0.16, 0],
      ArrowUp: [0, 0.16],
      ArrowDown: [0, -0.16],
    }[e.key];
    if (!delta) return;
    e.preventDefault();
    yaw += delta[0];
    pitch += delta[1];
    draw();
  };
  sync();
})();
