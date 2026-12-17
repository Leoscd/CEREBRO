import { build } from "esbuild";
import { createHash } from "node:crypto";
import { copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

process.chdir(fileURLToPath(new URL(".", import.meta.url)));
const leer = ruta => readFileSync(ruta, "utf8");
const lock = JSON.parse(leer("package-lock.json")).packages;
const paquetes = {};
const avisos = [];
for (const ruta of Object.keys(lock).filter(Boolean).sort()) {
  const {version, license} = lock[ruta];
  const nombre = ruta.split("node_modules/").at(-1);
  const licencia = nombre === "jszip" && license === "(MIT OR GPL-3.0-or-later)" ? "MIT" : license;
  paquetes[ruta] = {version, licencia};
  // Binarios opcionales de esbuild: el mismo aviso MIT que esbuild en todo SO.
  if (nombre.startsWith("@esbuild/")) continue;
  const archivo = readdirSync(ruta).find(n => /^license/i.test(n));
  let texto;
  if (archivo) texto = leer(ruta + "/" + archivo);
  else if (nombre === "isarray") texto = leer(ruta + "/README.md").split("(MIT)").at(-1);
  else if (licencia === "MIT") {
    const {author} = JSON.parse(leer(ruta + "/package.json"));
    if (!author) throw Error(ruta);
    texto = leer("node_modules/three/LICENSE").replace(/^Copyright .+$/m, "Copyright (c) " + author);
  } else throw Error("Falta licencia: " + ruta);
  if (nombre === "jszip") texto = texto.split("GPL version 3")[0];
  if (nombre === "pako") {
    const fuente = leer(ruta + "/lib/zlib/inflate.js");
    texto += "\n" + fuente.match(/\/\/ \(C\)[\s\S]*?source distribution\./)[0];
  }
  avisos.push(nombre + " " + version + " · " + licencia + "\n" + texto.replaceAll("\r\n", "\n").trim());
}

for (const nombre of ["cad", "modelo"]) {
  const dir = "../app/static/bundles/" + nombre;
  mkdirSync(dir, {recursive:true});
  if (readdirSync(dir).length) throw Error("Usá un destino vacío: " + dir);
  const resultado = await build({
    absWorkingDir: process.cwd(), external: ["potree-core"], metafile: true,
    entryPoints: ["entradas/" + nombre + ".js"], outdir: dir,
    bundle: true, minify: true, format: "esm", platform: "browser",
    target: "es2022", legalComments: "linked",
  });
  if (Object.values(resultado.metafile.outputs).some(o => o.imports.length)) throw Error("Import externo");
  if (nombre === "modelo") {
    for (const wasm of ["web-ifc.wasm", "web-ifc-mt.wasm"])
      copyFileSync("node_modules/web-ifc/" + wasm, dir + "/" + wasm);
    copyFileSync("node_modules/@thatopen/fragments/dist/Worker/worker.min.mjs", dir + "/fragments-worker.mjs");
  }
  writeFileSync(dir + "/LICENCIAS.txt", avisos.join("\n\n") + "\n");
  const archivos = {};
  for (const archivo of readdirSync(dir).sort())
    archivos[archivo] = createHash("sha256").update(readFileSync(dir + "/" + archivo)).digest("hex");
  writeFileSync(dir + "/MANIFIESTO.json", JSON.stringify({paquetes, archivos}, null, 2) + "\n");
}


