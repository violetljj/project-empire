import type { EntityDef, EntityRenderState } from '@empire/contracts';

export const AGE_ROMAN: Record<string, string> = {
  dark: 'I',
  feudal: 'II',
  castle: 'III',
  imperial: 'IV',
};

export const FORMATION_ZH: Record<string, string> = {
  box: '方阵',
  staggered: '散阵',
  flank: '分翼阵',
  line: '横列阵',
};

export const ACTION_ZH: Record<string, string> = {
  idle: '待命',
  moving: '行军中',
  gathering: '采集中',
  returning: '搬运回城',
  building: '建造中',
  attacking: '交战中',
  packing: '收起中',
  unpacking: '架设中',
  dead: '已阵亡',
};

export const RESOURCE_ZH: Record<string, string> = {
  food: '食物',
  wood: '木材',
  gold: '黄金',
  stone: '石材',
};

export function roleName(def: EntityDef | undefined, entity: EntityRenderState): string {
  const tags = def?.tags ?? [];
  const roles = [
    ['relic', '圣物'], ['villager', '平民工匠'], ['defense', '城防建筑'],
    ['town_center', '城镇中枢'], ['religious', '宗教建筑'], ['monk', '宗教单位'],
    ['camel', '骆驼骑兵'], ['cavalry', tags.includes('archer') ? '骑射单位' : '骑兵单位'],
    ['siege', '攻城器械'], ['infantry', '步兵单位'], ['archer', '远程步兵'],
    ['wonder', '文明奇观'], ['tech', '科技建筑'], ['economic', '经济建筑'], ['military', '军事建筑'],
  ] as const;
  const role = roles.find(([tag]) => tags.includes(tag))?.[1];
  return role ?? (entity.kind === 'resource' ? '自然资源' : entity.kind === 'building' ? '城镇建筑' : '作战单位');
}
