// Copia las dependencias del navegador a site/vendor, que no se versiona.
import { copyFileSync, mkdirSync, rmSync } from "node:fs";
import { basename, join } from "node:path";

const salida = "site/vendor";
const archivos = {
  v86: ["v86/build/libv86.mjs", "v86/build/v86.wasm", "v86/LICENSE"],
  xterm: ["@xterm/xterm/lib/xterm.mjs", "@xterm/xterm/css/xterm.css", "@xterm/addon-fit/lib/addon-fit.mjs", "@xterm/xterm/LICENSE"],
  fuentes: [
    "@fontsource-variable/instrument-sans/files/instrument-sans-latin-wght-normal.woff2",
    "@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-400-normal.woff2",
    "@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-600-normal.woff2",
    "@fontsource/ibm-plex-mono/LICENSE",
  ],
};
rmSync(salida, { recursive: true, force: true });
for (const [carpeta, lista] of Object.entries(archivos)) {
  mkdirSync(join(salida, carpeta), { recursive: true });
  for (const archivo of lista) copyFileSync(join("node_modules", archivo), join(salida, carpeta, basename(archivo)));
}
