import type { FlareIntent } from '@empire/contracts';
import { game, registry, sendCommand, setFlareMode } from '../app/game-state.js';
import { canSignalAllies, homeSignals, sendHomeSignal, type HomeSignal } from './diplomacy-modal.js';
import { hudIcon, type HudIconKey } from './svg-icons.js';
import './tactical-signals.css';

export const signalLabels = {
  ping: ['signalPin', '标记'], attack: ['statAtk', '集结总攻'], defend: ['shield', '紧急协防'], resources: ['carry', '请求资源'],
} as const satisfies Record<FlareIntent, readonly [HudIconKey, string]>;

export function mountFlareWheel(select: (intent: FlareIntent) => void): void {
  const trigger = document.getElementById('btn-flare')!;
  const wheel = document.createElement('div');
  wheel.id = 'flare-wheel';
  wheel.setAttribute('role', 'group');
  wheel.setAttribute('aria-label', '盟友战术信号');
  trigger.setAttribute('aria-controls', wheel.id);
  const markIntent = (selected: FlareIntent) => {
    for (const choice of wheel.querySelectorAll<HTMLButtonElement>('[data-intent]')) {
      choice.setAttribute('aria-pressed', String(choice.dataset.intent === selected));
    }
  };
  for (const intent of Object.keys(signalLabels) as FlareIntent[]) {
    const choice = document.createElement('button');
    choice.type = 'button';
    choice.dataset.intent = intent;
    const [icon, label] = signalLabels[intent];
    choice.innerHTML = hudIcon(icon);
    choice.append(label);
    choice.setAttribute('aria-pressed', String(intent === 'ping'));
    choice.addEventListener('click', () => {
      select(intent);
      markIntent(intent);
    });
    wheel.append(choice);
  }
  for (const key of Object.keys(homeSignals) as HomeSignal[]) {
    const { icon, note } = homeSignals[key];
    const choice = document.createElement('button');
    choice.type = 'button';
    choice.dataset.homeSignal = key;
    choice.title = key === 'hold' ? '请盟友驻守我方据点' : key === 'free' ? '解除固守，由盟友自行选择进攻目标' : '向全体盟友立即发送资源请求';
    choice.innerHTML = hudIcon(icon);
    choice.append(note);
    choice.hidden = true;
    choice.addEventListener('click', () => {
      if (!game.flareMode || !game.latestSnapshot) return;
      setFlareMode(false);
      sendHomeSignal(game.latestSnapshot, key, registry, sendCommand);
    });
    wheel.append(choice);
  }
  trigger.addEventListener('click', () => {
    markIntent(game.flareIntent);
    const available = !!game.latestSnapshot && canSignalAllies(game.latestSnapshot);
    for (const choice of wheel.querySelectorAll<HTMLButtonElement>('[data-home-signal]')) choice.hidden = !available;
  });
  trigger.after(wheel);
}
