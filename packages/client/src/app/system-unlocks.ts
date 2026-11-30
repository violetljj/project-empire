/**
 * Progressive disclosure of the strategic systems (GDD §7.5). The opening shows only what gathering,
 * building and training need; policies, the scoreboard, edicts and doctrines arrive as the empire grows.
 * A system the player already qualifies for when the match starts unlocks silently; one reached in play
 * is announced once and its control glows. Multiplayer, observers and the "reveal all" preference skip it.
 */
import { AGE_ORDER, type AgeId, type PlayerHudState, type RenderSnapshot } from '@empire/contracts';

export type SystemKey = 'diplomacy' | 'policy' | 'scoreboard' | 'edicts' | 'doctrine' | 'weariness';

export interface UnlockContext {
  player: PlayerHudState;
  snapshot: RenderSnapshot;
  diplomacyLocked: boolean;
}

interface UnlockRule {
  key: SystemKey;
  /** Controls hidden until the system unlocks (none: the system lives inside another panel). */
  hides: readonly string[];
  /** The control that glows when the system arrives. */
  glow?: string;
  ready(ctx: UnlockContext): boolean;
  /** Announced once when the system arrives mid-match. */
  news: string;
  /** Some systems never apply to a match (diplomacy under locked rules). */
  applies?(ctx: UnlockContext): boolean;
}

const reached = (player: PlayerHudState, age: AgeId) => AGE_ORDER.indexOf(player.age) >= AGE_ORDER.indexOf(age);

export const UNLOCK_RULES: readonly UnlockRule[] = [
  {
    key: 'diplomacy', hides: ['#btn-diplomacy'], glow: '#btn-diplomacy',
    applies: ctx => !ctx.diplomacyLocked,
    ready: ctx => ctx.snapshot.players.filter(p => !p.defeated).length >= 3,
    news: '外交开放：可与各国结盟、停战、进贡，或议和、索取称臣。',
  },
  {
    key: 'policy', hides: ['#btn-imperial-policy'], glow: '#btn-imperial-policy',
    ready: ctx => reached(ctx.player, 'feudal'),
    news: '国策开放：四种经济国策任选其一，各有收益与代价。',
  },
  {
    key: 'scoreboard', hides: ['#power-scoreboard'],
    ready: ctx => reached(ctx.player, 'feudal'),
    news: '国力榜开放：随时比较各国的经济、军力、科技与疆域。',
  },
  {
    key: 'edicts', hides: ['#btn-prestige'], glow: '#btn-prestige',
    ready: ctx => (ctx.player.prestige ?? 0) >= 50 || reached(ctx.player, 'castle'),
    news: '帝国敕令开放：以威望换取短期动员，同一时间只能颁行一项。',
  },
  {
    key: 'doctrine', hides: [], glow: '#btn-imperial-policy',
    ready: ctx => reached(ctx.player, 'castle'),
    news: '帝国信条开放：在国政面板里择一，持续到终局。',
  },
  {
    key: 'weariness', hides: [], glow: '#btn-diplomacy',
    ready: ctx => (ctx.player.warWeariness ?? 0) > 0,
    news: '战事拖长，国内开始厌战：厌战过高会降低采集，并影响议和与称臣。',
  },
];

export interface UnlockSink {
  announce(text: string): void;
}

export class SystemUnlocks {
  private readonly unlocked = new Set<SystemKey>();
  private primed = false;

  constructor(private readonly sink: UnlockSink, private readonly root: ParentNode = document) {}

  /** Call on every new match or replay. */
  reset(): void {
    this.unlocked.clear();
    this.primed = false;
    for (const rule of UNLOCK_RULES) for (const sel of rule.hides) this.root.querySelector(sel)?.removeAttribute('data-locked');
  }

  isUnlocked(key: SystemKey): boolean { return this.unlocked.has(key); }

  sync(ctx: UnlockContext | undefined, revealAll: boolean): void {
    const arrived: UnlockRule[] = [];
    for (const rule of UNLOCK_RULES) {
      const applies = !ctx || (rule.applies?.(ctx) ?? true);
      const open = revealAll || !ctx || this.unlocked.has(rule.key) || (applies && rule.ready(ctx));
      if (open && !this.unlocked.has(rule.key)) {
        this.unlocked.add(rule.key);
        if (this.primed && !revealAll && ctx) arrived.push(rule);
      }
      const locked = !this.unlocked.has(rule.key) || !applies;
      for (const sel of rule.hides) {
        const el = this.root.querySelector<HTMLElement>(sel);
        if (el && el.hasAttribute('data-locked') !== locked) el.toggleAttribute('data-locked', locked);
      }
    }
    if (ctx) this.primed = true;
    // Systems that arrive together (feudal brings policy and the scoreboard) share one announcement.
    if (arrived.length) this.sink.announce(arrived.map(rule => rule.news).join('　'));
    for (const rule of arrived) this.glow(rule);
  }

  private glow(rule: UnlockRule): void {
    const glow = rule.glow && this.root.querySelector<HTMLElement>(rule.glow);
    if (!glow) return;
    glow.classList.remove('system-unveil');
    void glow.offsetWidth;
    glow.classList.add('system-unveil');
    glow.addEventListener('animationend', () => glow.classList.remove('system-unveil'), { once: true });
  }
}
