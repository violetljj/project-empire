import type { ReplayDocument } from '@empire/contracts';
import { saveArchiveEntry } from '../storage/match-archive.js';
import { game, showToast } from './game-state.js';

export function downloadReplay(replay: ReplayDocument): void {
  const blob = new Blob([JSON.stringify(replay, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `empire-replay-seed${replay.seed}-t${replay.finalTick ?? game.latestSnapshot?.tick ?? 0}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export class MatchRecordings {
  private requestId = 0;
  private readonly requests = new Map<number, {
    kind: 'save' | 'replay'; download: boolean; onStatus?: (message: string) => void;
  }>();

  clear(): void { this.requests.clear(); }

  request(kind: 'save' | 'replay', download = false, onStatus?: (message: string) => void): void {
    if (!game.worker || !game.latestSnapshot || (kind === 'save' && game.matchEnded)) {
      showToast('当前无法保存进度', 'warn');
      return;
    }
    const requestId = ++this.requestId;
    this.requests.set(requestId, { kind, download, onStatus });
    onStatus?.('正在保存录像…');
    game.worker.postMessage({ type: 'export_replay', requestId });
  }

  async receive(replay: ReplayDocument, requestId?: number): Promise<void> {
    if (requestId === undefined) {
      downloadReplay(replay);
      showToast('已导出确定性录像 JSON');
      return;
    }
    const request = this.requests.get(requestId);
    if (!request) return;
    this.requests.delete(requestId);
    try {
      const entry = await saveArchiveEntry(replay, request.kind);
      const message = entry.volatile ? '已保存到当前页面。浏览器未允许持久存储。'
        : request.kind === 'save' ? '进度已保存到本地存档' : '录像已保存到本地录像库';
      request.onStatus?.(message);
      showToast(message, entry.volatile ? 'warn' : 'success');
      if (request.download) downloadReplay(replay);
    } catch (error) {
      const message = `保存失败：${error instanceof Error ? error.message : String(error)}`;
      request.onStatus?.(message);
      showToast(message, 'error');
    }
  }
}
