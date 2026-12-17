import { IfcImporter } from "@thatopen/fragments";
import { readFile, writeFile } from "node:fs/promises";
import { dirname, sep } from "node:path";
import { fileURLToPath } from "node:url";

const [origen, destino] = process.argv.slice(2);
const conversor = new IfcImporter();
const wasm = fileURLToPath(import.meta.resolve("web-ifc/web-ifc-node.wasm"));
conversor.wasm = { path: dirname(wasm) + sep, absolute: true };
const fragmento = await conversor.process({ bytes: await readFile(origen), id: "modelo" });
await writeFile(destino, fragmento);
