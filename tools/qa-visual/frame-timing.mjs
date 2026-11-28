// Observed intervals between distinct display frames that submitted a game draw.
export function summarizeFrameTimes(frameTimesMs) {
  if (!frameTimesMs.length) return { fps: null, onePercentLowFps: null, p99FrameMs: null, maxFrameMs: null };
  const sorted = [...frameTimesMs].sort((a, b) => a - b);
  const count = sorted.length;
  const total = sorted.reduce((sum, ms) => sum + ms, 0);
  // FPS over the slowest 1% of frames; nearest-rank P99 is a separate statistic.
  const tailCount = Math.ceil(count / 100);
  let tailTime = 0;
  for (let i = count - tailCount; i < count; i++) tailTime += sorted[i];
  return {
    fps: Math.round(count * 10000 / total) / 10,
    onePercentLowFps: Math.round(tailCount * 10000 / tailTime) / 10,
    p99FrameMs: Math.round(sorted[Math.ceil(0.99 * count) - 1] * 100) / 100,
    maxFrameMs: Math.round(sorted[count - 1] * 100) / 100,
  };
}
