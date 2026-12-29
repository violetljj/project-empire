// Landscape plates for the civilisation picker. Draw once, then let the
// two canvas layers crossfade. All contours are generated here, with no
// imported imagery, model cutouts or animation loop.
import { landscape } from './plates.js';
import { xuanyao } from './ink-jade.js';
import { aegis, steppe } from './ink-plains.js';
import { frostwolf } from './ink-north.js';
import { solaris } from './ink-sun.js';
import { crescent } from './ink-dunes.js';
import { aurelian } from './ink-bosphorus.js';
import { voyage } from './ink-chart.js';
import { ironforge } from './ink-forge.js';

// Civilisation identity and signature.
export const CIVS = {
  random: ['开战时揭晓文明', ''],
  aegis_kingdom: ['点燃烽火，集结骑士冲锋', '烽火'],
  steppe_khanate: ['收起营帐，随军迁徙', '迁营'],
  xuanyao_dynasty: ['连坊增产，派官收税', '坊区'],
  frostwolf_jarldom: ['沿岸突袭，以劫掠赢得名望', '长船登陆'],
  solaris_dominion: ['俘敌献祭，推进时代', '俘获'],
  crescent_sultanate: ['花费黄金，即刻募兵', '雇佣'],
  aurelian_empire: ['以黄金换取停战或策反敌军', '收买'],
  ironforge_guild: ['连接工坊，提升产能', '流水线'],
};

const editions = {
  aegis_kingdom: aegis,
  steppe_khanate: steppe,
  xuanyao_dynasty: xuanyao,
  frostwolf_jarldom: frostwolf,
  solaris_dominion: solaris,
  crescent_sultanate: crescent,
  aurelian_empire: aurelian,
  ironforge_guild: ironforge,
};

export function stageRealms(stage) {
  return landscape(stage, (b, id) => {
    const portrait = id.startsWith('unit:');
    const nation = portrait ? id.slice(5) : id;
    (editions[nation] ?? voyage)(b, portrait);
    if (portrait && nation !== 'steppe_khanate') {
      // A bank of haze separates the inked silhouette from the skyline.
      const mist = nation === 'frostwolf_jarldom' ? '#c6dad0' : '#fad59c';
      b.glow(1032,350,534,388,mist+'d0',mist+'80',mist+'00');
      b.path('M418 702L761 631 821 624 795 617 918 609 1208 604 1190 610 1350 613 1600 573V900H418Z',
        b.wash(601,704,'#23303a','#101c2a'));
      b.path('M765 630L932 608 1297 605 1171 615 979 613Z M1178 623L1374 608 1318 617Z',mist+'66');
    }
    b.box(0, 550, 1600, 350, b.wash(550, 828, '#0e192300', '#0d1a248f', '#0d1923'));
  });
}
