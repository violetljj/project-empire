import { execFile } from 'node:child_process';
import { createRequire } from 'node:module';
import { access, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, posix, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import { build } from 'esbuild';
import { blob, digest, history, repo, revision, sources } from '../../bench/blackwood-source.mjs';

const {values} = parseArgs({options: {
  map: {type:'string',default:join(history,'map.json')},
  output: {type:'string',default:join(history,'terrain')},
  size: {type:'string',default:'4096'},
}});
const size = Number(values.size);
if (!Number.isInteger(size) || size < 256 || size > 8192) throw Error('--size must be 256–8192');
const output = resolve(values.output);
const src = fileURLToPath(new URL('bake.mjs',import.meta.url));
const textures = ['grass','meadow_flowers','dirt_path','cliff_rock','shallow_sand','snow'];
const files = sources(['packages/contracts/src','packages/client/src/render','packages/client/src/assets/model-nodes.ts']);
const client = createRequire(join(repo,'packages/client/package.json'));
const contracts = createRequire(join(repo,'packages/contracts/package.json'));
const three = join(dirname(client.resolve('three')),'three.module.js');
const built = await build({entryPoints:[src],write:false,format:'iife',bundle:true,minify:true,
  plugins:[{name:'original-terrain',setup(b) {
    const pinned = path => ({path,namespace:'historical-terrain'});
    b.onResolve({filter:/^@pinned-terrain$/},()=>pinned('packages/client/src/render/terrain-builder.ts'));
    b.onResolve({filter:/^@empire\/contracts$/},()=>pinned('packages/contracts/src/index.ts'));
    b.onResolve({filter:/^three$/},()=>({path:three}));
    b.onResolve({filter:/^zod$/},()=>({path:contracts.resolve('zod')}));
    b.onResolve({filter:/^\./,namespace:'historical-terrain'},arg=>
      pinned(posix.join(posix.dirname(arg.importer),arg.path.replace(/\.js$/,'.ts'))));
    b.onLoad({filter:/.*/,namespace:'historical-terrain'},arg=>{
      if (!files.has(arg.path)) throw Error('Missing historical module '+arg.path);
      return {contents:files.get(arg.path),loader:'ts'};
    });
  }}]});
const mapBytes = await readFile(values.map);
const map = JSON.parse(mapBytes);
if (map.templateId !== 'blackwood_pass' || !map.playerStarts?.length || !map.placements?.length)
  throw Error('Expected a complete Blackwood map, including starting halls and woodland placements');
const images = textures.map(name => ({ name, bytes:blob('packages/client/public/assets/textures/'+name+'.png') }));
const safeScript = text => text.replace(/<\/script/gi,'<\\/script');
const html = '<!doctype html><meta charset="utf-8"><body data-resolution="'+size+'">'
  +images.map(({name,bytes})=>'<img hidden id="'+name+'" src="data:image/png;base64,'+bytes.toString('base64')+'">').join('')
  +'<script type="application/json" id="map">'+safeScript(JSON.stringify(map))+'</script><script>'
  +safeScript(built.outputFiles[0].text)+'</script></body>';
const candidates = [process.env.QA_BROWSER_PATH,
  process.env.ProgramFiles && join(process.env.ProgramFiles,'Google/Chrome/Application/chrome.exe'),
  process.env['ProgramFiles(x86)'] && join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe'),
  '/usr/bin/chromium','/usr/bin/google-chrome'].filter(Boolean);
let browser;
for (const path of candidates) { try { await access(path); browser=path; break; } catch {} }
if (!browser) throw Error('Set QA_BROWSER_PATH to Chrome or Edge');
const temp = await mkdtemp(join(tmpdir(),'empire-native-material-'));
async function cleanProfile() {
  if (process.platform !== 'win32') {
    await rm(temp,{recursive:true,maxRetries:8,retryDelay:150});
    return;
  }
  const cleanup = `
    $ErrorActionPreference = 'Stop'
    $path = [IO.Path]::GetFullPath($env:EMPIRE_BAKE_TEMP)
    $parent = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\\')
    if ((Split-Path -Parent $path) -ne $parent -or (Split-Path -Leaf $path) -notmatch '^empire-native-material-[a-zA-Z0-9]+$') {
      throw 'Unexpected material bake directory'
    }
    $folder = Get-Item -LiteralPath $path
    if (($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-ChildItem -LiteralPath $path -Recurse -Attributes ReparsePoint)) { throw 'Unexpected link in material bake directory' }
    for ($i=0; $i -lt 8; $i++) {
      try { Remove-Item -LiteralPath $path -Recurse; break } catch { if ($i -eq 7) { throw }; Start-Sleep -Milliseconds 200 }
    }
    if (Test-Path -LiteralPath $path) { throw 'Material bake directory still exists' }
  `;
  await promisify(execFile)('powershell.exe',['-NoProfile','-NoLogo','-NonInteractive','-Command',cleanup],
    {windowsHide:true,env:{...process.env,EMPIRE_BAKE_TEMP:temp}});
}
try {
  const page = join(temp,'bake.html');
  await writeFile(page,html);
  const { stdout } = await promisify(execFile)(browser,[
    '--headless=new','--no-first-run','--disable-background-networking','--disable-extensions',
    '--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-default-browser-check',
    '--user-data-dir='+join(temp,'profile'),'--dump-dom',pathToFileURL(page).href,
  ],{timeout:180000,maxBuffer:240*1024*1024,windowsHide:true});
  const match = stdout.match(/<pre id="payload">([^<]+)<\/pre>/);
  if (!match) throw Error((stdout.match(/<pre id="failure">([^<]+)/)?.[1] ?? 'No material returned by Chromium').slice(0,3000));
  const {terrain, image, driver} = JSON.parse(match[1]);
  const albedo = Buffer.from(image,'base64');
  const metadata = {revision, mapSha256:digest(mapBytes), albedoSha256:digest(albedo),
    textures:Object.fromEntries(images.map(({name,bytes})=>[name,digest(bytes)])), driver,
    resolution:size, vertices:terrain.positions.length/3, triangles:terrain.indices.length/3,
    purpose:'Unlit historical ground pigment and terrain mesh. Lighting, shadows, fog, props, water and postprocessing are separate passes.'};
  await mkdir(output,{recursive:true});
  await writeFile(join(output,terrain.base_texture),albedo);
  await writeFile(join(output,'terrain.json'),JSON.stringify(terrain));
  await writeFile(join(output,'provenance.json'),JSON.stringify(metadata,null,2)+'\n');
  console.log(JSON.stringify(metadata));
} finally {
  await cleanProfile();
}
