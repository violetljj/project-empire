import { SIM_TPS } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SANDBOX_SCENARIOS } from '@empire/sim';
import {
  AUTOSAVE_ID, QUICKSAVE_ID, exportArchiveFile, matchArchive,
  type ArchiveEntry, type ArchiveKind, type ArchiveSummary,
} from '../storage/match-archive.js';
import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';
import './archive-modal.css';

const timeLabel = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' });

export interface ArchiveSaveContext {
  defaultName: string;
  save: (name: string, id?: string) => Promise<ArchiveSummary | void>;
}

type Filter = 'all' | ArchiveKind;
type EditAction = 'rename' | 'overwrite' | 'delete';
const filterLabels: Record<Filter, string> = { all: '全部', save: '进度存档', replay: '对局录像' };

function duration(ticks: number): string {
  const seconds = Math.floor(ticks / SIM_TPS);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

const badgeLabels = { replay: '录像', auto: '自动', quick: '快存', manual: '进度' };
function slotType(record: ArchiveSummary): keyof typeof badgeLabels {
  if (record.kind === 'replay') return 'replay';
  if (record.id === AUTOSAVE_ID) return 'auto';
  if (record.id === QUICKSAVE_ID) return 'quick';
  return record.kindTag ?? 'manual';
}

function makeButton(label: string, onClick: () => void): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  button.addEventListener('click', onClick);
  return button;
}

