import { SIM_TPS, type ReplayDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import { matchArchive, parseArchiveReplay, type ArchiveEntry, type ArchiveSummary } from '../storage/match-archive.js';
import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';
import './archive-modal.css';

const timeLabel = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' });
const names = new Map(BASE_CONTENT_PACK.civilizations.map(civ => [civ.id, civ.displayName]));
const maps = new Map(BASE_CONTENT_PACK.mapTemplates.map(map => [map.id, map.displayName]));

function duration(ticks: number): string {
  const seconds = Math.floor(ticks / SIM_TPS);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

function makeButton(label: string, onClick: () => void): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  button.addEventListener('click', onClick);
  return button;
}

function download(entry: ArchiveEntry): void {
  const blob = new Blob([JSON.stringify(entry.replay)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `empire-${entry.kind}-seed${entry.replay.seed}-t${entry.finalTick}.json`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export class ArchiveModal {
  private readonly root = campaignDialog('archive-modal', 'archive-title', () => this.hide());
  private readonly list: HTMLUListElement;
  private readonly status: HTMLParagraphElement;
  private busy = false;
  private visit = 0;

  constructor(private readonly actions: { onOpen: (entry: ArchiveEntry) => void }) {
    this.root.innerHTML = `
      <section class="campaign-book archive-book">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('archives')}</span><h2 id="archive-title">存档与录像</h2></div>
          <button type="button" class="campaign-close" aria-label="关闭存档与录像" data-tip-title="关闭" data-tip-key="Esc">${hudIcon('close')}</button>
        </header>
        <div class="archive-body" tabindex="0" role="region" aria-label="对局存档列表">
          <p class="archive-status" role="status"></p>
          <ul class="archive-list" aria-label="对局存档与录像"></ul>
        </div>
        <footer class="archive-actions">
          <span class="archive-count"></span>
          <button type="button" data-import-replay>导入 JSON 录像</button>
          <input type="file" accept="application/json,.json" hidden>
        </footer>
      </section>`;
    this.list = this.root.querySelector('.archive-list')!;
    this.status = this.root.querySelector('.archive-status')!;
    this.root.querySelector('.campaign-close')!.addEventListener('click', () => this.hide());
    const input = this.root.querySelector('input')!;
    this.root.querySelector('[data-import-replay]')!.addEventListener('click', () => input.click());
    input.addEventListener('change', () => {
      const file = input.files?.[0];
      input.value = '';
      if (file) void this.run(async () => {
        const replay = await this.readFile(file);
        const entry = await matchArchive.save(replay, 'replay', file.name.replace(/\.json$/i, ''));
        await this.refresh();
        this.status.textContent = entry.volatile ? '已导入到当前页面。浏览器未允许持久存储。' : '录像已导入。';
      });
    });
  }

  show(): void {
    if (this.root.open) return;
    const visit = ++this.visit;
    this.list.replaceChildren();
    this.status.textContent = '正在读取对局档案…';
    this.root.showModal();
    void this.refresh().catch(() => {
      if (this.root.open && this.visit === visit) this.status.textContent = '读取档案失败。';
    });
  }

  hide(): void {
    this.root.close();
  }

  private async readFile(file: File): Promise<ReplayDocument> {
    try { return parseArchiveReplay(await file.text()); }
    catch { throw new Error('无法导入。请选择有效的帝国录像 JSON。'); }
  }

  private async refresh(): Promise<void> {
    const visit = this.visit;
    const records = await matchArchive.list();
    if (!this.root.open || visit !== this.visit) return;
    this.list.replaceChildren(...records.map(record => this.row(record)));
    this.status.textContent = records.length ? '' : '暂无存档或录像。可导入 JSON 录像，或在局内保存进度。';
    const countEl = this.root.querySelector<HTMLElement>('.archive-count');
    if (countEl) countEl.textContent = records.length ? `共 ${records.length} 条记录` : '本地无存档记录';
  }

  private row(record: ArchiveSummary): HTMLLIElement {
    const row = document.createElement('li');
    const detail = document.createElement('div');
    const titleRow = document.createElement('div');
    titleRow.className = 'archive-title-row';
    const badge = document.createElement('span');
    badge.className = `archive-badge ${record.kind === 'save' ? 'is-save' : 'is-replay'}`;
    badge.textContent = record.kind === 'save' ? '进度' : '录像';
    const name = document.createElement('h3');
    name.textContent = record.name;
    titleRow.append(badge, name);
    const meta = document.createElement('p');
    const civ = names.get(record.playerCivId) ?? record.playerCivId;
    const mapName = maps.get(record.mapTemplateId) ?? record.mapTemplateId;
    const dur = document.createElement('span');
    dur.className = 'archive-dur';
    dur.textContent = duration(record.finalTick);
    meta.append(
      `${mapName} · ${civ} · `,
      dur,
      ` · ${timeLabel.format(record.savedAt)}${record.volatile ? ' · 仅当前页面' : ''}`,
    );
    detail.append(titleRow, meta);

    const commands = document.createElement('div');
    commands.className = 'archive-row-actions';
    const open = makeButton(record.kind === 'save' ? '继续存档' : '观看录像', () => {
      const visit = this.visit;
      void this.run(async () => {
        const entry = await this.openEntry(record.id);
        if (!this.root.open || this.visit !== visit) return;
        this.hide();
        this.actions.onOpen(entry);
      });
    });
    open.className = 'archive-primary';
    const del = makeButton('删除', () => {
      if (!window.confirm(`删除「${record.name}」？`)) return;
      void this.run(async () => { await matchArchive.remove(record.id); await this.refresh(); });
    });
    del.className = 'archive-danger';
    commands.append(
      open,
      makeButton('导出 JSON', () => void this.run(async () => download(await this.openEntry(record.id)))),
      del,
    );
    row.append(detail, commands);
    return row;
  }

  private async openEntry(id: string): Promise<ArchiveEntry> {
    const entry = await matchArchive.read(id);
    if (!entry) throw new Error('该档案已不存在。');
    return entry;
  }

  private async run(action: () => Promise<void>, fallback = '档案操作失败。'): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.list.inert = true;
    this.root.setAttribute('aria-busy', 'true');
    try { await action(); }
    catch (error) { this.status.textContent = error instanceof Error ? error.message : fallback; }
    finally {
      this.busy = false;
      this.list.inert = false;
      this.root.removeAttribute('aria-busy');
    }
  }
}
