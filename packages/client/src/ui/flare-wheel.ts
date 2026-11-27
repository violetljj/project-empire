import type { FlareIntent } from '@empire/contracts';
import './tactical-signals.css';

export const signalLabels = {
  ping: ['📍', '标记'], attack: ['⚔', '集火进攻'], defend: ['🛡', '速来协防'], resources: ['💰', '请求资源'],
} as const satisfies Record<FlareIntent, readonly [string, string]>;

export function mountFlareWheel(select: (intent: FlareIntent) => void): void {
  const trigger = document.getElementById('btn-flare')!;
  const wheel = document.createElement('div');
  wheel.id = 'flare-wheel';
  wheel.setAttribute('role', 'group');
  wheel.setAttribute('aria-label', '盟友战术信号');
  trigger.setAttribute('aria-controls', wheel.id);
  for (const intent of Object.keys(signalLabels) as FlareIntent[]) {
    const choice = document.createElement('button');
    choice.type = 'button';
    choice.dataset.intent = intent;
    choice.textContent = signalLabels[intent].join(' ');
    choice.setAttribute('aria-pressed', String(intent === 'ping'));
    choice.addEventListener('click', () => {
      select(intent);
      for (const button of wheel.children) button.setAttribute('aria-pressed', String(button === choice));
    });
    wheel.append(choice);
  }
  trigger.after(wheel);
}
