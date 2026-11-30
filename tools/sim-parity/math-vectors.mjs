// Regenerate the compact signed-varint oracle used directly by cargo test.
import { mkdirSync, writeFileSync } from 'node:fs';
import * as math from '../../packages/math/dist/index.js';
const bytes = [];
function emit(v) {
  const n = BigInt(v);
  let code = n >= 0n ? 2n*n : -2n*n-1n;
  while (code >= 128n) { bytes.push(Number(code & 127n)|128); code >>= 7n; }
  bytes.push(Number(code));
}
function list(xs) {emit(xs.length); for (const x of xs) emit(x);}
const seeds=[0,42,0x80000001,0xffffffff], length=1024;
emit(seeds.length); emit(length);
for (const seed of seeds) {
  emit(seed);
  let state=seed;
  const input=()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state|0;};
  const rng=new math.SeededRng(seed), hasher=new math.StateHasher(), grid=new math.SpatialHashGrid(4000);
  for(let i=0;i<length;i++) {
    const a=input(), b=input(), c=input(), d=input();
    list(rng.getState()); emit(rng.nextUint32()); emit(rng.nextInt(-117,208)); emit(rng.nextInt(17,3)); emit(rng.nextPercent());
    const fork=rng.fork(c); list(fork.getState()); emit(fork.nextUint32()); list(fork.getState());
    fork.setState(rng.getState()); list(fork.getState()); emit(fork.nextUint32());
    const invalid=fork.nextInt(-2147483648,2147483647);
    if(!Number.isNaN(invalid)) throw new Error('TS no longer returns NaN for inclusive span 2^32');
    list(fork.getState());
    emit(math.clampInt(a,-135000,103344));
    emit(math.lerpInt(a,b,c,[d,c%131 || 1,1,-1,0][i%5]));
    const small = a % 260000;
    emit(math.isqrt(small * small + b%100));
    const big=(BigInt(a)<<64n)+BigInt(b)*BigInt(c);
    emit(math.isqrtBigInt(big));
    emit(math.distSqBigInt(a,b,c,d)); emit(math.distMilli(a,b,c,d));
    const norm=math.normalizeMilli(a,b); emit(norm.x); emit(norm.y);
    emit(math.cosDegMilli(c)); emit(math.sinDegMilli(c));
    emit(math.atan2MilliDeg(b,a)); emit(math.tileToMilliCenter(c)); emit(math.milliToTile(d));
    hasher.writeInt(a);emit(hasher.digest()); hasher.writeInt(i%3===0?-1:i%255);emit(hasher.digest());
    hasher.writeByte(b);emit(hasher.digest());hasher.writeString(['','road','黑林隘道','𠮷🏯'][i%4]);emit(hasher.digest());
    const id=i%11===0 ? 1200000+(a%128) : a%128;
    const x=i%23===0 ? (65536*4000 + b%16000) : b%24000, y=c%24000;
    grid.insertOrUpdate(id,x,y); grid.insertOrUpdate(id,x,y); grid.remove(d%128);
    const r=3000+Math.abs(d%2300), result=grid.queryRadius(x,y,r);list(result);
    list(grid.queryRadiusInto(x,y,r,[99999,99999]));
    if(i%47===0) grid.clear();
    list(grid.queryRadius(x,y,0));
  }
}
const dest = new URL('../../crates/empire-sim/tests/fixtures/',import.meta.url);
mkdirSync(dest,{recursive:true});
writeFileSync(new URL('math-vectors.bin',dest),Uint8Array.from(bytes));
console.log(`${seeds.length} seeds, ${length} input rows each, ${bytes.length} bytes`);
