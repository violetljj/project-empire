import { build } from 'esbuild';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { repo, history } from './blackwood-source.mjs';

// Keep the repository's Chromium launch, clean profile and diagnostic subscriptions.
// Expose CDP capture parameters so the 1913x1005 game frame can be read as four small lossless tiles.
const generated=join(history,'benchmark-browser.mjs');
await build({entryPoints:[join(repo,'tools/qa-visual/browser.mjs')],bundle:true,platform:'node',format:'esm',
  outfile:generated,plugins:[{name:'capture-options',setup(b) {
    b.onLoad({filter:/[\\/]qa-visual[\\/]cdp\.mjs$/},async arg=>{
      const code=await readFile(arg.path,'utf8'),needle='    async screenshot(path) {';
      if(code.split(needle).length!==2)throw Error('Missing CDP screenshot hook.');
      return {contents:code.replace(needle,`    async capture(options) {
        const {data}=await send('Page.captureScreenshot',options);
        return Buffer.from(data,'base64');
      },
`+needle),loader:'js'};
    });
  }}]});
export const { launchBrowser }=await import(pathToFileURL(generated));