async function download(entry: ArchiveEntry): Promise<void> {
  const blob = await exportArchiveFile(entry);
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `empire-${entry.kind}-seed${entry.replay.seed}-t${entry.finalTick}.json${blob.type === 'application/gzip' ? '.gz' : ''}`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export class ArchiveModal {
  private readonly root = campaignDialog('archive-modal', 'archive-title', () => {
    const cancelEdit = this.root.querySelector<HTMLButtonElement>('[data-archive-cancel-edit]');
    if (cancelEdit) cancelEdit.click();
    else this.hide();
  });
  private readonly list: HTMLUListElement;
  private readonly status: HTMLParagraphElement;
  private readonly tools: HTMLDivElement;
  private readonly search: HTMLInputElement;
  private readonly saveBar: HTMLFormElement;
  private readonly saveName: HTMLInputElement;
  private readonly importButton: HTMLButtonElement;
  private readonly filters: HTMLButtonElement[] = [];
  private context?: ArchiveSaveContext;
  private records: ArchiveSummary[] = [];
  private filter: Filter = 'all';
  private busy = false;
  private visit = 0;
  private request = 0;

  constructor(private readonly actions: { registry: ContentRegistry; onOpen: (entry: ArchiveEntry) => void; onChange?: () => void }) {
    this.root.innerHTML = `
      <section class="campaign-book archive-book">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('archives')}</span><h2 id="archive-title">存档与录像</h2></div>
          <button type="button" class="campaign-close" aria-label="关闭存档与录像" data-tip-title="关闭" data-tip-key="Esc">${hudIcon('close')}</button>
        </header>
        <div class="archive-body" role="region" aria-label="对局档案">
          <form class="archive-save" hidden>
            <label for="archive-save-name">保存当前进度</label>
            <input id="archive-save-name" required autocomplete="off" placeholder="存档名称">
            <button type="submit" class="archive-primary">新建存档</button>
          </form>
          <div class="archive-tools">
            <div class="archive-filters" role="group" aria-label="档案分类"></div>
            <input type="search" class="archive-search" aria-label="搜索档案" placeholder="搜索名称、地图或文明">
          </div>
          <p class="archive-status" role="status"></p>
          <ul class="archive-list" aria-label="对局存档与录像"></ul>
        </div>
        <footer class="archive-actions">
          <span class="archive-count" aria-live="polite"></span>
          <button type="button" data-import-replay>导入 JSON</button>
          <input type="file" accept="application/json,application/gzip,.json,.gz,.json.gz" hidden>
        </footer>
      </section>`;
    this.list = this.root.querySelector('.archive-list')!;
    this.status = this.root.querySelector('.archive-status')!;
    this.tools = this.root.querySelector('.archive-tools')!;
    this.search = this.root.querySelector('.archive-search')!;
    this.saveBar = this.root.querySelector('.archive-save')!;
    this.saveName = this.root.querySelector('#archive-save-name')!;
    this.importButton = this.root.querySelector('[data-import-replay]')!;
    this.saveName.pattern = '.*\\S.*';
    this.root.querySelector('.campaign-close')!.addEventListener('click', () => this.hide());
    const group = this.root.querySelector('.archive-filters')!;
    for (const filter of ['all', 'save', 'replay'] as const) {
      const button = makeButton(filterLabels[filter], () => {
        this.filter = filter;
        this.render();
      });
      button.dataset.filter = filter;
      this.filters.push(button);
      group.append(button);
    }
    this.search.addEventListener('input', () => this.render());
    this.saveBar.addEventListener('submit', event => {
      event.preventDefault();
      const context = this.context;
      const name = this.saveName.value.trim();
      if (!context || !name) return;
      void this.change(async () => {
        const entry = await context.save(name);
        return { message: `已保存「${name}」${entry?.volatile ? '（仅当前页面）' : ''}。`, reveal: true, id: entry?.id };
      });
    });
    const fileInput = this.root.querySelector<HTMLInputElement>('input[type=file]')!;
    this.importButton.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', () => {
      const file = fileInput.files?.[0];
      fileInput.value = '';
      if (!file) return;
      void this.change(async () => {
        const record = await matchArchive.importFile(file, file.name.replace(/(?:\.json)?\.gz$|\.json$/i, ''));
        return { message: `已导入「${record.name}」${record.volatile ? '（仅当前页面）' : ''}。`, reveal: true, id: record.id };
      });
    });
  }

  show(context?: ArchiveSaveContext): void {
    if (this.root.open) return;
    const visit = ++this.visit;
    this.context = context;
    this.filter = 'all';
    this.records = [];
    this.search.value = '';
    this.saveBar.hidden = !context;
    this.saveName.value = context?.defaultName ?? '';
    this.render();
    this.status.textContent = '正在读取对局档案…';
    this.root.showModal();
    (context ? this.saveName : this.importButton).focus();
    if (context) this.saveName.select();
    void this.refresh().then(() => {
      if (this.visit === visit && !this.tools.hidden && document.activeElement === this.importButton) this.search.focus();
    }).catch(() => {
      if (this.visit === visit) this.status.textContent = '读取档案失败。';
    });
  }

  hide(): void {
    this.visit++;
    this.context = undefined;
    this.root.close();
  }

  private async refresh(): Promise<void> {
    const visit = this.visit;
    const request = ++this.request;
    const records = await matchArchive.list();
    if (this.visit !== visit || this.request !== request) return;
    this.records = records;
    this.render();
  }

  private render(): void {
    const query = this.search.value.trim().toLocaleLowerCase();
    const rows = this.records.filter(record => {
      if (this.filter !== 'all' && this.filter !== record.kind) return false;
      if (!query) return true;
      const { civilizations, ages } = this.actions.registry;
      const terms = [record.name, this.mapLabel(record.mapTemplateId),
        civilizations.get(record.playerCivId)?.displayName, badgeLabels[slotType(record)],
        record.mapTemplateId, record.playerCivId, record.age && ages.get(record.age)?.displayName];
      return terms.some(term => term?.toLocaleLowerCase().includes(query));
    });
    for (const button of this.filters) {
      button.setAttribute('aria-pressed', String(button.dataset.filter === this.filter));
    }
    this.tools.hidden = this.records.length === 0;
    this.list.replaceChildren(...rows.map(record => this.row(record)));
    this.status.textContent = !this.records.length ? '暂无档案。'
      : !rows.length ? '没有匹配的档案。' : '';
    this.root.querySelector('.archive-count')!.textContent = !this.records.length ? ''
      : (this.filter === 'all' && !query) ? `共 ${rows.length} 条档案` : `显示 ${rows.length} / ${this.records.length} 条`;
  }

  private mapLabel(id: string): string {
    return this.actions.registry.mapTemplates.get(id)?.displayName ?? SANDBOX_SCENARIOS.find(scenario => scenario.id === id)?.name ?? id;
  }

  private row(record: ArchiveSummary): HTMLLIElement {
    const row = document.createElement('li');
    row.dataset.archiveId = record.id;
    const detail = document.createElement('div');
    detail.className = 'archive-record';
    const title = document.createElement('div');
    title.className = 'archive-title-row';
    const badge = document.createElement('span');
    badge.className = `archive-badge is-${record.kind}`;
    const slot = slotType(record);
    badge.textContent = badgeLabels[slot];
    const name = document.createElement('h3');
    name.textContent = record.name;
    title.append(badge, name);
    const meta = document.createElement('p');
    const { civilizations, ages } = this.actions.registry;
    const labels = [this.mapLabel(record.mapTemplateId),
      civilizations.get(record.playerCivId)?.displayName ?? record.playerCivId];
    if (record.age) labels.push(ages.get(record.age)?.displayName ?? record.age);
    if (record.population !== undefined) labels.push(`人口 ${record.population}${record.populationCap !== undefined ? '/' + record.populationCap : ''}`);
    if (record.playerCount !== undefined) labels.push(`${record.playerCount} 人局`);
    meta.textContent = labels.join('  ·  ');
    const timing = document.createElement('p');
    timing.className = 'archive-timing';
    const dur = document.createElement('span');
    dur.textContent = duration(record.finalTick);
    const date = document.createElement('time');
    date.textContent = timeLabel.format(record.savedAt);
    timing.append(dur, date);
    if (record.volatile) timing.append('仅当前页面');
    detail.append(title, meta, timing);

    const commands = document.createElement('div');
    commands.className = 'archive-row-actions';
    const open = (kind: ArchiveKind) => {
      const visit = this.visit;
      void this.run(async () => {
        const entry = await this.openEntry(record.id);
        if (visit !== this.visit) return;
        this.hide();
        this.actions.onOpen({ ...entry, kind });
      });
    };
    const play = makeButton('继续存档', () => open('save'));
    const watch = makeButton('观看录像', () => open('replay'));
    const [primary, alternate] = record.kind === 'save' ? [play, watch] : [watch, play];
    primary.className = 'archive-primary';
    const manage = document.createElement('details');
    manage.className = 'archive-manage';
    const summary = document.createElement('summary');
    summary.setAttribute('aria-label', `管理档案 ${record.name}`);
    summary.innerHTML = `${hudIcon('gearBar')}<span>管理</span>`;
    const management = document.createElement('div');
    management.className = 'archive-management';
    management.append(alternate);
    manage.append(summary, management);
    commands.append(primary, manage);
    const addEditor = (action: EditAction, label: string) => {
      const trigger = makeButton(label, () => this.edit(row, commands, trigger, record, action));
      if (action === 'delete') trigger.className = 'archive-danger';
      management.append(trigger);
    };
    if (slot === 'manual') {
      if (this.context) addEditor('overwrite', '覆盖保存');
      addEditor('rename', '重命名');
    }
    management.append(makeButton('导出 JSON', () => void this.run(async () => download(await this.openEntry(record.id)))));
    addEditor('delete', '删除');
    row.append(detail, commands);
    return row;
  }

  private edit(row: HTMLLIElement, commands: HTMLElement, trigger: HTMLButtonElement, record: ArchiveSummary, action: EditAction): void {
    const form = document.createElement('form');
    form.className = 'archive-editor';
    const message = document.createElement('label');
    message.textContent = action === 'rename' ? '新名称' : action === 'overwrite'
      ? `用当前进度覆盖「${record.name}」？` : `删除「${record.name}」？`;
    const input = document.createElement('input');
    if (action === 'rename') {
      input.required = true;
      input.pattern = '.*\\S.*';
      input.value = record.name;
      message.append(input);
    }
    const confirm = document.createElement('button');
    confirm.type = 'submit';
    confirm.className = 'archive-primary';
    confirm.textContent = action === 'rename' ? '确认改名' : action === 'overwrite' ? '确认覆盖' : '确认删除';
    const cancel = makeButton('取消', () => {
      form.remove();
      commands.hidden = false;
      trigger.focus();
    });
    cancel.dataset.archiveCancelEdit = '';
    form.append(message, confirm, cancel);
    commands.hidden = true;
    row.append(form);
    if (action === 'rename') { input.focus(); input.select(); }
    else cancel.focus();
    form.addEventListener('keydown', event => {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      cancel.click();
    });
    form.addEventListener('submit', event => {
      event.preventDefault();
      const context = this.context;
      const name = input.value.trim();
      void this.change(async () => {
        if (action === 'rename') {
          await matchArchive.rename(record.id, name);
          return { message: `已改名为「${name}」。`, id: record.id };
        }
        if (action === 'overwrite') {
          if (!context) throw new Error('当前战局无法覆盖存档。');
          const entry = await context.save(record.name, record.id);
          return { message: `已覆盖「${record.name}」${entry?.volatile ? '（仅当前页面）' : ''}。`, id: record.id };
        }
        await matchArchive.remove(record.id);
        return { message: '档案已删除。' };
      });
    });
  }

  private async openEntry(id: string): Promise<ArchiveEntry> {
    const entry = await matchArchive.read(id);
    if (!entry) throw new Error('该档案已不存在。');
    return entry;
  }

  private change(action: () => Promise<{ message: string; reveal?: boolean; id?: string }>): Promise<void> {
    const visit = this.visit;
    return this.run(async () => {
      const result = await action();
      this.actions.onChange?.();
      if (this.visit !== visit) return;
      if (result.reveal) { this.filter = 'all'; this.search.value = ''; }
      await this.refresh();
      if (this.visit !== visit) return;
      this.status.textContent = result.message;
      const row = Array.from(this.list.children).find(element => (element as HTMLElement).dataset.archiveId === result.id);
      (row?.querySelector<HTMLElement>('button') ?? (this.tools.hidden ? this.importButton : this.search)).focus();
    });
  }

  private async run(action: () => Promise<void>): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    const visit = this.visit;
    this.root.setAttribute('aria-busy', 'true');
    try { await action(); }
    catch (error) {
      if (this.visit === visit) this.status.textContent = error instanceof SyntaxError ? '无法导入，请选择有效的帝国档案 JSON。'
        : error instanceof Error ? error.message : '档案操作失败。';
    } finally {
      this.busy = false;
      this.root.removeAttribute('aria-busy');
    }
  }
}
