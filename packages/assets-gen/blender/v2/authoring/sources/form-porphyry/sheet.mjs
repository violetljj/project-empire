// CPU orthographic check of the submitted GLB+VAT. Render each tier's actual index stream.
// This is a neutral material and silhouette probe, not a screen shot from the client.
import { existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve, basename } from 'node:path';
import { readFile, writeFile } from 'node:fs/promises';
const sharp = createRequire(resolve('tools/desktop-assets/package.json'))('sharp');
sharp.concurrency(1);
const clamp = (x, maximum = 1) => Math.min(maximum, Math.max(0, x));
const deg = (x) => (x * Math.PI) / 180;
function pose(meta, vertices, frame, yaw, pitch) {
  const {
    bounds: { min, max },
    frames,
    atlas: { width },
    vertices: n,
  } = meta;
  const co = new Float32Array(n * 3),
    s = Math.sin(deg(yaw)),
    c = Math.cos(deg(yaw)),
    t = Math.sin(deg(pitch)),
    a = Math.cos(deg(pitch));
  for (let i = 0; i < n; i++) {
    const j = 3 * ((Math.floor(i / width) * frames + frame) * width + (i % width));
    const x = min[0] + (vertices[j] * (max[0] - min[0])) / 65535;
    const y = min[1] + (vertices[j + 1] * (max[1] - min[1])) / 65535;
    const z = min[2] + (vertices[j + 2] * (max[2] - min[2])) / 65535;
    const f = x * s + z * c;
    co[3 * i] = x * c - z * s;
    co[3 * i + 1] = -a * y + f * t;
    co[3 * i + 2] = f * a + y * t;
  }
  return co;
}
const W = 848,
  H = 826;
function fit(list) {
  let x0 = 1e4,
    y0 = x0,
    x1 = -1e4,
    y1 = x1;
  for (const v of list) {
    for (let i = 0; i < v.length; i += 3) {
      const x = v[i],
        y = v[i + 1];
      if (x < x0) x0 = x;
      if (x > x1) x1 = x;
      if (y < y0) y0 = y;
      if (y > y1) y1 = y;
    }
  }
  const scale = 0.948 * Math.min(W / (x1 - x0), H / (y1 - y0));
  for (const v of list) {
    for (let i = 0; i < v.length; i += 3) {
      v[i] = W / 2 + scale * (v[i] - (x1 + x0) / 2);
      v[i + 1] = H / 2 + scale * (v[i + 1] - (y1 + y0) / 2);
      v[i + 2] *= scale;
    }
  }
}
function shade(v, faces, uv, team, albedo, surface, buffer, cull = false) {
  const pixels = Buffer.alloc(W * H * 4),
    depth = (buffer ?? new Float32Array(W * H)).fill(-1e8);
  const tex = albedo.data,
    n = albedo.info.width;
  const m = surface.info.width,
    surf = surface.data;
  for (let k = 0; k < faces.length; k += 3) {
    const A = faces[k],
      B = faces[k + 1],
      C = faces[k + 2];
    const a = A * 3,
      b = B * 3,
      c = C * 3;
    const x = v[a],
      y = v[a + 1],
      z = v[a + 2];
    const u = v[b] - x,
      t = v[b + 1] - y,
      j = v[b + 2] - z;
    const f = v[c] - x,
      g = v[c + 1] - y,
      h = v[c + 2] - z;
    const det = u * g - t * f;
    if (Math.abs(det) < 1e-6 || (cull && det > 0)) continue;
    const p = (t * h - j * g) / det,
      q = (j * f - u * h) / det;
    const len = Math.hypot(p, q, 1);
    const light = 0.72 + 0.54 * clamp((0.53 - 0.39 * p - 0.745 * q) / len);
    const glint = clamp((0.886 - 0.223 * p - 0.405 * q) / len) ** 13;
    const x0 = clamp(Math.ceil(Math.min(x, v[b], v[c])), W - 1),
      x1 = clamp(Math.floor(Math.max(x, v[b], v[c])), W - 1);
    const y0 = clamp(Math.ceil(Math.min(y, v[b + 1], v[c + 1])), H - 1),
      y1 = clamp(Math.floor(Math.max(y, v[b + 1], v[c + 1])), H - 1);
    const teamField = team[A * 4] > 130;
    for (let Y = y0; Y <= y1; Y++)
      for (let X = x0; X <= x1; X++) {
        const s = ((X - x) * g - (Y - y) * f) / det,
          l = ((Y - y) * u - (X - x) * t) / det,
          r = 1 - s - l;
        if (s < 0 || l < 0 || r < 0) continue;
        const pix = X + Y * W,
          w = z + j * s + h * l;
        if (depth[pix] >= w) continue;
        depth[pix] = w;
        const U = clamp(uv[2 * A] * r + uv[2 * B] * s + uv[2 * C] * l, 0.999999);
        const V = clamp(uv[2 * A + 1] * r + uv[2 * B + 1] * s + uv[2 * C + 1] * l, 0.999999);
        const src = (((U * n) | 0) + ((V * n) | 0) * n) * 3;
        const t2 = (((U * m) | 0) + ((V * m) | 0) * m) * 3;
        const value = light * (0.693 + (0.307 * surf[t2]) / 255),
          spec = glint * (7 + surf[t2 + 2] * 0.324);
        const dst = pix * 4;
        pixels[dst] = clamp(tex[src] * value * (teamField ? 0.52 : 1) + spec, 255);
        pixels[dst + 1] = clamp(tex[src + 1] * value * (teamField ? 0.82 : 1) + spec, 255);
        pixels[dst + 2] = clamp(tex[src + 2] * value * (teamField ? 1.45 : 1) + spec, 255);
        pixels[dst + 3] = 255;
      }
  }
  return pixels;
}

