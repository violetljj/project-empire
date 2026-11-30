import { describe, expect, it } from 'vitest';
import { splitTradeoff } from '../src/ui/tradeoff-text.js';

describe('policy, doctrine and edict trade-offs', () => {
  it('uses the explicit ； to separate the price', () => {
    const t = splitTradeoff('村民采食加快 15%，农田储量增加 30%；伐木减慢 20%，早期房屋与军营的木料更紧。');
    expect(t.gains).toEqual(['村民采食加快 15%', '农田储量增加 30%']);
    expect(t.costs).toEqual(['伐木减慢 20%', '早期房屋与军营的木料更紧']);
  });

  it('keeps cheaper prices and shorter training on the benefit side', () => {
    const t = splitTradeoff('军事单位木材与黄金造价降低 10%，训练用时缩短 22%；城镇繁荣税收降低 40%、贸易收益降低 10%');
    expect(t.gains).toEqual(['军事单位木材与黄金造价降低 10%', '训练用时缩短 22%']);
    expect(t.costs).toHaveLength(2);
  });

  it('reads edicts without ； by meaning, and lifts the prestige cost and duration out', () => {
    const t = splitTradeoff('消耗 60 威望。40 秒内军事建筑训练速度提高 45%、军事单位移速提高 12%，采集效率降低 22%、建造速度降低 20%。');
    expect(t.duration).toBe('40 秒');
    expect(t.gains).toEqual(['军事建筑训练速度提高 45%', '军事单位移速提高 12%']);
    expect(t.costs).toEqual(['采集效率降低 22%', '建造速度降低 20%']);
  });

  it('drops the permanent tag and keeps exclusivity as a note', () => {
    const t = splitTradeoff('【与「轻装奔袭」互斥】全部步兵生命 +18%、近远护甲 +1，代价：移速 -5%。永久生效。');
    expect(t.note).toBe('与「轻装奔袭」互斥');
    expect(t.gains).toContain('全部步兵生命 +18%');
    expect(t.costs).toEqual(['移速 -5%']);
  });
});
