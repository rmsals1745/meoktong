// 홈 화면 캡처에서 앱 아이콘 찾기. 전부 이 폰 안에서 계산하고 그림은 어디에도 보내지 않는다. build.py 가 화면에 넣는다.
// 굵게(4×4 칸 색) 훑어 자리를 추리고, 촘촘히(16×16 칸 색) 견줘 정한다. 크기 기준은 가로를 390 으로 줄인 캡처다.
const Scan = (() => {
  const W = 390, IN = .1, sizes = []; for (let s = 42; s <= 74; s += 4) sizes.push(s);
  const plane = (src, w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; const x = c.getContext("2d", { willReadFrequently: true }); x.imageSmoothingQuality = "high"; x.fillStyle = "#fff"; x.fillRect(0, 0, w, h); x.drawImage(src, 0, 0, w, h); return x.getImageData(0, 0, w, h).data; };
  // 색마다 누적 합. 어떤 네모든 덧셈 네 번으로 평균색이 나온다
  const sums = (d, w, h) => [0, 1, 2].map((k) => { const s = new Float64Array((w + 1) * (h + 1)); for (let y = 0; y < h; y++) { let r = 0; for (let x = 0; x < w; x++) { r += d[(y * w + x) * 4 + k]; s[(y + 1) * (w + 1) + x + 1] = s[y * (w + 1) + x + 1] + r; } } return s; });
  const cells = (S, w, x, y, s, n) => { // 가장자리 10% 는 모서리가 둥글어 배경이 비치니 뺀다
    const o = new Float32Array(n * n * 3), a = s * IN, q = (s - 2 * a) / n, W1 = w + 1;
    for (let j = 0; j < n; j++) { const y0 = Math.round(y + a + j * q), y1 = Math.max(y0 + 1, Math.round(y + a + (j + 1) * q)); for (let i = 0; i < n; i++) { const x0 = Math.round(x + a + i * q), x1 = Math.max(x0 + 1, Math.round(x + a + (i + 1) * q)), m = (x1 - x0) * (y1 - y0); for (let k = 0; k < 3; k++) { const T = S[k]; o[(j * n + i) * 3 + k] = (T[y1 * W1 + x1] - T[y0 * W1 + x1] - T[y1 * W1 + x0] + T[y0 * W1 + x0]) / m; } } }
    return o; };
  const gap = (a, b, top = 1e9) => { let s = 0; const lim = top * a.length; for (let i = 0; i < a.length; i++) { s += Math.abs(a[i] - b[i]); if (s > lim) return 1e9; } return s / a.length; };
  const like = (a, b) => { let ma = 0, mb = 0, n = a.length; for (let i = 0; i < n; i++) { ma += a[i]; mb += b[i]; } ma /= n; mb /= n; let p = 0, q = 0, r = 0; for (let i = 0; i < n; i++) { const u = a[i] - ma, v = b[i] - mb; p += u * v; q += u * u; r += v * v; } return p / (Math.sqrt(q * r) || 1); };
  const model = (id, img) => { const n = 160, S = sums(plane(img, n, n), n, n); return { id, o: cells(S, n, 0, 0, n, 1), q: cells(S, n, 0, 0, n, 2), a: cells(S, n, 0, 0, n, 4), b: cells(S, n, 0, 0, n, 16) }; };
  async function find(shot, models, opt = {}) {
    const { rough = 26, fine = 21, same = .86 } = opt, h = Math.round(shot.height / shot.width * W), S = sums(plane(shot, W, h), W, h), got = [];
    // 큰 칸의 평균색이 다르면 작은 칸은 볼 것도 없다(1칸 → 4칸 → 16칸). 거르는 순서일 뿐 답은 같다
    let t = performance.now();
    for (const s of sizes) for (let y = 0; y + s <= h; y += 2) {
      if (performance.now() - t > 40) { await new Promise((k) => setTimeout(k)); t = performance.now(); }  // 화면이 얼지 않게 숨을 돌린다
      for (let x = 0; x + s <= W; x += 2) {
        const o = cells(S, W, x, y, s, 1); let q = null, c = null;
        for (const m of models) {
          if (Math.abs(o[0] - m.o[0]) + Math.abs(o[1] - m.o[1]) + Math.abs(o[2] - m.o[2]) > 3 * rough + 6) continue;
          q = q || cells(S, W, x, y, s, 2); if (gap(q, m.q, rough + 2) > rough + 2) continue;
          c = c || cells(S, W, x, y, s, 4); const g = gap(c, m.a, rough); if (g < rough) got.push([g, m, x, y, s]);
        }
      }
    }
    got.sort((p, q) => p[0] - q[0]);
    const seen = new Map(), out = [];
    for (const [, m, x, y, s] of got) { // 그림마다 좋은 자리 여섯 곳만 촘촘히 본다
      const L = seen.get(m) || []; if (L.length >= 6 || L.some((p) => Math.abs(p[0] - x) < 9 && Math.abs(p[1] - y) < 9 && Math.abs(p[2] - s) < 5)) continue; L.push([x, y, s]); seen.set(m, L);
      let b = null;
      for (let ds = -3; ds <= 3; ds++) for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) { const X = x + dx, Y = y + dy, Z = s + ds; if (X < 0 || Y < 0 || X + Z > W || Y + Z > h) continue; const c = cells(S, W, X, Y, Z, 16), g = gap(c, m.b, b ? b.g : 60); if (!b || g < b.g) b = { id: m.id, g, x: X, y: Y, s: Z, c }; }
      if (b && b.g < 1e8) { b.r = like(b.c, m.b); delete b.c; if (b.g < fine && b.r > same) out.push(b); }
    }
    out.sort((p, q) => (p.g - 40 * p.r) - (q.g - 40 * q.r));
    const keep = [];
    for (const b of out) if (!keep.some((k) => k.id === b.id || Math.abs(k.x + k.s / 2 - b.x - b.s / 2) < 20 && Math.abs(k.y + k.s / 2 - b.y - b.s / 2) < 20)) keep.push(b);
    return keep;
  }
  return { model, find };
})();
