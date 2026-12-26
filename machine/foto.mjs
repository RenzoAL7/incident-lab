// Enciende la máquina, deja los servicios corriendo y guarda una foto de su memoria.
// Todos los casos parten de esta foto base (ver preparar.mjs).
import { writeFileSync } from "node:fs";
import { Maquina } from "./maquina.mjs";

const carpeta = process.argv[2];
const m = new Maquina(carpeta, {
  // Solo hacen falta para arrancar: la foto ya no las necesita y no se publican.
  bios: { url: "bios/seabios.bin" },
  vga_bios: { url: "bios/vgabios.bin" },
  bzimage_initrd_from_filesystem: true,
  // init_on_free deja en cero la memoria libre, para que la foto comprima bien. mitigations=off quita
  // las defensas entre procesos: aquí todo es de una sola persona y emuladas cuestan un 10 %.
  cmdline: "rw root=host9p rootfstype=9p rootflags=trans=virtio,cache=loose modules=virtio_pci tsc=reliable init_on_free=on mitigations=off quiet",
});
const inicio = performance.now();
const paso = (que) => console.log(`${((performance.now() - inicio) / 1000).toFixed(0).padStart(3)} s  ${que}`);

await m.hasta(() => /# $/.test(m.consola), 180, "arranque");
paso("sistema arrancado");
// Docker no guarda estos archivos en la imagen: se escriben aquí.
await m.escribir("echo prod-01 > /etc/hostname; hostname prod-01; printf '127.0.0.1 localhost prod-01\\n' > /etc/hosts");
await m.escribir("rc-service networking start; rc-service postgresql start");
const postgres = await m.escribir("psql -U postgres -Atc 'select 1'");
if (!/^1$/m.test(postgres)) throw new Error(`Postgres no arrancó:\n${await m.escribir("tail -20 /var/lib/postgresql/*/data/log/* /var/log/postgresql/*")}`);
paso("Postgres responde");
await m.escribir("(setsid python3 /opt/lab/agent.py >/var/log/agent.log 2>&1 &)");
await m.hasta(() => m.agenteListo, 60, "agente");
paso("agente listo");
// Precalienta lo que más se usa: queda en memoria y responde al instante.
await m.escribir("python3 -c 'import psycopg2, csv, http.server'; for c in vim less ss curl jq tail; do $c --version; done >/dev/null 2>&1; nginx -t 2>/dev/null");
// Una sesión limpia: bash con el historial vacío.
m.consola = "";
m.emulador.serial0_send("exec bash -l\n");
await m.hasta(() => m.consola.includes("prod-01"), 20, "sesión");
await new Promise((r) => setTimeout(r, 1000));
writeFileSync(`${carpeta}/base.bin`, new Uint8Array(await m.emulador.save_state()));
paso("foto guardada");
process.exit(0);
