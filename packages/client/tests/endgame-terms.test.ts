import { describe, expect, it } from 'vitest';
import type { DiplomaticOffer } from '@empire/contracts';
import { offerHeadline, offerTerms, termsCommand } from '../src/ui/endgame-terms.js';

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

  it('builds the right command: we yield for peace, they yield for vassalage and surrender', () => {
    expect(termsCommand(button({ terms: 'peace' }), 0, 3)).toMatchObject({ type: 'propose_terms', kind: 'peace', subjectId: 0, targetPlayerId: 3 });
    expect(termsCommand(button({ terms: 'vassalage' }), 0, 3)).toMatchObject({ kind: 'vassalage', subjectId: 3 });
    expect(termsCommand(button({ terms: 'surrender' }), 0, 3)).toMatchObject({ kind: 'surrender', subjectId: 3 });
    expect(termsCommand(button({ independenceBtn: '', 'data-independence-btn': '' }), 0, 0)).toMatchObject({ type: 'declare_independence' });
    expect(termsCommand(button({ stance: 'ally' }), 0, 3)).toBeUndefined();
  });
});
