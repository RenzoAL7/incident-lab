// Recuerda en este navegador qué casos se resolvieron y en cuánto tiempo.
const CLAVE = "incident-lab:resueltos";

export function leerResueltos() {
  try { return JSON.parse(localStorage.getItem(CLAVE)) ?? {}; } catch { return {}; }
}

export function guardarResuelto(id, segundos) {
  try { localStorage.setItem(CLAVE, JSON.stringify({ ...leerResueltos(), [id]: segundos })); } catch { /* sin almacenamiento */ }
}
