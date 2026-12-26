// Parte de la foto base, aplica un caso y guarda su propia foto: así el caso abre al instante.
// Uso: node machine/preparar.mjs <carpeta> <caso>
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { leerCaso } from "../scripts/casos.mjs";
import { Maquina } from "./maquina.mjs";

const [carpeta, id] = process.argv.slice(2);
const caso = leerCaso(id);
const m = await Maquina.restaurar(`${carpeta}/base.bin`, carpeta);
const inicio = performance.now();

// El reloj de la máquina vive en la fecha de la historia: registros, archivos y datos coinciden.
await m.ejecutar(`date -s "${caso.clock}" > /dev/null`);
for (const f of caso.files) await m.pedir({ tipo: "archivo", ruta: f.path, datos: f.data });
const setup = await m.ejecutar(caso.setup, 120);
if (setup.codigo) throw new Error(`${id}/setup.sh falló: ${setup.salida}`);

// v86 fecha los archivos con el reloj del navegador: se corrigen a la fecha de la historia.
await m.ejecutar(`find ${[...new Set(caso.files.map((f) => f.path))].join(" ")} -exec touch -d "${caso.clock}" {} +`);

// Usar la sonda y la comprobación una vez las deja en memoria, y confirma que el caso está roto.
const sonda = JSON.parse((await m.ejecutar(caso.probe)).salida);
const comprobacion = await m.ejecutar(caso.check);
if (sonda.ok || comprobacion.codigo === 0) throw new Error(`${id}: el caso no quedó roto`);

mkdirSync(`${carpeta}/estados`, { recursive: true });
writeFileSync(`${carpeta}/estados/${id}.bin`, new Uint8Array(await m.emulador.save_state()));

// Con la foto ya guardada, juega el caso completo y anota qué archivos del disco se leen y en qué
// orden. La página los pide juntos al abrir, en vez de uno por uno mientras alguien espera.
const usados = new Map();
const disco = m.emulador.fs9p.storage;
const leer = disco.read.bind(disco);
disco.read = (archivo, desde, cuanto, tamano) => { usados.set(archivo, tamano); return leer(archivo, desde, cuanto, tamano); };
const comunes = "ls -la /srv; ps aux; ss -ltnp; curl -s localhost; grep -r x /etc/hostname; tail -1 /etc/hosts; less -V; vim --version; psql -U postgres -c 'select 1'";
for (const script of [caso.probe, comunes, caso.check, readFileSync(`cases/${id}/solution.sh`, "utf8"), caso.check]) await m.ejecutar(script);
writeFileSync(`${carpeta}/estados/${id}.json`, JSON.stringify([...usados]));
console.log(`${id}: precarga de ${usados.size} archivos`);
console.log(`${id}: listo en ${((performance.now() - inicio) / 1000).toFixed(0)} s (sonda: ${sonda.value})`);
process.exit(0);
