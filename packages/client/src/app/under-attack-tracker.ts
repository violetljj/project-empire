import { MILLI_TILE, type RenderSnapshot } from '@empire/contracts';
import { game, sound } from './game-state.js';
import { hudIcon } from '../ui/svg-icons.js';

const lifetimeMs = 12_000;
interface Front { x: number; z: number; updated: number }

/** Nearby victims share one front. Retain distant fronts for successive Tab presses. */
export class UnderAttackTracker {
  private readonly fronts: Front[] = [];
  private readonly button = document.createElement('button');
  private readonly count = document.createElement('span');
  private readonly seenAtTick = new Set<number>();
  private lastEventTick = -1;
  private lastSound = -Infinity;
  private lastJump = -Infinity;
  private previous?: Front;
  private expiry?: number;

  get active(): boolean { return !this.button.hidden; }

  constructor() {
    const button = this.button;
    button.type = 'button';
    button.id = 'btn-under-attack';
    this.count.className = 'front-count';
    this.count.hidden = true;
    const shortcut = document.createElement('kbd');
    shortcut.textContent = 'Tab';
    shortcut.setAttribute('aria-hidden', 'true');
    button.innerHTML = hudIcon('statAtk');
    button.append('遇袭', this.count, shortcut);
    button.setAttribute('aria-keyshortcuts', 'Tab');
    button.title = '定位最近遇袭点，连续点击或按 Tab 轮切战线';
    button.hidden = true;
    button.addEventListener('click', () => this.jump());
    (document.getElementById('hud-alert-stack') ?? document.querySelector('.field-controls'))?.prepend(button);
  }

  receive(snapshot: RenderSnapshot): void {
    const now = performance.now();
    let changed = false;
    for (const event of snapshot.events) {
      if (event.type !== 'under_attack' || event.playerId !== snapshot.viewerPlayerId || event.tick < this.lastEventTick) continue;
      if (event.tick !== this.lastEventTick) {
        this.seenAtTick.clear();
        this.lastEventTick = event.tick;
      }
      if (this.seenAtTick.has(event.entityId)) continue;
      this.seenAtTick.add(event.entityId);
      const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
      this.prune(now);
      const index = this.fronts.findIndex(f => Math.hypot(f.x - x, f.z - z) <= 4);
      const front = index >= 0 ? this.fronts.splice(index, 1)[0]! : { x, z, updated: now };
      front.x = x; front.z = z; front.updated = now;
      this.fronts.unshift(front);
      game.minimap?.addAttack(x, z);
      changed = true;
    }
    if (!changed) return;
    if (now - this.lastSound >= 4500) {
      sound.playTownBell();
      this.lastSound = now;
    }
    this.refreshAlert(now);
  }

  private prune(now: number): void {
    while (this.fronts.length && now - this.fronts[this.fronts.length - 1]!.updated >= lifetimeMs) this.fronts.pop();
  }

  private refreshAlert(now: number): void {
    window.clearTimeout(this.expiry);
    this.prune(now);
    const count = this.fronts.length;
    this.button.hidden = count === 0;
    this.button.setAttribute('aria-label', count > 1 ? `定位遇袭战线，共 ${count} 处` : '定位遇袭地点');
    this.count.hidden = count < 2;
    this.count.textContent = count > 1 ? `×${count}` : '';
    const oldest = this.fronts[count - 1];
    if (oldest) this.expiry = window.setTimeout(() => this.refreshAlert(performance.now()),
      Math.ceil(oldest.updated + lifetimeMs - now));
  }

  jump(): boolean {
    const now = performance.now();
    this.prune(now);
    if (!game.world || !this.fronts.length) return false;
    const index = this.previous && now - this.lastJump < 2000 ? this.fronts.indexOf(this.previous) : -1;
    const front = this.fronts[(index + 1) % this.fronts.length]!;
    game.world.cameraRig.focusOnTile(front.x, front.z);
    this.previous = front;
    this.lastJump = now;
    return true;
  }

  reset(): void {
    this.fronts.length = 0;
    this.refreshAlert(performance.now());
    this.seenAtTick.clear();
    this.lastEventTick = -1;
    this.previous = undefined;
    this.lastJump = this.lastSound = -Infinity;
  }
}
