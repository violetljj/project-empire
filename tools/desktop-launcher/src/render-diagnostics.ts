import { writeFile } from 'node:fs/promises';
import path from 'node:path';

// Read only renderer health and match progress. The inherited pipe is never exposed on a port.
function readRenderStatus(origin: string) {
  if (location.origin !== origin) return null;
  const canvas = document.querySelector<HTMLCanvasElement>('#game-canvas');
  const frameAt = canvas?.dataset.renderAt;
  return {
    visibility: document.visibilityState,
    matchClock: document.querySelector('#match-clock')?.textContent?.trim(),
    state: canvas?.dataset.renderState ?? 'starting',
    lastFrameAgeMs: frameAt === undefined ? null : Math.max(0, Math.round(performance.now() - Number(frameAt))),
    viewport: [innerWidth, innerHeight, devicePixelRatio],
    drawingSize: canvas ? [canvas.width, canvas.height] : null,
    contextLostAt: canvas?.dataset.contextLostAt,
    contextRestoredAt: canvas?.dataset.contextRestoredAt,
    frameFault: canvas?.dataset.renderFault,
    postFxFault: canvas?.dataset.postFxFault,
    performance: document.querySelector('#fps-badge')?.textContent?.trim().replace(/\s+/g, ' '),
  };
}

interface Reply {
  id?: number;
  result?: {
    sessionId?: string;
    result?: { value?: ReturnType<typeof readRenderStatus> };
  };
}

export function renderDiagnostics(profile: string, origin: string, send: (command: object) => void) {
  const file = path.join(profile, 'render-diagnostics.json');
  let timer: NodeJS.Timeout | undefined;
  let active = true;
  let pendingSince: number | undefined;
  let writing = false;
  let reportedIoError = false;
  const record = async (sample: ReturnType<typeof readRenderStatus> | { state: string }) => {
    if (!sample || writing) return;
    writing = true;
    try {
      await writeFile(file, JSON.stringify({ sampledAt: new Date().toISOString(), launcherPid: process.pid, ...sample }, null, 2) + '\n');
    } catch (error) {
      if (!reportedIoError) {
        reportedIoError = true;
        console.warn('无法写入桌面渲染诊断。', error);
      }
    } finally { writing = false; }
  };
  void record({ state: 'starting' });
  return {
    attach(targetId: string) {
      send({ id: 3, method: 'Target.attachToTarget', params: { targetId, flatten: true } });
    },
    onReply(reply: Reply) {
      if (!active) return;
      if (reply.id === 3 && reply.result?.sessionId) {
        const sessionId = reply.result.sessionId;
        const expression = `(${readRenderStatus.toString()})(${JSON.stringify(origin)})`;
        const poll = () => {
          if (pendingSince !== undefined) {
            if (Date.now() - pendingSince >= 4000) void record({ state: 'no-page-response' });
            return;
          }
          pendingSince = Date.now();
          send({ id: 4, sessionId, method: 'Runtime.evaluate', params: { expression, returnByValue: true } });
        };
        timer = setInterval(poll, 2000);
        timer.unref();
        poll();
      } else if (reply.id === 4) {
        pendingSince = undefined;
        const sample = reply.result?.result?.value;
        void record(sample ?? { state: 'no-render-sample' });
      }
    },
    stop() {
      active = false;
      clearInterval(timer);
    },
  };
}
