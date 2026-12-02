import { execFile } from 'node:child_process';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve, join } from 'node:path';
import { promisify } from 'node:util';
import { optionalRead, publish, sha } from './files.js';
import { repo } from './paths.js';

interface Download {
  url: string;
  sha256: string;
}

const directXTex: Download = {
  url: 'https://github.com/microsoft/DirectXTex/releases/download/may2026/texconv.exe',
  sha256: 'dcfdec10244e02cf5037fba089c55fb7e1326b1c8181742d77d15fa5cb5eef06',
};
const khronos: Download = {
  url: 'https://github.com/KhronosGroup/KTX-Software/releases/download/v4.4.2/KTX-Software-4.4.2-Web-libktx.zip',
  sha256: '1d4598a290ccb654d6a33c074c4ca96f0c5ccef99e042323eaa4d1230d4de63d',
};
const scriptSha = '96422b4d0d0de173b9796711379b1525585aa03f8f662ad7794f2dd088da32c7';
const wasmSha = '839d8f70377b03e41a73f18ffc3839f87418079792cef4d82aae824a8241c7f0';

const sdkCache = resolve(repo, '.cache/desktop-texture-tools');
const execFileAsync = promisify(execFile);
const require = createRequire(import.meta.url);

export async function runTool(program: string, args: string[]) {
  try {
    await execFileAsync(program, args, { windowsHide: true, maxBuffer: 3 * 1024 ** 2 });
  } catch (error) {
    const failure = error as NodeJS.ErrnoException & { stderr?: string; stdout?: string };
    throw new Error(`${program} failed: ${failure.stderr?.trim() || failure.stdout?.trim() || failure.message}`);
  }
}

async function fetchPinned({ url, sha256 }: Download): Promise<Buffer> {
  const response = await fetch(url, { signal: AbortSignal.timeout(45_000) });
  if (!response.ok) throw new Error(`HTTP ${response.status} while downloading ${url}`);
  const bytes = Buffer.from(await response.arrayBuffer());
  if (sha(bytes) !== sha256) throw new Error(`SHA-256 mismatch for ${url}`);
  return bytes;
}

async function verifiedFile(path: string, digest: string): Promise<Buffer | undefined> {
  const bytes = await optionalRead(path);
  return bytes && sha(bytes) === digest ? bytes : undefined;
}

async function texconvPath(): Promise<string> {
  if (process.env.EMPIRE_TEXCONV) return resolve(process.env.EMPIRE_TEXCONV);
  const path = join(sdkCache, 'texconv.exe');
  if (!await verifiedFile(path, directXTex.sha256)) await publish(path, await fetchPinned(directXTex));
  return path;
}

// The pinned Khronos SDK exposes these Emscripten bindings, including native BC7 formats.
interface CreateInfo {
  vkFormat: object;
  baseWidth: number;
  baseHeight: number;
  baseDepth: number;
  numDimensions: number;
  numLevels: number;
  numLayers: number;
  numFaces: number;
  delete(): void;
}

interface KtxError {
  value?: number;
}

interface KtxTexture {
  setImageFromMemory(level: number, layer: number, face: number, imageData: Uint8Array): KtxError;
  deflateZstd(level: number): KtxError;
  writeToMemory(): Uint8Array;
  delete(): void;
}

export interface LibKtx {
  textureCreateInfo: new () => CreateInfo;
  texture: new (info: CreateInfo, storage: object) => KtxTexture;
  VkFormat: { BC7_UNORM_BLOCK: object; BC7_SRGB_BLOCK: object; R8G8B8A8_SRGB: object };
  TextureCreateStorageEnum: { ALLOC_STORAGE: object };
  error_code: { SUCCESS: KtxError };
}

async function libKtx(): Promise<LibKtx> {
  const script = join(sdkCache, 'libktx.cjs');
  const wasm = join(sdkCache, 'libktx.wasm');
  let [scriptData, wasmData] = await Promise.all([verifiedFile(script, scriptSha), verifiedFile(wasm, wasmSha)]);
  if (!scriptData || !wasmData) {
    await mkdir(sdkCache, { recursive: true });
    const scratch = await mkdtemp(join(sdkCache, '.unpack-'));
    try {
      const archive = join(scratch, 'libktx.zip');
      await writeFile(archive, await fetchPinned(khronos));
      await runTool('tar.exe', ['-xf', archive, '-C', scratch, 'libktx.js', 'libktx.wasm']);
      [scriptData, wasmData] = await Promise.all([
        verifiedFile(join(scratch, 'libktx.js'), scriptSha), verifiedFile(join(scratch, 'libktx.wasm'), wasmSha),
      ]);
      if (!scriptData || !wasmData) throw new Error('The Khronos SDK contents do not match the expected checksums');
      await Promise.all([publish(script, scriptData), publish(wasm, wasmData)]);
    } finally {
      await rm(scratch, { recursive: true });
    }
  }
  const createKtx = require(script) as (options: { wasmBinary: Uint8Array }) => Promise<LibKtx>;
  return createKtx({ wasmBinary: wasmData });
}

let ready: Promise<readonly [string, LibKtx]> | undefined;

export function textureTools() {
  ready ??= Promise.all([texconvPath(), libKtx()]).catch((error: unknown) => {
    const reason = error instanceof Error ? error.message : String(error);
    throw new Error(`Texture encoder setup failed: ${reason}. Run the first encode with the checkout online.`,
      { cause: error });
  });
  return ready;
}
