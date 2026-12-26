// Rutas: # es la lista de incidentes y #<caso> abre uno.
import { leerResueltos } from "./progreso.js?v=dev";

const inicio = document.getElementById("inicio");
const lab = document.getElementById("lab");
const casos = await (await fetch("cases/index.json?v=dev")).json();
let cerrar = null;

function crear(etiqueta, texto, clase) {
  const e = document.createElement(etiqueta);
  if (texto) e.textContent = texto;
  if (clase) e.className = clase;
  return e;
}

function barras(resuelto) {
  const caja = crear("span", "", "barras");
  caja.ariaHidden = "true";
  // Dibujo, no medición: sano y luego roto, o al revés si ya lo resolviste.
  for (let i = 0; i < 14; i++) caja.append(crear("i", "", (i < 5) === resuelto ? "mal" : ""));
  return caja;
}

async function listar() {
  const { reloj } = await import("./lab.js?v=dev");
  const resueltos = leerResueltos();
  document.getElementById("casos").replaceChildren(...casos.map((c) => {
    const resuelto = c.id in resueltos;
    const enlace = crear("a", "", resuelto ? "resuelto" : "");
    enlace.href = `#${c.id}`;
    const medida = crear("span", resuelto ? "Resuelto por ti en" : c.metric.label);
    medida.append(crear("strong", resuelto ? reloj(resueltos[c.id]) : c.metric.start));
    const franja = crear("p", "", "franja");
    franja.append(medida, barras(resuelto));
    const datos = crear("p", "", "datos");
    datos.append(crear("b", c.role), crear("span", `${c.level}, ${c.minutes} min`));
    const texto = crear("div", "", "texto");
    texto.append(crear("h3", c.title), crear("p", c.summary), datos);
    enlace.append(franja, texto);
    const li = crear("li");
    li.append(enlace);
    return li;
  }));
}

/** El siguiente caso sin resolver, en el orden de la lista. */
function siguiente(id) {
  const i = casos.findIndex((c) => c.id === id);
  const resueltos = leerResueltos();
  return [...casos.slice(i + 1), ...casos.slice(0, i)].find((c) => !(c.id in resueltos));
}

async function navegar() {
  cerrar?.();
  cerrar = null;
  const caso = casos.find((c) => c.id === location.hash.slice(1));
  inicio.hidden = !!caso;
  lab.hidden = !caso;
  document.title = caso ? `${caso.title} · Incident Lab` : "Incident Lab";
  scrollTo(0, 0);
  if (!caso) return listar();
  const [{ abrirLab }, detalle] = await Promise.all([
    import("./lab.js?v=dev"),
    fetch(`cases/${caso.id}.json?v=dev`).then((r) => r.json()),
    document.fonts.load('14px "Plex Mono"'),
  ]);
  if (location.hash.slice(1) === caso.id) cerrar = abrirLab(detalle, siguiente);
}

for (const id of ["reiniciar", "repetir"]) document.getElementById(id).addEventListener("click", navegar);
addEventListener("hashchange", navegar);
navegar();
