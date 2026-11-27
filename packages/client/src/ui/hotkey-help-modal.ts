import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';
import './hotkey-help-modal.css';

const sections = [
  ['选兵与调度', [
    ['左键 / 拖框', '选中单位；双击选中屏内同类。'],
    ['. / ,', '依次定位闲置村民 / 闲置军事单位。'],
    ['Ctrl + 1–9', '以当前选择建立或覆盖编队。'],
    ['Shift + 1–9', '追加到编队；按数字选队，双击数字居中。'],
    ['空格 / H', '镜头回到所选目标 / 城镇中心。'],
  ]],
  ['行军与建设', [
    ['Shift + 右键', '依次下达移动、采集等指令。'],
    ['右键拖线', '选中陆军，拖出至少 1.5 格来展开阵线。按 A 可让部队沿阵线攻击移动。'],
    ['右键己方石墙', '让步弓手登上已建成的石墙。选中石墙后可命令撤离。'],
    ['A → 左键', '攻击移动到指定位置，沿途接敌。'],
    ['Q / W / E', '军队切换方阵、散阵或分翼阵。'],
    ['Shift + 训练', '一次排入 5 名新兵，多座同类建筑分担队列。'],
    ['左键拖线', '选墙或野战拒马后拖出路线，松开建造。村民和步兵均可铺设拒马。'],
  ]],
  ['视野与战局', [
    ['滚轮', '滚动缩放；按住拖动可 360° 环视，双击中键复位。'],
    ['Tab', '依次跳到近期遇袭位置。'],
    ['Alt + F', '选择战术信号并点击地图，向盟友标记、呼叫集火或请求支援。'],
    ['F4', '显示或隐藏强度榜 / 观战总览。'],
    ['F6', '单人对局可托管内政、军团或全权指挥，再按一次接管。'],
    ['P / Pause', '暂停或恢复单人对局。'],
    ['Ctrl + S / F10', '单人快存 / 打开游戏设置与三语语音菜单。'],
    ['Enter', '打开局内快捷聊天与经典嘲讽语音（11/14/21/30）。'],
  ]],
] as const;

export function mountHotkeyHelp(): () => void {
  const button = document.createElement('button');
  button.type = 'button';
  button.id = 'btn-hotkey-help';
  button.className = 'bar-button icon-btn';
  button.textContent = '?';
  button.title = '快捷键与进阶战术（F1）';
  button.setAttribute('aria-label', button.title);
  button.setAttribute('aria-controls', 'hotkey-help-modal');
  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-expanded', 'false');
  document.querySelector('#top-bar .session-controls')!.prepend(button);

  const dialog = campaignDialog('hotkey-help-modal', 'hotkey-help-title', () => dialog.close());
  dialog.innerHTML = `<section class="campaign-book hotkey-book">
    <header class="campaign-header">
      <h2 id="hotkey-help-title">快捷键与进阶战术</h2>
      <button class="campaign-close" aria-label="关闭速查卡">${hudIcon('close')}</button>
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
