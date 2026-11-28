/** PCM only: the worker never touches Web Audio or opens an output device. */
export interface StereoPcm { rate: number; channels: [Float32Array<ArrayBuffer>, Float32Array<ArrayBuffer>] }
export type SoundscapeBank = Record<'leaves' | 'pink' | 'water' | 'town' | 'fire' | 'battle' | 'hall', StereoPcm>;

function stereo(length: number, rate: number): StereoPcm {
  return { rate, channels: [new Float32Array(length), new Float32Array(length)] };
}

export function toAudioBuffer(ctx: BaseAudioContext, pcm: StereoPcm): AudioBuffer {
  const buffer = ctx.createBuffer(2, pcm.channels[0].length, pcm.rate);
  for (let side = 0; side < 2; side++) buffer.getChannelData(side).set(pcm.channels[side]!);
  return buffer;
}

// Three quiet field textures. Render the little transients into circular stereo buffers
// once, so a fire needs neither a JS timer nor a fresh audio node for each ember.
export function fieldTexture(layer: 'town' | 'fire' | 'battle'): StereoPcm {
  const rate = 12000, length = rate * (layer === 'fire' ? 7 : 11);
  const buffer = stereo(length, rate);
  const [left, right] = buffer.channels;
  const strike = (time: number, hz: number, life: number, gain: number, noise: number, pan: number) => {
    const offset = Math.round(time * rate);
    const n = Math.round(life * rate);
    const l = gain * Math.sqrt((1 - pan) / 2), r = gain * Math.sqrt((1 + pan) / 2);
    for (let i = 0; i < n; i++) {
      const j = (offset + i) % length, phase = i / n;
      const body = Math.sin(2 * Math.PI * hz * i / rate) * (1 - noise);
      const env = Math.min(1, i / 12) * Math.exp(-6 * phase) * (1 - phase);
      const sample = (body + noise * (2 * Math.random() - 1)) * env;
      left[j] = left[j]! + l * sample;
      right[j] = right[j]! + r * sample;
    }
  };
  for (let t = .2; t < length / rate;) {
    const pan = Math.random() * 1.5 - .75;
    if (layer === 'town') {
      // Low, overlapping vowel resonances carry a market murmur behind pairs of mallet taps.
      const voice = 145 + Math.random() * 135;
      strike(t, voice, .72, .15, .28, pan);
      strike(t + .05, voice * 2.7, .55, .065, .32, pan);
      if (Math.random() < .3) {
        strike(t + .06, 440, .08, .28, .34, -pan);
        strike(t + .31, 385, .10, .20, .34, -pan);
      }
      t += .16 + Math.random() * .56;
    } else if (layer === 'fire') {
      strike(t, 180 + Math.random() * 400, .015 + Math.random() * .09, .18 + Math.random() * .49, .91, pan);
      strike(t + .04, 440, .19, .10, .98, pan);
      t += .025 + Math.random() * .16;
    } else {
      // Uneven three-beat hoof rolls and far-off steel with a quieter reflected tail.
      const hoof = 65 + Math.random() * 32;
      [0, .13, .30].forEach((dt, i) => strike(t + dt, hoof + i * 4, .24, .64 - i * .10, .055, pan));
      const steel = 690 + Math.random() * 260;
      strike(t + .42, steel, .32, .15, .16, -pan);
      strike(t + .54, steel, .45, .055, .04, pan);
      t += .74 + Math.random() * .69;
    }
  }
  return buffer;
}

export function airNoise(pink = false): StereoPcm {
  // Independent air on the two sides. Crossfade the unused tail into the head
  // so the canopy can loop without a pulse or a click at the splice.
  const rate = 16000, length = 4 * rate, overlap = rate / 8;
  const buffer = stereo(length, rate);
  for (let side = 0; side < 2; side++) {
    const samples = buffer.channels[side]!;
    let air = 0, slow = 0, mid = 0, fast = 0;
    for (let i = 0; i < length + overlap; i++) {
      const white = Math.random() * 2 - 1;
      if (pink) {
        // Three poles span the octave bands of rain and moving air.
        slow = .99765 * slow + .099046 * white;
        mid = .963 * mid + .2965164 * white;
        fast = .57 * fast + 1.0526913 * white;
        air = (slow + mid + fast + .1848 * white) * .18;
      } else air += .43 * (white - air);
      if (i < length) samples[i] = air;
      else {
        const head = i - length, blend = head / overlap;
        samples[head] = samples[head]! * Math.sqrt(blend) + air * Math.sqrt(1 - blend);
      }
    }
  }
  return buffer;
}

export function surf(left: Float32Array, right: Float32Array, rate: number): StereoPcm {
  const surf = stereo(left.length, rate);
  for (let side = 0; side < 2; side++) {
    const noise = side === 0 ? left : right, samples = surf.channels[side]!;
    let bass = 0, mid = 0;
    // Warm the filters with the previous cycle so the loop closes on its own waveform.
    for (let i = -128; i < samples.length; i++) {
      const sample = noise[(i + samples.length) % samples.length]!;
      bass += .076 * (sample - bass);
      mid += .45 * (sample - mid);
      if (i < 0) continue;
      const swell = .5 + .5 * Math.sin(i * 2 * Math.PI / samples.length + side * .22);
      samples[i] = bass * (.34 + .65 * swell) + (sample - mid) * (.045 + .42 * swell ** 3);
    }
  }
  return surf;
}

export function hallImpulse(rate: number): StereoPcm {
  const length = Math.round(rate * 1.6);
  const impulse = stereo(length, rate);
  const predelay = Math.round(rate * 0.022);
  const decay = Math.exp(-Math.log(1000) / (length - predelay)); // -60 dB at the end of the hall
  for (let side = 0; side < 2; side++) {
    const out = impulse.channels[side]!;
    let low = 0;
    let envelope = 1;
    for (let i = predelay; i < length; i++) {
      // Progressive high-frequency absorption in the late reflections.
      const time = (i - predelay) / (length - predelay);
      const cutoff = 5300 - 4150 * time;
      const pole = 1 - Math.exp(-2 * Math.PI * cutoff / rate);
      low += pole * (Math.random() * 2 - 1 - low);
      out[i] = low * envelope * Math.min(1, (i - predelay) / (0.015 * rate));
      envelope *= decay;
    }
    // The two walls reflect at slightly different distances.
    for (const [delay, gain] of [[0.012, 0.8], [0.029, -0.56], [0.047, 0.39]] as const) {
      out[Math.round((delay + side * 0.003) * rate)]! += gain;
    }
  }
  return impulse;
}
