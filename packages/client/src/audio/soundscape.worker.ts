import { airNoise, fieldTexture, hallImpulse, surf, type SoundscapeBank } from './soundscape-pcm.js';

self.onmessage = (event: MessageEvent<number>) => {
  const pink = airNoise(true);
  const bank: SoundscapeBank = {
    pink, leaves: airNoise(), water: surf(...pink.channels, pink.rate),
    hall: hallImpulse(event.data), town: fieldTexture('town'), fire: fieldTexture('fire'), battle: fieldTexture('battle'),
  };
  const transfers = Object.values(bank).flatMap(pcm => pcm.channels.map(samples => samples.buffer));
  self.postMessage(bank, { transfer: transfers });
};
