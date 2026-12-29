// Varying SPIR-V source/line records defeat cross-process shader reuse.
// Only apply to child environments for automated captures and measurements.
export function applyProbeDefaults(env) {
  if (!Object.keys(env).some(key => key.toUpperCase() === 'WGPU_DEBUG')) env.WGPU_DEBUG = '0';
}
