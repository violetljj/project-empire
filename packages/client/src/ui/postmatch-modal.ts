import { SIM_TPS, TEAM_COLORS, type RenderSnapshot, type SimEvent } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SoundEngine } from '../audio/sound-engine.js';
import { campaignDialog } from './campaign-heraldry.js';
import { getCivCrestSvg } from './svg-icons.js';

const REASONS: Record<string, string> = {
  conquest: '征服胜利', regicide: '弑君胜利', wonder: '奇观胜利', relics: '圣物胜利', sacred_sites: '圣地胜利',
};

export class PostmatchModal {
  private readonly root = campaignDialog('postmatch-modal', 'postmatch-title', () => this.hide());

  constructor(
    private readonly registry: ContentRegistry,
    private readonly sound: Pick<SoundEngine, 'playVictoryFanfare'>,
    onRematch: () => void,
    onHome: () => void,
  ) {
    this.root.innerHTML = `
      <section class="campaign-book postmatch-book">
        <header class="postmatch-banner">
          <span class="postmatch-seal"></span><h2 id="postmatch-title"></h2>
          <p class="postmatch-outcome"></p>
        </header>
        <div class="postmatch-scores" tabindex="0" role="region" aria-label="最终积分">
          <table aria-label="各势力最终积分排名">
            <thead><tr><th scope="col">名次</th><th scope="col">势力</th><th scope="col">时代</th>
              <th scope="col">积分</th><th scope="col">状态</th></tr></thead><tbody></tbody>
          </table>
        </div>
        <footer class="postmatch-actions">
          <button type="button" data-home>返回主页</button><button type="button" data-watch>留场观战</button>
          <button type="button" data-rematch>再来一局</button>
        </footer>
      </section>`;
    this.root.querySelector('[data-watch]')!.addEventListener('click', () => this.hide());
    this.root.querySelector('[data-home]')!.addEventListener('click', () => { this.hide(); onHome(); });
    this.root.querySelector('[data-rematch]')!.addEventListener('click', () => { this.hide(); onRematch(); });
  }

  isOpen(): boolean { return this.root.open; }
  hide(): void { this.root.close(); }

  show(snapshot: RenderSnapshot, event: Extract<SimEvent, { type: 'game_over' }>): void {
    if (this.root.open) return;
    const viewer = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId);
    if (!viewer) return;
    const winner = snapshot.players.find(p => !p.defeated && p.team === event.winnerTeam);
    // In conquest and timed victories the simulation also keeps cross-team allied winners alive.
    const won = !viewer.defeated && (viewer.team === event.winnerTeam || !!(winner &&
      viewer.diplomacy?.[winner.playerId] === 'ally' && winner.diplomacy?.[viewer.playerId] === 'ally'));
    this.root.dataset.result = won ? 'victory' : 'defeat';
    this.root.querySelector('.postmatch-seal')!.innerHTML = getCivCrestSvg(viewer.civId);
    this.root.querySelector('#postmatch-title')!.textContent = won ? '胜利' : '战败';
    const seconds = Math.floor(event.tick / SIM_TPS);
    const duration = [Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, '0')).join(':');
    this.root.querySelector('.postmatch-outcome')!.textContent = `${REASONS[event.reason] ?? event.reason} · 对局时长 ${duration}`;
    const scores = [...snapshot.players].sort((a, b) => b.score - a.score || a.playerId - b.playerId);
    const tbody = this.root.querySelector('tbody')!;
    tbody.replaceChildren();
    for (const [index, player] of scores.entries()) {
      const row = tbody.insertRow();
      row.insertCell().textContent = String(index + 1);
      const faction = row.insertCell();
      const dot = document.createElement('i');
      dot.className = 'seat-dot';
      dot.style.setProperty('--seat-color', TEAM_COLORS[player.colorIndex] ?? 'var(--gold)');
      faction.append(dot, this.registry.civilizations.get(player.civId)?.displayName ?? player.civId);
      const seat = document.createElement('small');
      seat.textContent = `${player.playerId + 1} 号 · 第 ${player.team + 1} 队${player.playerId === viewer.playerId ? ' · 我方' : ''}`;
      faction.appendChild(seat);
      row.insertCell().textContent = this.registry.ages.get(player.age)?.displayName ?? player.age;
      row.insertCell().textContent = String(player.score);
      row.insertCell().textContent = player.defeated ? '已淘汰' : '存活';
    }
    this.root.showModal();
    this.root.querySelector('.postmatch-scores')!.scrollTop = 0;
    this.sound.playVictoryFanfare(won);
  }
}
