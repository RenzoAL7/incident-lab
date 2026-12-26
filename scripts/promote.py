"""Prepara la promocion GitOps: copia los manifiestos a K3s-Cortex y fija el digest publicado.

No contacta el cluster. El workflow de imagenes sube el resultado a K3s-Cortex y Argo CD lo aplica.
"""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

import yaml

APP_DIR = "apps/incident-lab"
APPLICATION = "clusters/rnz-prod/incident-lab-application.yaml"
APPLICATION_NAME = "incident-lab-prod"
CORTEX_REPO = "https://github.com/RenzoAL7/K3s-Cortex.git"
IMAGE = "ghcr.io/renzoal7/incident-lab"
DIGEST = re.compile(r"^sha256:[a-f0-9]{64}$")
HEADER = "# Generado por scripts/promote.py de RenzoAL7/incident-lab. No editar a mano.\n"


def check_application(path: Path) -> None:
    """Se niega a tocar Cortex si la aplicacion de Argo CD no es la de este proyecto."""
    if not path.exists():
        raise SystemExit(f"Falta registrar la aplicacion en K3s-Cortex: {APPLICATION} (ver docs/despliegue.md)")
    application = yaml.safe_load(path.read_text()) or {}
    source = application.get("spec", {}).get("source", {})
    if (
        application.get("metadata", {}).get("name") != APPLICATION_NAME
        or source.get("repoURL") != CORTEX_REPO
        or not str(source.get("path", "")).startswith(f"{APP_DIR}/overlays/")
    ):
        raise SystemExit("La aplicacion de Argo CD no es la esperada; no se modifica nada")


def promote(repo: Path, cortex: Path, digest: str) -> list[Path]:
    if not DIGEST.match(digest):
        raise SystemExit(f"Digest no valido: {digest!r}")
    check_application(cortex / APPLICATION)
    source = repo / "deploy" / "k3s"
    target = cortex / APP_DIR
    # La base se reemplaza entera para que un manifiesto borrado aqui tambien desaparezca alla.
    shutil.rmtree(target / "base", ignore_errors=True)
    shutil.copytree(source / "base", target / "base")
    written = []
    for overlay_file in sorted((source / "overlays").glob("*/kustomization.yaml")):
        overlay = yaml.safe_load(overlay_file.read_text())
        overlay["images"] = [{"name": IMAGE, "digest": digest}]
        output = target / "overlays" / overlay_file.parent.name / "kustomization.yaml"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(HEADER + yaml.safe_dump(overlay, sort_keys=False, allow_unicode=True))
        written.append(output)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cortex", type=Path, help="Copia local de RenzoAL7/K3s-Cortex")
    parser.add_argument("digest", help="Digest publicado, con la forma sha256:...")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    for path in promote(repo, args.cortex, args.digest):
        print(f"Fijado {path.relative_to(args.cortex)}")


if __name__ == "__main__":
    main()
