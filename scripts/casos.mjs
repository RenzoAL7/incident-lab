// Junta cada carpeta de cases/ en un JSON para la página. Sin la solución: esa es solo para las pruebas.
import { mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { pathToFileURL } from "node:url";

const CAMPOS = ["role", "title", "level", "minutes", "clock", "alert", "summary", "goal", "metric", "hints", "explanation"];

export function leerCaso(id, raiz = "cases") {
  const carpeta = join(raiz, id);
  const caso = { id, ...JSON.parse(readFileSync(join(carpeta, "case.json"), "utf8")) };
  const faltan = CAMPOS.filter((c) => !caso[c]);
  if (faltan.length) throw new Error(`${id}/case.json: falta ${faltan.join(", ")}`);
  if (!caso.metric.start) throw new Error(`${id}/case.json: falta metric.start`);
  if (caso.hints.length !== 3) throw new Error(`${id}/case.json: deben ser 3 pistas: dónde mirar, qué comparar y la solución`);
  for (const s of ["setup", "probe", "check"]) caso[s] = readFileSync(join(carpeta, `${s}.sh`), "utf8");
  const files = join(carpeta, "files");
  caso.files = readdirSync(files, { recursive: true })
    .map((r) => join(files, r)).filter((r) => statSync(r).isFile()).sort()
    .map((r) => ({ path: "/" + relative(files, r), data: readFileSync(r).toString("base64") }));
  return caso;
}

export const listarCasos = (raiz = "cases") =>
  readdirSync(raiz, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort();

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const salida = "site/cases";
  rmSync(salida, { recursive: true, force: true });
  mkdirSync(salida, { recursive: true });
  const casos = listarCasos().map((id) => leerCaso(id));
  // setup y files no viajan: ya están aplicados en la foto de la máquina.
  for (const { setup, files, ...c } of casos) writeFileSync(join(salida, `${c.id}.json`), JSON.stringify(c));
  const indice = casos.map(({ id, role, title, level, minutes, summary, metric }) => ({ id, role, title, level, minutes, summary, metric }))
    .sort((a, b) => a.minutes - b.minutes || a.role.localeCompare(b.role)); // de lo más corto a lo más largo
  writeFileSync(join(salida, "index.json"), JSON.stringify(indice));
  console.log(`${casos.length} casos`);
}
