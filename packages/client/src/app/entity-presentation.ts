import type { EntityDef, EntityRenderState, VillagerRole } from '@empire/contracts';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';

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
  repairing: '修理中',
  trading: '跑商中',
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

export function strategicStatus(def: EntityDef | undefined, entity: EntityRenderState, snapshot: ClientBattleSnapshot): string | undefined {
  if (def?.isTradeWaystation) {
    const progress = entity.waystationCaptureProgress;
    const capture = progress === undefined ? '视野外 · 占领进度未知' : `占领进度 ${Math.round(progress * 100)}%`;
    return `<strong>${capture}</strong><br>商路收益 +25% · 每 3 秒征收过路税`;
  }
  if (entity.kind === 'unit' && def?.tags.includes('trade')) {
    const cargo = RESOURCE_ZH[entity.tradeCargoResource ?? 'gold'];
    const load = snapshot.loadedTradeCartIds?.has(entity.id) ? '满载' : '空载';
    return `<strong>${cargo} · ${load}</strong> · ${ACTION_ZH[entity.action] ?? entity.action}`;
  }
  if (entity.veteranRank === 3) return '<strong>指挥官光环</strong> · 4 格内友军攻击间隔缩短 8%';
  return undefined;
}

export function stationOwner(entity: EntityRenderState, snapshot: ClientBattleSnapshot): string {
  if (entity.waystationCaptureProgress === undefined) return '归属未知';
  const id = entity.waystationOwnerId;
  if (id === undefined || id < 0) return '中立 · 无主';
  if (id === snapshot.viewerPlayerId) return '我方占领';
  return snapshot.players.find(player => player.playerId === id)?.name ?? `势力 ${id + 1}`;
}

const VILLAGER_ROLES: Record<VillagerRole, string> = {
  idle: '平民工匠',
  lumberjack: '伐木工',
  gold_miner: '金矿工',
  stone_miner: '采石工',
  farmer: '农夫',
  hunter: '猎人',
  shepherd: '牧羊人',
  forager: '采集者',
  builder: '建筑工匠',
};

export function roleName(def: EntityDef | undefined, entity: EntityRenderState): string {
  if (entity.defId === 'villager') return VILLAGER_ROLES[entity.villagerRole ?? 'idle'];
  const tags = def?.tags ?? [];
  const roles = [
    ['dock', '海军生产与渔获交付'], ['transport', '两栖运输'], ['fishing_boat', '渔业船只'], ['ship', '海军舰船'],
    ['trade', '贸易马车'], ['relic', '圣物'], ['villager', '平民工匠'], ['defense', '城防建筑'],
    ['town_center', '城镇中枢'], ['religious', '宗教建筑'], ['monk', '宗教单位'],
    ['camel', '骆驼骑兵'], ['cavalry', tags.includes('archer') ? '骑射单位' : '骑兵单位'],
    ['siege', '攻城器械'], ['infantry', '步兵单位'], ['archer', '远程步兵'],
    ['wonder', '文明奇观'], ['tech', '科技建筑'], ['economic', '经济建筑'], ['military', '军事建筑'],
  ] as const;
  const role = roles.find(([tag]) => tags.includes(tag))?.[1];
  return role ?? (entity.kind === 'resource' ? '自然资源' : entity.kind === 'building' ? '城镇建筑' : '作战单位');
}
