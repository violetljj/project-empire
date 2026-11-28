import { TEAM_COLORS } from '@empire/contracts';
import type { ToastTone } from '../app/game-state.js';
import './mp-chat-bar.css';

const calls = [
  ['11', '哈哈', '哈哈哈哈！'],
  ['14', '快开!', '快开始游戏吧！'],
  ['21', '发起总攻', '全军总攻！'],
  ['30', '请求支援', '请求紧急支援！'],
] as const;

export function formatChatText(text: string): string {
  const call = calls.find(([code]) => code === text.trim());
  return call ? `${call[0]} · ${call[2]}` : text;
}

/** A single match feed for relay chat and local session notices. */
export class MpChatBar {
  private readonly root = document.createElement('div');
  private readonly feed = document.createElement('div');
  private readonly toggle = document.createElement('button');
  private readonly editor = document.createElement('div');
  private readonly input = document.createElement('input');
  private readonly expires = new Map<HTMLElement, number>();
  private readonly listeners = new AbortController();

  constructor(dock: HTMLElement, private readonly send: (text: string) => boolean) {
    this.root.className = 'mp-chat-bar';
    this.feed.className = 'mp-field-feed';
    this.feed.setAttribute('role', 'log');
    this.feed.setAttribute('aria-label', '房间消息');
    this.toggle.type = 'button';
    this.toggle.className = 'mp-field-toggle';
    this.toggle.textContent = '房间聊天 ';
    const key = document.createElement('kbd');
    key.textContent = 'Enter';
    this.toggle.append(key);
    this.toggle.setAttribute('aria-controls', 'mp-field-editor');
    this.toggle.setAttribute('aria-expanded', 'false');
    this.toggle.onclick = () => this.expand(this.editor.hidden);

    this.editor.id = 'mp-field-editor';
    this.editor.hidden = true;
    this.input.type = 'text';
    this.input.autocomplete = 'off';
    this.input.maxLength = 160;
    this.input.placeholder = '发送给房间内所有玩家…';
    this.input.setAttribute('aria-label', '房间聊天消息');
    const submit = document.createElement('button');
    submit.type = 'button';
    submit.textContent = '发送';
    submit.onclick = () => this.submit();
    const quick = document.createElement('div');
    quick.className = 'mp-field-calls';
    for (const [code, short, phrase] of calls) {
      const button = document.createElement('button');
      const number = document.createElement('kbd');
      number.textContent = code;
      button.type = 'button';
      button.title = phrase;
      button.append(number, ' ' + short);
      button.onclick = () => { if (this.send(code)) this.expand(false); };
      quick.append(button);
    }
    this.editor.append(this.input, submit, quick);
    this.root.append(this.feed, this.toggle, this.editor);
    dock.append(this.root);

    this.root.addEventListener('keydown', event => {
      // Keep chat shortcuts and IME composition away from unit hotkeys.
      event.stopPropagation();
      if (event.isComposing || event.keyCode === 229) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        this.expand(false);
      } else if (event.key === 'Enter' && event.target === this.input) {
        event.preventDefault();
        if (!event.repeat) this.submit();
      }
    });
    window.addEventListener('keydown', event => {
      if (event.key !== 'Enter' || event.defaultPrevented || event.repeat || event.isComposing ||
        event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || document.querySelector('dialog[open]')) return;
      const target = event.target;
      if (target instanceof HTMLElement && (target.isContentEditable ||
        target.closest('input,textarea,select,button,a[href],[role="button"]'))) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      this.expand(true);
    }, { capture: true, signal: this.listeners.signal });
    document.addEventListener('pointerdown', event => {
      if (!this.editor.hidden && event.target instanceof Node && !this.root.contains(event.target)) this.expand(false);
    }, { capture: true, signal: this.listeners.signal });
  }

  private submit(): void {
    const text = this.input.value.trim();
    if (text && !this.send(text)) return;
    this.input.value = '';
    this.expand(false);
  }

  private expand(open: boolean): void {
    this.editor.hidden = !open;
    this.toggle.setAttribute('aria-expanded', String(open));
    if (open) this.input.focus({ preventScroll: true });
    else if (this.editor.contains(document.activeElement) && document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
  }

  showMessage(sender: string, text: string, seat: number): void {
    if (seat === -1) { this.showSystem(text); return; }
    this.appendLine(sender, text, TEAM_COLORS[seat] ?? 'var(--gold)');
  }

  showSystem(text: string, tone: ToastTone = 'info'): void {
    this.appendLine('系统', text, 'var(--system-ink)', tone);
  }

  private appendLine(label: string, text: string, accent: string, tone?: ToastTone): void {
    const line = document.createElement('p');
    const from = document.createElement('strong');
    line.className = 'mp-field-message';
    line.style.setProperty('--speaker-color', accent);
    if (tone) line.dataset.systemTone = tone;
    from.textContent = label;
    line.append(from, document.createTextNode(text));
    this.feed.append(line);
    this.feed.scrollTop = this.feed.scrollHeight;
    const remove = (node: HTMLElement) => {
      clearTimeout(this.expires.get(node));
      this.expires.delete(node);
      node.remove();
    };
    this.expires.set(line, window.setTimeout(() => remove(line), 8350));
    const oldest = this.feed.firstElementChild;
    if (this.feed.childElementCount > 32 && oldest instanceof HTMLElement) remove(oldest);
  }

  dispose(): void {
    this.listeners.abort();
    for (const timer of this.expires.values()) clearTimeout(timer);
    this.expires.clear();
    this.root.remove();
  }
}
