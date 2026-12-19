import { audioRegistry, validateAudio } from '../../../packages/assets-gen/qa/validate-audio.mjs';

// Use the same cue/event, loop and Ogg checks as the full validator without scanning GLBs.
const registry = await audioRegistry();
if (!registry.size) throw new Error('桌面音频清单为空');
process.exitCode = await validateAudio(registry, [...registry.keys()], true);
