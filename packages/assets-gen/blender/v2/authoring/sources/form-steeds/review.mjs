/** CORS-free offline review: a reload releases the previous atlas and WebGL context.
 * Run after publish.mjs; no model or animation sampling takes place here.
 */
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";

const here = path.dirname(fileURLToPath(import.meta.url));
const pkg = path.resolve(here,"../../../../..");
const base = path.resolve(here,"../../desktop");
const modules = path.resolve(pkg,"../client/node_modules");
const require = createRequire(import.meta.url);
const { build } = createRequire(require.resolve("tsx"))("esbuild");
const root = path.resolve(process.env.EMPIRE_ATELIER || "F:/Atelier", "Steeds");
const tools = ["three"];
await build({
  entryPoints:[path.join(here,"review.js")], format:"iife", bundle:true,
  minify:true, outfile:path.join(root,"Review.js"),nodePaths:[modules],legalComments:"inline",
  footer:{js:"/*\n"+tools.map(lib=>fs.readFileSync(path.join(modules,lib,"LICENSE"),"utf8")).join("\n")+"\n*/"},
});
for(const code of process.argv.slice(2)) {
 const {source,id}=JSON.parse(fs.readFileSync("tmp/steeds50/"+code+".json"));
 const glb = fs.readFileSync(path.join(base,id+".glb"));
 const file = name=>fs.readFileSync(path.join(base,"vat",id,name));
 const meta=JSON.parse(file("vat.json"));
 if(source!==meta.sourceSha256 || source!==createHash("sha256").update(glb).digest("hex"))
     throw new Error("Review copy requires the verified version");
 const out=path.join(root,code+"Motion.js");
 fs.writeFileSync(out,"window.rider("+JSON.stringify(meta));
 for(const buf of [glb,file("positions.png"),file("normals.png")])fs.appendFileSync(out,',"'+buf.toString("base64")+'"');
 fs.appendFileSync(out,");\n");
 console.log(code,source);
}
fs.copyFileSync(path.join(here,'Review.html'),path.join(root,'Index.html'));
