import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';
import './hotkey-help-modal.css';

export type SelectionShortcut = 'villagers' | 'army' | 'traders' | 'monks' | 'scouts' | 'subgroup';
type HelpRow = readonly [keys: string, description: string, shortcut?: SelectionShortcut];
const sections: ReadonlyArray<readonly [string, readonly HelpRow[]]> = [
  ['选兵与调度', [
    ['双击 / Ctrl + 单击', '选中屏内同型单位或建筑。按住 Shift 追加到当前选区。'],
    ['Alt / Ctrl + Alt + 拖框', 'Alt 优先选择村民。Ctrl + Alt 只框选军队。'],
    ['. / ,', '依次定位闲置村民 / 闲置军事单位。'],
    ['Shift + .', '全选闲置村民', 'villagers'],
    ['Ctrl + Shift + A', '全选己方军事单位', 'army'],
    ['Alt + 1', '定位下一辆闲置商车', 'traders'],
    ['Alt + 2', '定位下一名闲置僧侣', 'monks'],
    ['Alt + 3', '定位下一名闲置斥候', 'scouts'],
    ['Ctrl + 1–9', '以当前选择建立或覆盖编队。'],
    ['Shift + 1–9', '追加到编队；按数字选队，双击居中。'],
    ['空格 / H', '镜头回到所选目标 / 城镇中心。'],
    ['滚轮 / 中键', '缩放视野；按住拖动环视，双击复位。'],
    ['↑ ↓ ← →', '平移镜头。设置中可加开 WASD，当前选区的指令键优先。'],
    ['Tab', '轮选下一个兵种，轮完回到整队', 'subgroup'],
  ]],
  ['行军与建设', [
    ['Shift + 右键', '依次下达移动、采集等队列指令。'],
    ['右键拖线', '选中陆军拖出阵线；按 A 沿阵线攻移。'],
    ['右键己方建筑 / 载具', '派合适的单位进驻。选中驻军建筑或载具可以全员撤出。'],
    ['A → 左键', '攻击移动到指定位置，沿途自动接敌。'],
    ['Q / W / E', '部队切换方阵、散阵或分翼包抄阵。'],
    ['J / T', '巡逻往返 / 轰击地面。未选中能轰击的单位时，T 打开科技树。'],
    ['G / V', '选中村民按 G 就近避难。选中城镇中心按 V 鸣钟或解除复工。'],
    ['Del', '遣散单位或拆毁建筑，再按一次确认。'],
    ['建造 / 训练', '悬停或用键盘聚焦按钮，可查看对应按键。B 切换建造类别，S 停止村民行动。'],
    ['Shift + 训练', '批量排入 5 名新兵，多座建筑分担队列。'],
    ['右键队列', '从队列条或指令卡的数量角标取消排队。'],
    ['左键拖线', '选城墙或拒马后拖出路线，松开建造。'],
  ]],
  ['视野与战局', [
    ['Alt + F', '选择战术信号点击地图，标记集结或支援。'],
    ['F4', '显示或隐藏国力榜 / 观战总览。'],
    ['F6', '单人开启或接管 AI 托管（内政/军团/全权）。'],
    ['P / Pause', '暂停或恢复单人对局。'],
    ['Tab', '没有混合编队时跳到最近遇袭位置。'],
    ['Esc', '取消指令、取消选择或打开游戏菜单。'],
    ['Ctrl + S / Ctrl + L', '保存进度 / 打开档案读取进度。'],
    ['F5 / F8 / F10', '快速存档 / 快速读档 / 游戏菜单与设置。'],
    ['录像 空格 / ← → / [ ]', '播放或暂停 / 前后跳转 5 秒 / 调整速度，最高 16×。'],
    ['Enter', '打开局内快捷聊天与经典嘲讽语音。'],
  ]],
] as const;