export async function sheet(stage, doc, bytes, folder, meta, sideTest = false, atelier = resolve(stage, '../..')) {
  const tag = basename(stage);
  const head = 28 + bytes.readUInt32LE(12);
  const block = (i) => {
    const b = doc.bufferViews[i];
    return bytes.subarray(head + (b.byteOffset || 0), head + (b.byteOffset || 0) + b.byteLength);
  };
  function values(i, type, num) {
    const a = doc.accessors[i],
      b = block(a.bufferView);
    return new type(b.buffer, b.byteOffset + (a.byteOffset || 0), a.count * num);
  }
  const tiers = doc.meshes.map((m) => values(m.primitives[0].indices, Uint16Array, 1));
  const attrs = doc.meshes[0].primitives[0].attributes;
  const uv = values(attrs.TEXCOORD_0, Float32Array, 2),
    seat = values(attrs.COLOR_0, Uint8Array, 4);
  const surface = async (i) =>
    sharp(block(doc.images[i].bufferView)).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  const color = await surface(0),
    rough = await surface(1);
  const raw = await sharp(folder + '/positions.png')
    .toColourspace('rgb16')
    .raw({ depth: 'ushort' })
    .toBuffer();
  const vertices = new Uint16Array(raw.buffer, raw.byteOffset, raw.byteLength / 2);
  const mount = doc.nodes[0].name === 'Knight';
  const full = {
    Brontes: 0.511,
    Toxotes: 0.486,
    Aetos: 0.58,
    Vigla: 0.58,
    Tagma: 0.606,
    Dromas: 0.606,
    Siphon: 0.44,
    Hilal: 0.58,
    Naqa: 0.58,
    Rih: 0.58,
    Qaws: 0.48,
    Qand: 0.44,
    Harba: 0.44,
  };
  const yaw = tag === 'Toxotes' ? 63 : mount ? -55 : tag === 'Porta' ? -12 : -27;
  const hero = tag === 'Dromas' || tag === 'Tagma' ? 'charge' : 'attack';
  const plans = [
    ['idle', 0, yaw],
    ['run', 0.22, yaw],
    ['run', 0.69, yaw + 148],
    ['attack', 0.22, yaw],
    ['attack', full[tag] || 0.54, yaw],
    ['attack', 0.76, yaw],
    [mount ? 'charge' : 'walk', 0.5, yaw],
    [mount ? 'recoil' : 'death', 0.39, yaw],
  ];
  const frame = (name, t) => {
    const clip = meta.clips.find((c) => c.name === name);
    return clip.firstFrame + Math.round(t * (clip.frameCount - 1));
  };
  if (sideTest) {
    const checks = [];
    const panels = [];
    const blank = '#eedfc8';
    for (const [col, angle] of [-50, 68, 145, -135].entries()) {
      const clip = col % 2 ? 'attack' : 'idle';
      const k = frame(clip, clip === 'idle' ? 0 : full[tag] || 0.54);
      const view = pose(meta, vertices, k, angle, 10);
      fit([view]);
      for (let lod = 0; lod < 4; lod++) {
        const sides = new Float32Array(W * H);
        const visible = new Float32Array(W * H);
        shade(view, tiers[lod], uv, seat, color, rough, sides);
        const culled = shade(view, tiers[lod], uv, seat, color, rough, visible, true);
        let erased = 0, depth = 0, pixels = 0;
        for (let i = 0; i < W * H; ++i) {
          if (sides[i] === -1e8) continue;
          pixels++;
          if (visible[i] === -1e8) ++erased;
          else if (sides[i] - visible[i] > 9) ++depth;
        }
        checks.push({ angle, clip, k, lod, pixels, erased, depth });
        const input = await sharp(culled, {raw:{width:W,height:H,channels:4}}).resize(W/2,H/2).png().toBuffer();
        panels.push({ input, left:col*W/2, top:lod*H/2 });
      }
    }
    const prefix = resolve(atelier, tag + 'Culling');
    await sharp({create:{width:W*2,height:H*2,channels:3,background:blank}}).composite(panels).png().toFile(prefix+'.png');
    await writeFile(prefix+'.json',JSON.stringify(checks,null,2));
    console.log(tag, Math.max(...checks.map(row=>100*row.erased/row.pixels)).toFixed(2),Math.max(...checks.map(row=>100*row.depth/row.pixels)).toFixed(2));
    return;
  }
  const cards = plans.map(([k, t, a]) => pose(meta, vertices, frame(k, t), a, 7));
  fit(cards);
  const shape = pose(meta, vertices, frame(hero, full[tag] || 0.54), yaw, 7);
  fit([shape]);
  const batch = JSON.parse(await readFile(resolve(atelier, 'Roster.json'), 'utf8'));
  const name = batch.find((r) => r.tag === tag).cn;
  if (tag === 'Dromas' && existsSync(resolve(stage,'Profile0.png'))) {
    const lines = [-90, 0, 90, 180].map((d, i) => ({
      input: resolve(stage, 'Profile' + d + '.png'),
      left: 24 + i * 832,
      top: 132,
    }));
    const titles = ['右侧', '正面', '左侧', '背面']
      .map(
        (name, i) =>
          '<text x="' +
          (440 + i * 832) +
          '" y="1082" text-anchor="middle" font-size="32" fill="#402337">' +
          name +
          '</text>',
      )
      .join('');
    const film =
      '<svg xmlns="http://www.w3.org/2000/svg" width="3376" height="1136" font-family="Microsoft YaHei"><rect width="100%" height="100%" fill="#f4eee4"/><path d="M42 103H3334M42 1034H3334" stroke="#b4946c" stroke-width="3"/><text x="60" y="76" font-size="48" fill="#402337">紫宸拜占庭   /   单峰驼与长枪骑兵</text><text x="3307" y="72" text-anchor="end" font-size="34" fill="#856344">DROMAS     ·     高模四向等比正交</text>' +
      titles +
      '</svg>';
    await sharp(Buffer.from(film)).composite(lines).png().toFile(resolve(atelier, 'DromasViews.png'));
  }
  const width = 1860,
    height = 1628;
  let art =
    '<svg xmlns="http://www.w3.org/2000/svg" width="' +
    width +
    '" height="' +
    height +
    '"><rect width="100%" height="100%" fill="#f4eee4"/><path d="M36 91H1824M36 1075H1824M36 1554H1824" stroke="#b69b6b" stroke-width="2"/>';
  const txt = (x, y, str, size, color, anchor) =>
    '<text x="' +
    x +
    '" y="' +
    y +
    '" font-size="' +
    size +
    '" letter-spacing="1.8" font-family="Microsoft YaHei" fill="' +
    color +
    '" text-anchor="' +
    anchor +
    '">' +
    str +
    '</text>';
  const civ = meta.assetId.endsWith('_desert_oasis') ? '新月商邦' : '紫宸拜占庭';
  art += txt(43, 63, civ + '   /   ' + name, 40, '#3e2038', 'start');
  art += txt(
    1814,
    60,
    tag.toUpperCase() + '    /    VAT   30 Hz    ·    ' + meta.frames + ' 帧',
    25,
    '#885322',
    'end',
  );
  const overlays = [];
  for (const [i, mesh] of [...cards, ...tiers.map(() => shape)].entries()) {
    const level = Math.max(i - 8, 0),
      x = 37 + (i % 4) * 449,
      y = 119 + Math.floor(i / 4) * 479;
    const px = shade(mesh, tiers[level], uv, seat, color, rough);
    const input = await sharp(px, { raw: { width: W, height: H, channels: 4 } })
      .resize(W / 2, H / 2)
      .png()
      .toBuffer();
    overlays.push({ input, left: x, top: y });
    const title =
      i >= 8
        ? 'LOD ' + level + '     /     ' + (tiers[level].length / 3).toLocaleString('en-US') + ' tris'
        : plans[i][0].toUpperCase() + '     ' + String(frame(...plans[i])).padStart(3, '0');
    art += txt(x + W / 4, y + 442, title, 21, '#4c3651', 'middle');
  }
  art += txt(
    40,
    1603,
    'GLB 与 VAT 解码姿态   ·   采样帧编号自 000 起   ·   中性软件光照，非客户端截图',
    21,
    '#5b363d',
    'start',
  );
  art += txt(1815, 1603, 'SILHOUETTE    /    ' + hero.toUpperCase(), 21, '#884d24', 'end') + '</svg>';
  await sharp(Buffer.from(art))
    .composite(overlays)
    .png()
    .toFile(resolve(atelier, tag + 'Ranks.png'));
}
