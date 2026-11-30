import { git } from '../bench/blackwood-source.mjs';

// Reuse the project's validated FNV-1a run combiner. Generate the bytes for
// the resource suffix from the recorded rules, which have a different layout.
export const hashImplementation = 'dc2a8fd';
export const hashPath = 'packages/sim/src/engine/snapshot-builder.ts';

function split(source, marker) {
  const index = source.indexOf(marker);
  if (index===-1 || index!==source.lastIndexOf(marker)) throw Error('Unexpected historical hash source: '+marker);
  return [source.slice(0,index), source.slice(index)];
}

export function adaptStateHash(bytes) {
  const reference = git(['show',hashImplementation+':'+hashPath]).toString();
  const [helpers] = split(split(reference,'const FNV_PRIME =')[1],'export function renderStateHash');
  const source = bytes.toString();
  const [prefix, fields] = split(source,'    if (e.wildlifeHome) {');
  const [before, fromCombat] = split(fields,'    hashCombatMotion(h, e);');
  const [after,suffix] = split(fromCombat.slice('    hashCombatMotion(h, e);'.length),'    state.motion.hashEntity(h, e, state.march.orders.get(e.id));');
  const originalHasher = 'const h = new StateHasher();';
  const [start, hasher] = split(prefix,originalHasher);
  const [preamble,idFields] = split(hasher.slice(originalHasher.length),'    h.writeString(e.defId);');
  const prefixFast = start+'const h = new RenderStateHasher();'+preamble+
    '    if (staticResource) h.writeResourceId(e.defId); else '+idFields.trimStart();
  return prefixFast+`
    if (staticResource && writeStaticEntityTail(h,engine,state,e)) continue;
    writeEntityBeforeCombat(h,e,staticResource);
    hashCombatMotion(h,e);
    writeEntityAfterCombat(h,engine,state,e);
`+suffix+`
function writeEntityBeforeCombat(h: StateHasher,e: SimEntity,staticResource: boolean) {
`+before+'\n}\n'+`
function writeEntityAfterCombat(h: StateHasher,engine: SimEngine,state: EngineState,e: SimEntity) {
`+after+'\n}\n'+helpers;
}
