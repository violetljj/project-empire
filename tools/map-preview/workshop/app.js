import { draw, keys } from './atlas.js';
const $ = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)];
const kinds = { gold: 'gold_mine', stone: 'stone_mine', deer: 'deer', berries: 'berry_bush' };
const sliders = {
  forest: ['森林覆盖', 0, 100],
  range: ['山体宽度', 3, 6],
  pass: ['石门宽度', 4, 8],
  trail: ['侧路宽度', 2, 4],
};
const presets = {
  scarce: [46, 4, 4, 2, [2, 2, 'basin'], [1, 1, 'wing'], [2, 2, 'home'], [0, 1, 'home']],
  fight: [84, 5, 5, 2, [10, 5, 'basin'], [6, 3, 'wing'], [5, 5, 'home'], [4, 4, 'scatter']],
  wide: [65, 4, 4, 3, [8, 4, 'wing'], [6, 3, 'wing'], [6, 3, 'home'], [4, 2, 'scatter']],
  rich: [70, 3, 7, 3, [10, 3, 'scatter'], [8, 3, 'scatter'], [10, 4, 'scatter'], [8, 4, 'home']],
};
const base = {
  seed: 1000,
  seats: 2,
  competitive: false,
  custom: false,
  forest: 92,
  range: 4,
  pass: 4,
  trail: 2,
  gold: { amount: 5, group: 3, region: 'basin' },
  stone: { amount: 3, group: 3, region: 'wing' },
  deer: { amount: 6, group: 3, region: 'home' },
  berries: { amount: 2, group: 2, region: 'scatter' },
};
let mode = 'terrain',
  result,
  timer,
  version = 0,
  pins = {},
  drag;
