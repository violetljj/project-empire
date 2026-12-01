export const VERSION = 1;
export const DEFAULT_ZOOM = 34;
export const VIEWPORT = [1280, 800];

export const BLACKWOOD_VIEWS = [
  { id: 'west-village', focus: [-14, 12], zoom: DEFAULT_ZOOM },
  { id: 'steppe-camp', focus: [14, -12], zoom: DEFAULT_ZOOM },
  { id: 'central-overview', focus: [0, 0], zoom: 46 },
];

export const BLACKWOOD_PATH = {
  version: VERSION,
  warmupSeconds: 5,
  keyframes: [
    { atSeconds: 0, focus: [-14, 12], zoom: DEFAULT_ZOOM },
    { atSeconds: 4, focus: [0, 0], zoom: 28 },
    { atSeconds: 8, focus: [14, -12], zoom: DEFAULT_ZOOM },
    { atSeconds: 12, focus: [0, 0], zoom: 46 },
  ],
};

export function assetId(value) {
  if (typeof value !== 'string' || !/^[a-z0-9][a-z0-9_-]*$/u.test(value)) {
    throw new Error(`无效的机位或资产 ID ${JSON.stringify(value)}`);
  }
  return value;
}

export function backendName(value) {
  if (value !== 'dx12' && value !== 'vulkan') throw new Error('后端应为 dx12 或 vulkan');
  return value;
}

function pose(value) {
  const { focus, zoom } = value ?? {};
  if (!Array.isArray(focus) || focus.length !== 2 || !focus.every(Number.isFinite)) {
    throw new Error('机位 focus 应为两个有限世界坐标 [x, z]');
  }
  if (!Number.isFinite(zoom) || zoom <= 0) throw new Error('机位 zoom 应为正的正交视口高度');
  return { focus, zoom };
}

export function fixedViews(value) {
  if (!Array.isArray(value) || value.length === 0) throw new Error('至少需要一个固定机位');
  const views = value.map(view => ({ id: assetId(view?.id), ...pose(view) }));
  if (new Set(views.map(view => view.id)).size !== views.length) throw new Error('机位 ID 重复');
  return views;
}

export function cameraPath(value) {
  if (value?.version !== VERSION) throw new Error('镜头路径应为 version 1');
  const { warmupSeconds, keyframes } = value;
  if (!Number.isFinite(warmupSeconds) || warmupSeconds < 0) throw new Error('warmupSeconds 应为非负秒数');
  if (!Array.isArray(keyframes) || keyframes.length < 2) throw new Error('镜头路径至少需要两个关键帧');
  let previous = -1;
  const normalized = keyframes.map((frame, index) => {
    const atSeconds = frame?.atSeconds;
    if (!Number.isFinite(atSeconds) || (index === 0 ? atSeconds !== 0 : atSeconds <= previous)) {
      throw new Error('镜头路径应从 0 秒开始，atSeconds 严格递增');
    }
    previous = atSeconds;
    return { atSeconds, ...pose(frame) };
  });
  const first = normalized[0];
  if (normalized.every(frame => frame.focus[0] === first.focus[0]
      && frame.focus[1] === first.focus[1] && frame.zoom === first.zoom)) {
    throw new Error('镜头路径中至少需要一次平移或缩放');
  }
  return { version: VERSION, warmupSeconds, keyframes: normalized };
}

export function frameReport(data, backend) {
  if (data?.version !== VERSION || data.backend !== backend || typeof data.adapter !== 'string' || !data.adapter.trim()) {
    throw new Error(`帧报告缺少版本、显卡，或实际后端与 ${backend} 不符`);
  }
  const frames = data.frameTimesMs;
  if (!Array.isArray(frames) || !frames.length || frames.some(ms => !Number.isFinite(ms) || ms <= 0)) {
    throw new Error('帧报告应包含实际采集的正毫秒间隔');
  }
  const sorted = [...frames].sort((a, b) => a - b);
  const count = sorted.length;
  const totalMs = frames.reduce((sum, ms) => sum + ms, 0);
  const percentile = q => sorted[Math.ceil(q * count) - 1];
  return {
    backend,
    adapter: data.adapter,
    frames: count,
    totalMs,
    fps: count * 1000 / totalMs,
    p50Ms: percentile(0.50),
    p99Ms: percentile(0.99),
    maxMs: sorted.at(-1),
  };
}

export function gpuFromLog(log) {
  const match = /gpu: ([^\r\n]+?) · backend (Dx12|Vulkan) · driver ([^\r\n]*)/iu.exec(log);
  return match && { backend: match[2].toLowerCase(), adapter: match[1], driver: match[3].trim() };
}

const PNG_MAGIC = Buffer.from('89504e470d0a1a0a', 'hex');
const PNG_END = Buffer.from('0000000049454e44ae426082', 'hex');

export function pngViewport(png) {
  if (png.length < 45 || !png.subarray(0, 8).equals(PNG_MAGIC)
      || png.readUInt32BE(8) !== 13 || png.toString('ascii', 12, 16) !== 'IHDR'
      || !png.subarray(-12).equals(PNG_END)) {
    throw new Error('截图缺少完整的 PNG 头或结束块');
  }
  const size = [png.readUInt32BE(16), png.readUInt32BE(20)];
  if (size.includes(0)) throw new Error('PNG 尺寸无效');
  return size;
}
