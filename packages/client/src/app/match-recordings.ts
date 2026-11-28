import type { ReplayDocument } from '@empire/contracts';
import { saveArchiveEntry } from '../storage/match-archive.js';
import { replayFile } from '../storage/replay-codec.js';
import { game, showToast } from './game-state.js';

function downloadFile(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function downloadReplay(replay: ReplayDocument, diagnosticName?: string): Promise<void> {
  const blob = await replayFile(replay, !!diagnosticName);
  const extension = blob.type === 'application/gzip' ? '.json.gz' : '.json';
  downloadFile(blob, diagnosticName ?? `empire-replay-seed${replay.seed}-t${replay.finalTick ?? game.latestSnapshot?.tick ?? 0}${extension}`);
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

  receiveFile(file: Blob, replayName: string, requestId?: number): void {
    downloadFile(file, replayName);
    if (requestId === undefined) showToast('已导出确定性录像');
  }

  receive(replay: ReplayDocument, requestId?: number): void {
    // The relay encodes the divergence tick as a negative export request.
    if (requestId === undefined || requestId < 0) {
      const diagnostic = requestId === undefined ? undefined : `desync-tick-${-requestId - 1}.json`;
      void downloadReplay(replay, diagnostic).then(() => showToast('已导出确定性录像'),
        () => showToast('导出录像失败，请重试。', 'error'));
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
      if (download) await downloadReplay(entry.replay);
    } catch (error) {
      const message = `保存失败：${error instanceof Error ? error.message : String(error)}`;
      onStatus(message);
      showToast(message, 'error');
    }
  }
}
