// Juega cada caso en una máquina real: debe empezar roto y quedar arreglado con su solución.
// Uso: node tests/cases.mjs <carpeta de la máquina> <caso>
import { readFileSync } from "node:fs";
import { Maquina } from "../machine/maquina.mjs";
import { leerCaso } from "../scripts/casos.mjs";

const [carpeta, id] = process.argv.slice(2);
const caso = leerCaso(id);
const cronometro = async (tarea) => { const t = performance.now(); return [await tarea(), ((performance.now() - t) / 1000).toFixed(1)]; };
const exigir = (condicion, mensaje) => { if (!condicion) { console.log(`FALLA  ${id}: ${mensaje}`); process.exit(1); } };

const [m, restaurar] = await cronometro(() => Maquina.restaurar(`${carpeta}/estados/${id}.bin.zst`, carpeta));
await m.pedir({ tipo: "sonda", script: caso.probe, cada: 1 });
await m.hasta(() => m.sondas.length, 40, "la sonda no respondió");
exigir(!m.sondas[0].ok, "la sonda dice que está sano antes de arreglarlo");
exigir(m.sondas[0].value === caso.metric.start, `la portada anuncia ${caso.metric.start}, pero el servidor mide ${m.sondas[0].value}`);

const antes = await m.ejecutar(caso.check);
exigir(antes.codigo !== 0, "la comprobación pasa sin arreglar nada");

const arreglo = await m.ejecutar(readFileSync(`cases/${id}/solution.sh`, "utf8"));
exigir(arreglo.codigo === 0, `solution.sh falló: ${arreglo.salida}`);
const [despues, comprobar] = await cronometro(() => m.ejecutar(caso.check));
exigir(despues.codigo === 0, `la solución no pasa la comprobación: ${despues.salida}`);

const vistas = m.sondas.length;
await m.hasta(() => m.sondas.slice(vistas).some((s) => s.ok), 40, "la sonda no se recuperó");
console.log(`ok     ${id}: abre en ${restaurar} s, comprueba en ${comprobar} s, sonda ${m.sondas[0].value} -> ${m.sondas.at(-1).value}`);
process.exit(0);
