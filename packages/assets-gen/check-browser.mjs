/**
 * node packages/assets-gen/check-browser.mjs
 * Uses local Chrome and Playwright (PLAYWRIGHT_MODULE and CHROME_BIN may override).
 * The harness serves the actual client AssetManager and the built asset catalogue.
 */
import {readFile,access} from 'node:fs/promises';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const packageDir=fileURLToPath(new URL('./',import.meta.url));
const publicDir=path.resolve(packageDir,'../client/public');
const fromClient=createRequire(path.resolve(packageDir,'../client/package.json'));
const fromVite=createRequire(fromClient.resolve('vite/package.json'));
const {build}=fromVite('esbuild');
const playwrightLocation=process.env.PLAYWRIGHT_MODULE??(
  process.platform==='win32'?'E:/codex-tools/node_modules/playwright':'playwright'
);
const {chromium}=createRequire(import.meta.url)(playwrightLocation);
const chrome=process.env.CHROME_BIN??(process.platform==='win32'?
  'C:/Program Files/Google/Chrome/Application/chrome.exe':chromium.executablePath());
await access(chrome);
// Playwright owns and removes its ephemeral profile and artifacts when browser.close() returns.
process.env.TMPDIR=process.env.TEMP=process.env.TMP=packageDir;
const bundle=await build({
  entryPoints:[path.join(packageDir,'qa/browser-scene.mjs')],bundle:true,write:false,format:'esm',
  platform:'browser',logLevel:'silent',
});
const manifest=JSON.parse(await readFile(path.join(publicDir,'assets/manifest.json'),'utf8'));
const metadata={};
for (const entry of manifest.models) {
  const file=await readFile(path.resolve(publicDir,'.'+entry.url));
  const gltf=JSON.parse(file.toString('utf8',20,20+file.readUInt32LE(12)));
  let triangles=0;
  for (const node of gltf.nodes) {
    if (node.mesh===undefined) continue;
    for (const primitive of gltf.meshes[node.mesh].primitives) {
      triangles+=gltf.accessors[primitive.indices??primitive.attributes.POSITION].count/3;
    }
  }
  const images=gltf.images??[];
  metadata[entry.id]={
    triangles, images:images.length,
    embedded:images.filter(image=>image.bufferView!==undefined || image.uri?.startsWith('data:')).length,
  };
}

const server=createServer(async (req,res)=>{
  try {
    const pathname=new URL(req.url,'http://localhost').pathname;
    if (pathname==='/') {
      res.setHeader('Content-Type','text/html;charset=utf-8');
      res.end('<!doctype html><link rel="icon" href="data:,"><script type="module" src="/qa/browser.js"></script>');
    } else if (pathname==='/qa/browser.js') {
      res.setHeader('Content-Type','text/javascript');
      res.end(bundle.outputFiles[0].contents);
    } else if (pathname==='/qa/geometry.json') {
      res.setHeader('Content-Type','application/json');
      res.end(JSON.stringify(metadata));
    } else {
      const file=path.resolve(publicDir,'.'+decodeURIComponent(pathname));
      if (!file.startsWith(path.join(publicDir,'assets')+path.sep)) {
        res.writeHead(404).end();
        return;
      }
      const type={'.glb':'model/gltf-binary','.png':'image/png','.json':'application/json'};
      res.setHeader('Content-Type',type[path.extname(file)]??'application/octet-stream');
      res.end(await readFile(file));
    }
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((resolve,reject)=>server.once('error',reject).listen(0,'127.0.0.1',resolve));
let browser;
try {
  browser=await chromium.launch({executablePath:chrome,headless:true,args:['--enable-unsafe-swiftshader']});
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',message=>{
    if (message.type()==='error' || message.text().includes('[AssetManager] Failed')) errors.push(message.text());
  });
  page.on('response',response=>{if (response.status()>=400) errors.push(response.status()+' '+response.url());});
  const url=new URL('http://127.0.0.1:'+server.address().port);
  for (const id of process.argv.slice(2)) url.searchParams.append('model',id);
  await page.goto(url.href);
  await page.waitForFunction(()=>Boolean(window.assetCheck));
  const result=await page.evaluate(()=>window.assetCheck);
  if (errors.length) throw new Error(errors.join('\n'));
  console.log(JSON.stringify({chrome:browser.version(),...result},null,2));
} finally {
  await browser?.close();
  await new Promise(resolve=>server.close(resolve));
}
