import { describe, expect, it } from 'vitest';
import type { DiplomaticOffer } from '@empire/contracts';
import { endgameNews, offerHeadline, offerTerms, termsCommand } from '../src/ui/endgame-terms.js';

const offer = (patch: Partial<DiplomaticOffer>): DiplomaticOffer =>
  ({ id: 1, fromPlayerId: 2, toPlayerId: 0, kind: 'peace', subjectId: 2, expiresTick: 600, ...patch });

const button = (attrs: Record<string, string>) =>
  ({ dataset: attrs, hasAttribute: (n: string) => n in attrs }) as unknown as HTMLButtonElement;

describe('endgame terms in the interface', () => {
  it('phrases terms from the receiver side', () => {
    expect(offerHeadline(offer({}), '苍穹汗国')).toBe('苍穹汗国 遣使求和');
    expect(offerHeadline(offer({ kind: 'vassalage' }), '苍穹汗国')).toBe('苍穹汗国 愿奉我为宗主');
    expect(offerHeadline(offer({ kind: 'vassalage', subjectId: 0 }), '苍穹汗国')).toBe('苍穹汗国 要求我方称臣');
    expect(offerHeadline(offer({ kind: 'surrender', subjectId: 0 }), '苍穹汗国')).toBe('苍穹汗国 劝我方投降');
    expect(offerTerms(offer({ tribute: { gold: 200, food: 300 } }))).toContain('对方献上 食 300、金 200');
    expect(offerTerms(offer({ kind: 'vassalage', tributeRatePct: 15 }))).toContain('15%');
  });

  it('reports settlements publicly and offers or refusals only to the parties', () => {
    const realm = (id: number) => (id === 0 ? '我方' : `国${id}`);
    const resolved = (patch: object) => ({ type: 'terms_resolved', tick: 1, offerId: 1, kind: 'vassalage', subjectId: 2, otherId: 3, accepted: true, ...patch }) as const;
    expect(endgameNews(resolved({}), realm, 0)?.text).toBe('国2向国3称臣，成为其藩属');
    expect(endgameNews(resolved({}), realm, 0)?.horn).toBeUndefined();
    expect(endgameNews(resolved({ subjectId: 0 }), realm, 0)).toMatchObject({ text: '我方向国3称臣，成为其藩属', horn: 'ally' });
    expect(endgameNews(resolved({ accepted: false, kind: 'peace', subjectId: 0 }), realm, 0, 0)?.text).toBe('国3未接受我方的议和条款');
    expect(endgameNews(resolved({ accepted: false }), realm, 0, 2)).toBeUndefined();
    const offered = { type: 'terms_offered', tick: 1, offer: offer({ fromPlayerId: 0, toPlayerId: 2, kind: 'surrender', subjectId: 2 }) } as const;
    expect(endgameNews(offered, realm, 0)?.text).toBe('已向国2劝降，静候答复');
    expect(endgameNews({ ...offered, offer: offer({ fromPlayerId: 2, toPlayerId: 3 }) }, realm, 0)).toBeUndefined();
    expect(endgameNews({ ...offered, offer: offer({ fromPlayerId: 2, toPlayerId: 3 }) }, realm, -1)?.text).toBe('国2向国3遣使求和');
    expect(endgameNews({ type: 'player_defeated', tick: 1, playerId: 2, reason: 'conquest', byPlayerId: 0 }, realm, 0)?.text).toBe('国2被我方征服');
    expect(endgameNews({ type: 'player_defeated', tick: 1, playerId: 2, reason: 'surrender', byPlayerId: 0 }, realm, 0)).toBeUndefined();
  });

  it('builds the right command: we yield for peace, they yield for vassalage and surrender', () => {
    expect(termsCommand(button({ terms: 'peace' }), 0, 3)).toMatchObject({ type: 'propose_terms', kind: 'peace', subjectId: 0, targetPlayerId: 3 });
    expect(termsCommand(button({ terms: 'vassalage' }), 0, 3)).toMatchObject({ kind: 'vassalage', subjectId: 3 });
    expect(termsCommand(button({ terms: 'surrender' }), 0, 3)).toMatchObject({ kind: 'surrender', subjectId: 3 });
    expect(termsCommand(button({ independenceBtn: '', 'data-independence-btn': '' }), 0, 0)).toMatchObject({ type: 'declare_independence' });
    expect(termsCommand(button({ stance: 'ally' }), 0, 3)).toBeUndefined();
  });
});