function bindHelpTabs(dialog: HTMLDialogElement): void {
  const tabs = [...dialog.querySelectorAll<HTMLButtonElement>('.hotkey-tabs > button')];
  const body = dialog.querySelector<HTMLElement>('.hotkey-sections')!;
  const panes = [...body.querySelectorAll<HTMLElement>(':scope > section')];
  let selected = -1;
  const select = (index: number) => {
    if (index !== selected) body.scrollTop = 0;
    selected = index;
    for (const [i, tab] of tabs.entries()) {
      tab.setAttribute('aria-selected', String(i === index));
      tab.tabIndex = i === index ? 0 : -1;
      panes[i]!.hidden = i !== index;
    }
  };
  for (const [index, tab] of tabs.entries()) {
    tab.addEventListener('click', () => select(index));
    tab.addEventListener('keydown', event => {
      let next: number;
      switch (event.key) {
        case 'ArrowLeft': next = (index + tabs.length - 1) % tabs.length; break;
        case 'ArrowRight': next = (index + 1) % tabs.length; break;
        case 'Home': next = 0; break;
        case 'End': next = tabs.length - 1; break;
        default: return;
      }
      event.preventDefault();
      select(next);
      tabs[next]?.focus();
    });
  }
  select(0);
}

export function mountHotkeyHelp(onSelect: (shortcut: SelectionShortcut) => void, canSelect: () => boolean): () => void {
  const button = document.createElement('button');
  button.type = 'button';
  button.id = 'btn-hotkey-help';
  button.className = 'bar-button icon-btn';
  button.innerHTML = hudIcon('helpBar');
  button.dataset.tipTitle = '快捷键与进阶战术';
  button.dataset.tipKey = 'F1';
  button.dataset.tip = '查看编队、阵型、微操与战场快捷键速查卡';
  button.setAttribute('aria-label', '快捷键与进阶战术（F1）');
  button.setAttribute('aria-controls', 'hotkey-help-modal');
  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-expanded', 'false');
  document.querySelector('#top-bar .session-controls')!.prepend(button);

  const dialog = campaignDialog('hotkey-help-modal', 'hotkey-help-title', () => dialog.close());
  dialog.innerHTML = `<section class="campaign-book hotkey-book">
    <header class="campaign-header">
      <div class="campaign-heading">
        <span class="campaign-header-mark" aria-hidden="true">${hudIcon('helpBar')}</span>
        <h2 id="hotkey-help-title">快捷键</h2>
      </div>
      <button class="campaign-close" aria-label="关闭速查卡" data-tip-title="关闭" data-tip-key="Esc / F1">${hudIcon('close')}</button>
    </header>
    <div class="hotkey-tabs" role="tablist" aria-label="快捷键分类">${sections.map(([heading], i) =>
      `<button type="button" role="tab" id="hotkey-tab-${i}" aria-controls="hotkey-pane-${i}">${heading}</button>`).join('')}</div>
    <div class="hotkey-sections">${sections.map(([, rows], i) => `
      <section role="tabpanel" id="hotkey-pane-${i}" aria-labelledby="hotkey-tab-${i}" tabindex="0" ${i === 0 ? '' : 'hidden'}><dl>${rows.map(([keys, action, shortcut]) =>
        `<div><dt><kbd>${keys}</kbd></dt><dd>${shortcut
          ? `<button type="button" class="hotkey-action" data-select="${shortcut}">${action}${hudIcon('attackMove')}</button>` : action}</dd></div>`).join('')}</dl></section>`).join('')}
    </div></section>`;
  bindHelpTabs(dialog);
  dialog.querySelector('.campaign-close')!.addEventListener('click', () => dialog.close());
  const actions = dialog.querySelectorAll<HTMLButtonElement>('button[data-select]');
  for (const action of actions) action.addEventListener('click', () => {
    dialog.close();
    onSelect(action.dataset.select as SelectionShortcut);
  });
  dialog.addEventListener('close', () => button.setAttribute('aria-expanded', 'false'));
  dialog.addEventListener('keydown', event => {
    if (event.code !== 'F1' && event.key !== '?') return;
    event.preventDefault();
    event.stopPropagation();
    if (!event.repeat) dialog.close();
  });
  const open = () => {
    if (document.querySelector('dialog[open]')) return;
    for (const action of actions) action.disabled = !canSelect();
    dialog.showModal();
    button.setAttribute('aria-expanded', 'true');
    dialog.querySelector<HTMLElement>('.hotkey-tabs [aria-selected="true"]')?.focus({ preventScroll: true });
  };
  button.addEventListener('click', open);
  return open;
}
