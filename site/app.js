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

async function listar() {
  const { reloj } = await import("./lab.js?v=dev");
  const resueltos = leerResueltos();
  document.getElementById("casos").replaceChildren(...casos.map((c) => {
    const enlace = crear("a");
    enlace.href = `#${c.id}`;
    const texto = crear("div");
    texto.append(crear("strong", c.title), crear("p", c.alert.text));
    const dato = crear("span", "", "dato");
    if (c.id in resueltos) dato.append(crear("b", `Resuelto en ${reloj(resueltos[c.id])}`));
    else dato.textContent = `${c.level}, ${c.minutes} min`;
    enlace.append(crear("span", c.role, "dato"), texto, dato);
    const li = crear("li");
    li.append(enlace);
    return li;
  }));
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
  if (location.hash.slice(1) === caso.id) cerrar = abrirLab(detalle);
}

document.getElementById("reiniciar").addEventListener("click", navegar);
addEventListener("hashchange", navegar);
navegar();
