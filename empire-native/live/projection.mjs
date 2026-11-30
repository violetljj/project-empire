import models from '@history/models';
import { createTerrainFog } from '@history/fog';

const ages = ['dark','feudal','castle','imperial'];
const families = new Map();
for (const model of models) {
  const group = families.get(model.logicalKey) ?? [];
  group.push(model);
  families.set(model.logicalKey, group);
}
const variants = new Map();
function modelFor(e) {
  const key = e.defId+'|'+e.archStyle+'|'+e.age;
  let choices = variants.get(key);
  if (!choices) {
    const rows = families.get(e.defId) ?? families.get(e.defId.replace(/^rich_/,'')) ?? [];
    const current = ages.indexOf(e.age);
    const rank = model => {
      const age = model.age ? ages.indexOf(model.age) : current;
      return (model.archStyle===e.archStyle ? 0 : model.archStyle==='generic' ? 100 : 200)
        + (age<=current ? current-age : 10+age-current);
    };
    const best = Math.min(...rows.map(rank));
    choices = rows.filter(model => rank(model)===best);
    variants.set(key,choices);
  }
  return choices.length ? choices[e.id % choices.length].id : '';
}

function heading(e) {
  const yaw = e.facingMilliDeg * Math.PI / 180000;
  if (e.kind==='unit') return Math.PI/2 - yaw;
  if (e.kind!=='building' || e.defId.endsWith('_wall') || e.defId.endsWith('_gate')) return yaw;
  if ((e.defId==='farm'||e.defId==='house') && e.footprintTilesX===e.footprintTilesY) {
    let bits=e.id ^ Math.imul(3,0x9e3779b9);
    bits=Math.imul(bits^(bits>>>16),0x21f0aaad);
    bits=Math.imul(bits^(bits>>>15),0x735a2d97);
    return ((bits^(bits>>>15))>>>30)*Math.PI/2;
  }
  return 0;
}

export class Projection {
  constructor(world) {
    this.engine = world.engine;
    this.previous = new Map();
    this.fog = createTerrainFog(this.engine.map.width, this.engine.map.height);
    this.lastVersion = -1;
  }

  sample() {
    // The historical snapshot builder visits the whole world once for the
    // authoritative hash and emits only entities known to the local player.
    const snapshot = this.engine.getRenderSnapshot(0);
    const teams = new Map(snapshot.players.map(p => [p.playerId,p.colorIndex]));
    const entities = [], removed = [];
    const current = new Map();
    for (const e of snapshot.entities) {
      if (e.action === 'dead') continue;
      const team = teams.get(e.sacredOwnerId ?? e.waystationOwnerId ?? e.ownerId) ?? -1;
      const previous = this.previous.get(e.id);
      current.set(e.id, {e, team});
      if (previous) {
        const p = previous.e;
        if (p.x===e.x && p.y===e.y && p.facingMilliDeg===e.facingMilliDeg && p.action===e.action &&
            p.archStyle===e.archStyle && p.age===e.age && p.defId===e.defId && previous.team===team) continue;
      }
      entities.push({id:e.id, defId:e.defId, kind:e.kind, model:modelFor(e),
        x:e.x/1000, z:e.y/1000, yaw:heading(e), team, action:e.action});
    }
    for (const id of this.previous.keys()) if (!current.has(id)) removed.push(id);
    this.previous = current;
    this.fog.updateFog(snapshot.fogGrid);
    this.fog.stepFog(1/20);
    const texture = this.fog.fogTexture;
    const result = {entities,removed};
    if (texture.version!==this.lastVersion) {
      result.fogRgba = Buffer.from(texture.image.data.buffer,texture.image.data.byteOffset,
        texture.image.data.byteLength).toString('base64');
      this.lastVersion=texture.version;
    }
    return {stateHash:snapshot.stateHash, snapshot:result};
  }
}
