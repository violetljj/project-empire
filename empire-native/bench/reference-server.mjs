import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join } from 'node:path';
import { blob, git, history, repo, revision } from './blackwood-source.mjs';

const mime = { '.html':'text/html;charset=utf-8','.js':'text/javascript','.css':'text/css','.json':'application/json',
  '.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml','.glb':'model/gltf-binary',
  '.mp3':'audio/mpeg','.ogg':'audio/ogg','.woff2':'font/woff2','.wasm':'application/wasm' };

export async function serveReference(site, includeGameAssets) {
  const objects = new Map(), cache = new Map(), failures = [];
  if (includeGameAssets) for (const line of git(['ls-tree','-r',revision,'packages/client/public']).toString().trim().split('\n')) {
    const match = /^\d+ blob ([a-f0-9]+)\tpackages\/client\/public\/(.+)$/.exec(line);
    if (match) objects.set(match[2],match[1]);
  }
  async function getAsset(name) {
    const oid=objects.get(name);
    if (!oid) return;
    if (cache.has(oid)) return cache.get(oid);
    // Use working files only when their Git blob hash exactly matches the audited revision.
    let bytes=await readFile(join(repo,'packages/client/public',name)).catch(()=>null);
    if (!bytes || createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex')!==oid) {
      bytes=blob('packages/client/public/'+name);
    }
    cache.set(oid,bytes);
    return bytes;
  }
  const server=createServer(async (req,res)=>{
    try {
      const url=new URL(req.url,'http://localhost'), name=url.pathname==='/'?'index.html':decodeURIComponent(url.pathname.slice(1));
      if (name.includes('..') || name.includes('\\')) {res.writeHead(400).end();return;}
      let data=await readFile(join(site,name)).catch(()=>null);
      if (!data && includeGameAssets) data=await getAsset(name);
      if (!data && !includeGameAssets) data=await readFile(join(history,name)).catch(()=>null);
      if (!data) {failures.push(name);res.writeHead(404).end();return;}
      res.writeHead(200,{'Content-Type':mime[extname(name)]??'application/octet-stream','Content-Length':data.length}).end(data);
    } catch(error) { failures.push(String(error));res.writeHead(500).end(); }
  });
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
  return {url:'http://127.0.0.1:'+server.address().port, failures, close:()=>new Promise(resolve=>server.close(resolve))};
}
