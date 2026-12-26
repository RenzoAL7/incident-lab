// Un incidente en curso: terminal, sonda en vivo, pistas y comprobación.
import { FitAddon } from "./vendor/xterm/addon-fit.mjs?v=dev";
import { Terminal } from "./vendor/xterm/xterm.mjs?v=dev";
import { Maquina } from "./maquina.js?v=dev";
import { guardarResuelto } from "./progreso.js?v=dev";

const $ = (id) => document.getElementById(id);
const tema = {
  background: "#10110f", foreground: "#e8e7e2", cursor: "#e8e7e2", selectionBackground: "#4d5b52",
  red: "#ff7a68", green: "#6fd39c", yellow: "#e6c566", blue: "#86b6ff", magenta: "#dda2f0", cyan: "#73d0d6",
  brightRed: "#ff9a8c", brightGreen: "#90e3b4", brightYellow: "#f2d98a", brightBlue: "#a9ccff", brightMagenta: "#e9bff6", brightCyan: "#9be0e5",
};
export const reloj = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Abre un caso y devuelve la función que lo cierra. */
export function abrirLab(caso) {
  let maquina, inicio, resuelto = false, cerrado = false, vistas = 0;
  const alCerrar = new AbortController();
  const al = (id, hacer) => $(id).addEventListener("click", hacer, { signal: alCerrar.signal });
  const estado = (e) => { $("estado").dataset.estado = e; };

  $("titulo").textContent = caso.title;
  $("alerta").textContent = caso.alert.text;
  $("origen").textContent = caso.alert.from;
  $("meta").textContent = caso.goal;
  $("metrica").textContent = caso.metric.label;
  $("causa").textContent = caso.explanation.cause;
  $("prevencion").textContent = caso.explanation.prevention;
  $("valor").textContent = "…";
  $("reloj").textContent = "0:00";
  $("resultado").textContent = "";
  $("historia").replaceChildren();
  $("pistas").replaceChildren();
  $("pista").hidden = false;
  $("explicacion").hidden = true;
  $("comprobar").disabled = $("reiniciar").disabled = true;
  estado("cargando");

  const terminal = new Terminal({ theme: tema, fontFamily: '"Plex Mono", ui-monospace, monospace', fontSize: innerWidth < 700 ? 12 : 14, cursorBlink: true, scrollback: 5000 });
  const ajuste = new FitAddon();
  terminal.loadAddon(ajuste);
  terminal.open($("terminal"));
  const medir = () => {
    ajuste.fit();
    maquina?.pedir({ tipo: "ejecutar", script: `stty -F /dev/ttyS0 rows ${terminal.rows} cols ${terminal.cols}` });
  };
  let espera;
  const tamano = new ResizeObserver(() => { clearTimeout(espera); espera = setTimeout(medir, 150); });
  tamano.observe($("terminal"));
  terminal.onData((texto) => maquina?.teclear(texto));

  function anotar(sonda) {
    if (cerrado) return;
    $("valor").textContent = sonda.value;
    estado(sonda.ok ? "sano" : "roto");
    const barra = document.createElement("i");
    if (!sonda.ok) barra.className = "mal";
    $("historia").append(barra);
    if ($("historia").children.length > 27) $("historia").firstChild.remove();
  }

  const cronometro = setInterval(() => {
    if (inicio && !resuelto) $("reloj").textContent = reloj((Date.now() - inicio) / 1000);
  }, 500);

  (async () => {
    ajuste.fit();
    terminal.write("$ ssh root@prod-01\r\n");
    const mb = (n) => (n / 1048576).toFixed(0);
    try {
      maquina = await Maquina.abrir(caso.id, {
        avance: (n, total) => terminal.write(`\r\x1b[KConectando… ${mb(n)}${total ? ` de ${mb(total)}` : ""} MB`),
        salida: (bytes) => terminal.write(bytes),
        sonda: anotar,
      });
    } catch (error) {
      terminal.write(`\r\n${error.message}. Recarga la página para intentarlo otra vez.\r\n`);
      return;
    }
    if (cerrado) { maquina.cerrar(); return; }
    terminal.write("\r\x1b[KConectado a prod-01 (Alpine Linux). Tienes acceso de root.\r\n\r\n");
    medir();
    maquina.teclear("\r");
    maquina.pedir({ tipo: "sonda", script: caso.probe, cada: caso.metric.every });
    inicio = Date.now();
    $("comprobar").disabled = $("reiniciar").disabled = false;
    if (matchMedia("(pointer: fine)").matches) terminal.focus();
  })();

  al("pista", () => {
    const li = document.createElement("li");
    li.textContent = caso.hints[vistas++];
    $("pistas").append(li);
    $("pista").hidden = vistas >= caso.hints.length;
  });

  al("comprobar", async () => {
    $("comprobar").disabled = true;
    $("resultado").className = "";
    $("resultado").textContent = "Comprobando en el servidor…";
    const { codigo, salida } = await maquina.ejecutar(caso.check);
    if (cerrado) return;
    $("comprobar").disabled = false;
    $("resultado").className = codigo ? "mal" : "bien";
    $("resultado").textContent = salida.trim();
    if (codigo || resuelto) return;
    resuelto = true;
    const segundos = Math.round((Date.now() - inicio) / 1000);
    $("reloj").textContent = reloj(segundos);
    $("explicacion").hidden = false;
    guardarResuelto(caso.id, segundos);
  });

  $("teclas").addEventListener("click", (e) => {
    if (!e.target.dataset.tecla) return;
    maquina?.teclear(e.target.dataset.tecla);
    terminal.focus();
  }, { signal: alCerrar.signal });

  return () => {
    cerrado = true;
    alCerrar.abort();
    clearInterval(cronometro);
    clearTimeout(espera);
    tamano.disconnect();
    maquina?.cerrar();
    maquina = null;
    terminal.dispose();
  };
}