const exports = () => all('#save,#recipe,#play,#view');
function swatch(c) {
  const i = document.createElement('i');
  i.style.backgroundColor = c;
  return i;
}
function legend() {
  $('#legend').replaceChildren();
  const cols =
    mode === 'altitude'
      ? ['#3a6768', '#5e8563', '#a4a464', '#c6995f', '#bc7851', '#e9c592', '#e0e0d3'].map((c, i) => [
          i === 6 ? '岩壁' : '高程 ' + i,
          c,
        ])
      : Object.values(keys);
  for (const [name, color] of cols) {
    const tag = document.createElement('span');
    tag.append(swatch(color), name);
    $('#legend').append(tag);
  }
}
for (const [id, [name, min, max]] of Object.entries(sliders)) {
  const row = document.createElement('div');
  row.className = 'slider';
  row.innerHTML = `<label for="${id}">${name}</label><input type="range" id="${id}" min="${min}" max="${max}"><output id="${id}Out"></output>`;
  $('#land').append(row);
}
for (const [id, key] of Object.entries(kinds)) {
  const row = document.createElement('div');
  row.className = 'row';
  const [name, col] = keys[key];
  row.innerHTML = `<span>${name}</span><input type="number" aria-label="${name}总量" min="0" max="12" id="${id}Amount"><input type="number" aria-label="${name}每簇" min="1" max="6" id="${id}Group">
    <select id="${id}Region" aria-label="${name}优先区域"><option value="basin">中央谷地</option><option value="wing">两翼</option><option value="home">家园外围</option><option value="scatter">全图分散</option></select>`;
  row.firstChild.prepend(swatch(col));
  $('#lots').append(row);
}
function read() {
  const r = { custom: $('#custom').checked, competitive: $('#competitive').checked, pins };
  for (const key of ['seats', 'seed', ...Object.keys(sliders)]) r[key] = Number($('#' + key).value);
  for (const key in kinds)
    r[key] = {
      amount: +$('#' + key + 'Amount').value,
      group: +$('#' + key + 'Group').value,
      region: $('#' + key + 'Region').value,
    };
  return r;
}
function set(r) {
  pins = r.pins ?? {};
  for (const key of ['seats', 'seed', ...Object.keys(sliders)]) $('#' + key).value = r[key];
  for (const key of ['competitive', 'custom']) $('#' + key).checked = r[key];
  for (const key in kinds) {
    $('#' + key + 'Amount').value = r[key].amount;
    $('#' + key + 'Group').value = r[key].group;
    $('#' + key + 'Region').value = r[key].region;
  }
  change();
}
function status(t, error = false) {
  $('#status').className = error ? 'error' : '';
  $('#status').textContent = t;
}
function change() {
  $('#lots').disabled = !$('#custom').checked;
  $('#drag').hidden = $('#lots').disabled;
  $('#unpin').disabled = !Object.keys(pins).length;
  for (const key in sliders)
    $('#' + key + 'Out').value =
      $('#' + key).value + (key === 'forest' ? '%' : key === 'range' ? ' 级' : ' 格');
  const id = ++version;
  clearTimeout(timer);
  $('#busy').hidden = false;
  $('#stamp').textContent = '';
  $('#stats').replaceChildren();
  exports().forEach((b) => (b.disabled = true));
  status('正在重新生成，图中暂留上次结果…');
  timer = setTimeout(() => request('generate', id), 180);
}
async function request(action, id) {
  try {
    if (all('aside input:not(:disabled)').some((x) => !x.validity.valid || x.value === ''))
      throw Error('请输入范围内的整数。');
    const resp = await fetch('/' + action, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(read()),
    });
    const data = await resp.json();
    if (id !== version) return;
    if (!resp.ok) throw Error(data.error);
    if (action !== 'generate') {
      status('已请求启动原生客户端。');
      return;
    }
    result = data;
    const { map, floor, attempts } = data;
    render();
    $('#size').textContent = map.width + ' × ' + map.height + '　/　#' + map.seed;
    $('#stamp').textContent = '第 ' + attempts + ' 次生成通过';
    const counts = { 林木: 0, 金矿: 0, 石矿: 0, 鹿群: 0, 浆果: 0 };
    for (const { defId: key } of map.placements) {
      const kind = key.endsWith('_tree') ? '林木' : keys[key]?.[0];
      if (Object.hasOwn(counts, kind)) counts[kind]++;
    }
    $('#stats').innerHTML = Object.entries(counts)
      .map(([k, v]) => `<div><strong>${v}</strong>${k}</div>`)
      .join('');
    status(
      '三路通行　·　资源可达　·　出生区出口 ' +
        floor.exitCounts.join(' / ') +
        '　·　最近敌方 ' +
        Math.min(...floor.nearestEnemyPathTiles) +
        ' 格'
    );
    $('#busy').hidden = true;
    $('#busy').textContent = '测绘中…';
    exports().forEach((b) => (b.disabled = false));
  } catch (e) {
    if (id !== version) return;
    status(e.message, true);
    if (action === 'generate') $('#busy').textContent = '无有效新图';
  }
}
function render() {
  legend();
  all('.toolbar button').forEach((btn) => btn.setAttribute('aria-pressed', String(btn.id === mode)));
  if (result) draw($('canvas'), result, mode);
}
all('.toolbar button').forEach(
  (btn) =>
    (btn.onclick = () => {
      mode = btn.id;
      render();
    })
);
$('aside').oninput = (e) => {
  if (e.target.closest('#lots') || e.target.id === 'seats') pins = {};
  change();
};
$('#unpin').onclick = () => {
  pins = {};
  change();
};
const canvas = $('canvas');
function point(e) {
  const b = canvas.getBoundingClientRect();
  return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height];
}
canvas.addEventListener('pointerdown', (e) => {
  if (!result || !$('#busy').hidden || mode === 'altitude') return;
  const [u, v] = point(e),
    w = result.map.width;
  drag = result.lots.find((p) => Math.hypot(u * w - p.tileX - 0.5, v * w - p.tileY - 0.5) < 3);
  if (drag) canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const [u, v] = point(e),
    ctx = canvas.getContext('2d'),
    w = result.map.width;
  render();
  ctx.beginPath();
  ctx.strokeStyle = '#fff2bd';
  ctx.lineWidth = 0.32;
  for (const [x, y] of [
    [u, v],
    [1 - u, 1 - v],
  ]) {
    ctx.moveTo(x * w + 3, y * w);
    ctx.arc(x * w, y * w, 3, 0, Math.PI * 2);
  }
  ctx.stroke();
});
canvas.addEventListener('pointerup', (e) => {
  if (!drag) return;
  pins[drag.id] = point(e).map((x) => Math.round(100 * (drag.cell ? 1 - x : x)));
  drag = null;
  change();
});
canvas.onpointercancel = () => {
  drag = null;
  render();
};
$('#reset').onclick = () => set(base);
$('#roll').onclick = () => set({ ...read(), seed: crypto.getRandomValues(new Uint32Array(1))[0] >>> 1 });
all('nav button').forEach(
  (btn) =>
    (btn.onclick = () => {
      const [forest, range, pass, trail, ...lots] = presets[btn.dataset.preset];
      const r = { ...read(), pins: {}, custom: true, forest, range, pass, trail };
      Object.keys(kinds).forEach((k, i) => {
        const [amount, group, region] = lots[i];
        r[k] = { amount, group, region };
      });
      set(r);
    })
);
function download(name, data) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: 'application/json' }));
  a.download = 'blackwood-' + name + '-' + result.map.seed + '.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
$('#save').onclick = () => download('map', result.map);
$('#recipe').onclick = () => download('recipe', read());
$('#load').onclick = () => $('#file').click();
$('#file').onchange = async (e) => {
  const previous = read();
  try {
    const file = e.target.files[0];
    if (file.size > 4096) throw Error();
    const r = JSON.parse(await file.text());
    set(r);
    if (Object.keys(base).some((k) => r[k] === undefined)) throw Error();
  } catch {
    set(previous);
    status('请选择工坊保存的配方文件。', true);
  }
  e.target.value = '';
};
for (const id of ['view', 'play']) $('#' + id).onclick = () => request(id, version);
set(base);
