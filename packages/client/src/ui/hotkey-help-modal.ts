import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';
import './hotkey-help-modal.css';

const sections = [
  ['选兵与调度', [
    ['左键 / 拖框', '选中单位；双击选中屏内同类。'],
    ['. / ,', '依次定位闲置村民 / 闲置军事单位。'],
    ['Ctrl + 1–9', '以当前选择建立或覆盖编队。'],
    ['Shift + 1–9', '追加到编队；按数字选队，双击居中。'],
    ['空格 / H', '镜头回到所选目标 / 城镇中心。'],
    ['滚轮 / 中键', '缩放视野；按住拖动环视，双击复位。'],
    ['Tab', '依次跳到近期遇袭位置。'],
  ]],
  ['行军与建设', [
    ['Shift + 右键', '依次下达移动、采集等队列指令。'],
    ['右键拖线', '选中陆军拖出阵线；按 A 沿阵线攻移。'],
    ['右键己方石墙', '步弓手登墙作战；选中石墙可撤离。'],
    ['A → 左键', '攻击移动到指定位置，沿途自动接敌。'],
    ['Q / W / E', '部队切换方阵、散阵或分翼包抄阵。'],
    ['建造 / 训练', '悬停或用键盘聚焦按钮，可查看对应按键。B 切换建造类别，S 停止村民行动。'],
    ['Shift + 训练', '批量排入 5 名新兵，多座建筑分担队列。'],
    ['左键拖线', '选城墙或拒马后拖出路线，松开建造。'],
  ]],
  ['视野与战局', [
    ['Alt + F', '选择战术信号点击地图，标记集结或支援。'],
    ['F4', '显示或隐藏国力榜 / 观战总览。'],
    ['F6', '单人开启或接管 AI 托管（内政/军团/全权）。'],
    ['P / Pause', '暂停或恢复单人对局。'],
    ['Esc', '取消指令、取消选择或打开游戏菜单。'],
    ['Ctrl + S / F10', '单人快速存档 / 打开游戏菜单与设置。'],
    ['Enter', '打开局内快捷聊天与经典嘲讽语音。'],
  ]],
] as const;

export function mountHotkeyHelp(): () => void {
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
        <h2 id="hotkey-help-title">快捷键与进阶战术</h2>
        <span class="campaign-subtitle">编队、阵型与战场调度速查</span>
      </div>
      <button class="campaign-close" aria-label="关闭速查卡" data-tip-title="关闭" data-tip-key="Esc / F1">${hudIcon('close')}</button>
    </header>
    <div class="hotkey-sections">${sections.map(([heading, rows]) => `
      <section><h3>${heading}</h3><dl>${rows.map(([keys, action]) =>
        `<div><dt><kbd>${keys}</kbd></dt><dd>${action}</dd></div>`).join('')}</dl></section>`).join('')}
    </div></section>`;
  dialog.querySelector('.campaign-close')!.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => button.setAttribute('aria-expanded', 'false'));
  dialog.addEventListener('keydown', event => {
    if (event.code !== 'F1' && event.key !== '?') return;
    event.preventDefault();
    event.stopPropagation();
    if (!event.repeat) dialog.close();
  });
  const open = () => {
    if (document.querySelector('dialog[open]')) return;
    dialog.showModal();
    button.setAttribute('aria-expanded', 'true');
  };
  button.addEventListener('click', open);
  return open;
}
