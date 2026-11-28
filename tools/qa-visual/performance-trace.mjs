import { open } from 'node:fs/promises';

// Browser-wide capture includes the simulation worker, GPU process and compositor.
// The compressed trace is directly importable in Chrome's Performance panel.
export async function startPerformanceTrace(cdp) {
  await cdp.send('Tracing.start', {
    categories: '-*,toplevel,blink.user_timing,devtools.timeline,v8,loading,gpu,cc,' +
      'disabled-by-default-devtools.timeline,disabled-by-default-v8.cpu_profiler',
    transferMode: 'ReturnAsStream', streamFormat: 'json', streamCompression: 'gzip',
  });
  return async path => {
    let listener, timer;
    const stream = new Promise((resolve, reject) => {
      listener = (method, event) => {
        if (method === 'Tracing.tracingComplete') resolve(event.stream);
      };
      cdp.events.on('browser', listener);
      timer = setTimeout(() => reject(new Error('Chrome trace flush timed out')), 30000);
    });
    let handle, file;
    try {
      [, handle] = await Promise.all([cdp.send('Tracing.end'), stream]);
      if (!handle) throw new Error('Chrome returned no trace stream');
      file = await open(path, 'w');
      for (;;) {
        const { data, base64Encoded, eof } = await cdp.send('IO.read', { handle, size: 1024 * 1024 });
        if (data) await file.writeFile(Buffer.from(data, base64Encoded ? 'base64' : 'utf8'));
        if (eof) break;
      }
    } finally {
      clearTimeout(timer);
      cdp.events.off('browser', listener);
      try { await file?.close(); }
      finally { if (handle) await cdp.send('IO.close', { handle }); }
    }
  };
}
