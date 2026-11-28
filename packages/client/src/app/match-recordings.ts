import type { ReplayDocument } from '@empire/contracts';
import { saveArchiveEntry } from '../storage/match-archive.js';
import { game, showToast } from './game-state.js';

export function downloadReplay(replay: ReplayDocument, diagnosticName?: string): void {
  const blob = new Blob([JSON.stringify(replay, null, diagnosticName ? undefined : 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = diagnosticName ?? `empire-replay-seed${replay.seed}-t${replay.finalTick ?? game.latestSnapshot?.tick ?? 0}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export class MatchRecordings {
  private requestId = 0;
  private readonly requests = new Map<number, {
    resolve: (replay: ReplayDocument) => void; reject: (error: Error) => void;
  }>();

  clear(): void {
    for (const request of this.requests.values()) request.reject(new Error('战局已切换。'));
    this.requests.clear();
  }

  capture(): Promise<ReplayDocument> {
    const worker = game.worker;
    if (!worker || !game.latestSnapshot) return Promise.reject(new Error('战局尚未就绪。'));
    return new Promise((resolve, reject) => {
      const requestId = ++this.requestId;
      this.requests.set(requestId, { resolve, reject });
      try { worker.postMessage({ type: 'export_replay', requestId }); }
      catch (error) { this.requests.delete(requestId); reject(error); }
    });
  }

  receive(replay: ReplayDocument, requestId?: number): void {
    // The relay encodes the divergence tick as a negative export request.
    if (requestId !== undefined && requestId < 0) {
      downloadReplay(replay, `desync-tick-${-requestId - 1}.json`);
      return;
    }
    if (requestId === undefined) {
      downloadReplay(replay);
      showToast('已导出确定性录像 JSON');
      return;
    }
    this.requests.get(requestId)?.resolve(replay);
    this.requests.delete(requestId);
  }

  async saveReplay(download: boolean, onStatus: (message: string) => void): Promise<void> {
    onStatus('正在保存录像…');
    try {
      const replay = await this.capture();
      const entry = await saveArchiveEntry(replay, 'replay');
      const message = entry.volatile ? '录像已保存到当前页面。浏览器未允许持久存储。' : '录像已保存到本地录像库';
      onStatus(message);
      showToast(message, entry.volatile ? 'warn' : 'success');
      if (download) downloadReplay(replay);
    } catch (error) {
      const message = `保存失败：${error instanceof Error ? error.message : String(error)}`;
      onStatus(message);
      showToast(message, 'error');
    }
  }
}
