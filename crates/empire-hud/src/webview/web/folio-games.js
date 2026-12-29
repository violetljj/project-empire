// These are short interactive illustrations, not commands. The markers use
// the same 1600 × 900 artboard as the paintings, including the campaign road.
import { yieldStory } from './folio-yield.js';
import { engraving } from './engraving.js';
import { steppeCamp } from './tale-steppe.js';
import { borough } from './tale-borough.js';
import { fjord } from './tale-fjord.js';
import { levante } from './tale-levante.js';
import { fire } from './tale-fire.js';

const scenes = {
  aegis_kingdom: [borough,1160,575,'farm','开垦农田','庄园之荫','庄园周围 6 格内，农田采集加快 25%。'],
  steppe_khanate: [steppeCamp,1277,507,'food','宰羊取粮','逐水草而居','选牧场旁的宰杀点，每头羊换 60 粮。'],
  xuanyao_dynasty: [borough,1290,560,'market','建造市场','百工成坊','房屋、作坊和市场同坊，采集加快 25%。'],
  frostwolf_jarldom: [fjord,1290,548,'swords','突袭农田','以战扬名','打伤敌方农田，累计 12 名望可晋升。'],
  solaris_dominion: [fire,864,552,'rally','俘获步兵','献贡之路','俘获重伤步兵，护送回神殿再献贡。'],
  crescent_sultanate: [levante,1160,517,'swords','雇佣枪兵','黄金契约','花 135 金立刻募兵，也会动用晋升的积蓄。'],
  aurelian_empire: [levante,845,500,'shield','撤回军区','乡土之盾','征召的民兵离开军区，攻击力减半。'],
  ironforge_guild: [fire,1308,548,'gear','建军械坊','炉火相连','军械坊紧挨炉坊，冶炼加快 25%。'],
};

export function tableau(id, done) {
  const [art,x,y,mark,action,title,explain] = scenes[id];
  const glyph = engraving('controls',mark) ?? engraving('buildings',mark);
  const cursor = `<button type="button" class="folio-site" data-trial style="left:${x/16}%;top:${y/9}%">
    <i>${glyph}</i><span>${action}</span></button>`;
  const scene = `<svg viewBox="0 0 1600 900" preserveAspectRatio="none" aria-hidden="true">${art(id,done)}</svg>
    ${done?'':cursor}`;
  const note = `<div class="fy-panel" aria-live="polite" aria-label="${title}">${yieldStory(id,done)}</div>
    <div class="fy-controls">
      <button class="fy-rule" type="button" aria-expanded="false" aria-controls="fy-tip"
        title="查看规则" aria-label="查看规则">${engraving('controls','advisor')}</button>
      ${done?'<button type="button" class="folio-try" title="再试一次" aria-label="再试一次" data-trial><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 11A8 8 0 1 1 6 18M4 4V11H11"/></svg></button>':''}
    </div>
    <p id="fy-tip" hidden>${explain}</p>`;
  return {scene,note};
}
