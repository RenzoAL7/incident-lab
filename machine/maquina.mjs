// Controla la máquina desde Node: la usan la construcción de la foto y las pruebas de los casos.
import { readFileSync } from "node:fs";
import { V86 } from "v86";

export const MEMORIA_MB = 192;

/** Opciones que deben ser idénticas al crear la foto y al restaurarla (ver site/maquina.js). */
export const hardware = {
  memory_size: MEMORIA_MB * 1024 * 1024,
  vga_memory_size: 2 * 1024 * 1024,
  uart1: true,
  disable_speaker: true,
  autostart: true,
};

export class Maquina {
  constructor(carpeta, opciones = {}) {
    this.emulador = new V86({
      ...hardware,
      wasm_path: "node_modules/v86/build/v86.wasm",
      filesystem: { baseurl: `${carpeta}/fs/`, basefs: `${carpeta}/fs.json` },
      ...opciones,
    });
    this.consola = "";
    this.sondas = [];
    this.pendientes = new Map();
    let linea = "";
    const texto = new TextDecoder();
    this.emulador.add_listener("serial0-output-byte", (b) => { this.consola += String.fromCharCode(b); });
    this.emulador.add_listener("serial1-output-byte", (b) => {
      if (b !== 10) { linea += texto.decode(new Uint8Array([b]), { stream: true }); return; }
      const mensaje = JSON.parse(linea);
      linea = "";
      if (mensaje.sonda) this.sondas.push(mensaje.sonda);
      if (mensaje.listo) this.agenteListo = true;
      this.pendientes.get(mensaje.id)?.(mensaje);
      this.pendientes.delete(mensaje.id);
    });
  }

  async hasta(condicion, segundos, que) {
    const fin = performance.now() + segundos * 1000;
    while (!condicion()) {
      if (performance.now() > fin) throw new Error(`Tiempo agotado: ${que}\n${this.consola.slice(-800)}`);
      await new Promise((r) => setTimeout(r, 20));
    }
  }

  /** Escribe en la terminal y espera a que el comando termine. */
  async escribir(comando, segundos = 90) {
    const marca = `fin${performance.now().toFixed(0)}`;
    this.consola = "";
    this.emulador.serial0_send(`${comando}; echo "${marca.slice(0, 3)}""${marca.slice(3)}"\n`);
    await this.hasta(() => this.consola.includes(marca), segundos, comando);
    return this.consola.split(marca)[0].trim();
  }

  pedir(orden, segundos = 90) {
    const id = Math.random().toString(36).slice(2);
    return new Promise((ok, no) => {
      const reloj = setTimeout(() => no(new Error(`El agente no respondió: ${orden.tipo}`)), segundos * 1000);
      this.pendientes.set(id, (m) => { clearTimeout(reloj); ok(m); });
      this.emulador.serial_send_bytes(1, new TextEncoder().encode(JSON.stringify({ ...orden, id }) + "\n"));
    });
  }

  ejecutar(script, limite = 120) {
    return this.pedir({ tipo: "ejecutar", script, limite }, limite + 10);
  }

  static async restaurar(foto, carpeta) {
    const { buffer } = new Uint8Array(readFileSync(foto));
    const m = new Maquina(carpeta, { initial_state: { buffer } });
    await new Promise((r) => m.emulador.add_listener("emulator-ready", r));
    return m;
  }
}
