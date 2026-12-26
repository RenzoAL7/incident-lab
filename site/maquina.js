// La máquina en el navegador: descarga la foto del caso, la restaura y habla con su agente.
import { V86 } from "./vendor/v86/libv86.mjs?v=dev";

const carpeta = "machine/dev"; // la imagen cambia "dev" por el hash del contenido

/** Descarga con avance real: avisa los bytes recibidos y el total. */
async function descargar(url, avance) {
  const respuesta = await fetch(url);
  if (!respuesta.ok) throw new Error(`No se pudo descargar la máquina (${respuesta.status})`);
  const total = Number(respuesta.headers.get("Content-Length"));
  const partes = [];
  let recibido = 0;
  for (const lector = respuesta.body.getReader(); ;) {
    const { done, value } = await lector.read();
    if (done) break;
    partes.push(value);
    avance((recibido += value.length), total);
  }
  return new Blob(partes).arrayBuffer();
}

export class Maquina {
  #emulador; #pendientes = new Map(); #id = 0;

  /** eventos: { avance(recibido, total), salida(bytes), sonda(dato) } */
  static async abrir(caso, eventos) {
    const m = new Maquina();
    const buffer = await descargar(`${carpeta}/estados/${caso}.bin.zst`, eventos.avance);
    // Memoria y puertos deben coincidir con `hardware` en machine/maquina.mjs.
    m.#emulador = new V86({
      wasm_path: "vendor/v86/v86.wasm?v=dev",
      memory_size: 192 * 1024 * 1024,
      vga_memory_size: 2 * 1024 * 1024,
      uart1: true,
      disable_speaker: true,
      disable_keyboard: true,
      disable_mouse: true,
      autostart: true,
      filesystem: { basefs: `${carpeta}/fs.json`, baseurl: `${carpeta}/fs/` },
      initial_state: { buffer },
    });
    m.#escuchar(eventos);
    await new Promise((listo) => m.#emulador.add_listener("emulator-ready", listo));
    m.#prepararDisco(caso);
    return m;
  }

  /** El disco se descarga por archivos. v86 los olvida al cerrarlos: aquí cada uno se pide una vez. */
  async #prepararDisco(caso) {
    const disco = this.#emulador.fs9p.storage;
    const descargarArchivo = disco.load_from_server.bind(disco);
    const pedidos = new Map();
    disco.load_from_server = (archivo, tamano) => {
      if (!pedidos.has(archivo)) pedidos.set(archivo, descargarArchivo(archivo, tamano));
      return pedidos.get(archivo);
    };
    // Los que usará este caso se piden juntos (la lista la escribe machine/preparar.mjs).
    const lista = await fetch(`${carpeta}/estados/${caso}.json`).then((r) => r.json()).catch(() => []);
    for (const [archivo, tamano] of lista) disco.load_from_server(archivo, tamano);
  }

  #escuchar({ salida, sonda }) {
    let bytes = [];
    this.#emulador.add_listener("serial0-output-byte", (b) => {
      if (!bytes.length) queueMicrotask(() => { salida(new Uint8Array(bytes)); bytes = []; });
      bytes.push(b);
    });
    let linea = [];
    this.#emulador.add_listener("serial1-output-byte", (b) => {
      if (b !== 10) { linea.push(b); return; }
      const mensaje = JSON.parse(new TextDecoder().decode(new Uint8Array(linea)));
      linea = [];
      if (mensaje.sonda) sonda(mensaje.sonda);
      this.#pendientes.get(mensaje.id)?.(mensaje);
      this.#pendientes.delete(mensaje.id);
    });
  }

  teclear(texto) { this.#emulador.serial_send_bytes(0, new TextEncoder().encode(texto)); }

  pedir(orden) {
    const id = ++this.#id;
    return new Promise((listo) => {
      this.#pendientes.set(id, listo);
      this.#emulador.serial_send_bytes(1, new TextEncoder().encode(JSON.stringify({ ...orden, id }) + "\n"));
    });
  }

  ejecutar(script) { return this.pedir({ tipo: "ejecutar", script }); }
  cerrar() { return this.#emulador.destroy(); }
}
