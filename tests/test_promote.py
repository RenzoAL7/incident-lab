import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("promote", ROOT / "scripts" / "promote.py")
promote = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(promote)

DIGEST = "sha256:" + "a" * 64
APPLICATION = (ROOT / "deploy" / "argocd" / "incident-lab-application.yaml").read_text()


@pytest.fixture
def cortex(tmp_path):
    application = tmp_path / promote.APPLICATION
    application.parent.mkdir(parents=True)
    application.write_text(APPLICATION)
    stale = tmp_path / promote.APP_DIR / "base" / "borrado.yaml"
    stale.parent.mkdir(parents=True)
    stale.write_text("kind: ConfigMap\n")
    return tmp_path


def test_copia_los_manifiestos_y_fija_el_digest(cortex):
    (overlay,) = promote.promote(ROOT, cortex, DIGEST)
    app = cortex / promote.APP_DIR
    assert overlay == app / "overlays" / "prod" / "kustomization.yaml"
    assert (app / "base" / "site.yaml").read_text() == (ROOT / "deploy/k3s/base/site.yaml").read_text()
    assert not (app / "base" / "borrado.yaml").exists()
    # La ruta que vigila Argo CD es la que se acaba de escribir.
    assert (cortex / yaml.safe_load(APPLICATION)["spec"]["source"]["path"] / "kustomization.yaml") == overlay
    if shutil.which("kubectl"):
        command = ["kubectl", "kustomize", str(overlay.parent)]
        rendered = subprocess.run(command, check=True, capture_output=True, text=True).stdout
        assert f"image: {promote.IMAGE}@{DIGEST}" in rendered
        assert ":local" not in rendered


def test_sin_un_digest_valido_no_promueve(cortex):
    with pytest.raises(SystemExit, match="Digest"):
        promote.promote(ROOT, cortex, "latest")


def test_no_toca_otra_aplicacion(cortex):
    (cortex / promote.APPLICATION).write_text(APPLICATION.replace("incident-lab-prod", "gpath-prod"))
    with pytest.raises(SystemExit, match="Argo CD"):
        promote.promote(ROOT, cortex, DIGEST)


def test_avisa_si_falta_registrar_la_aplicacion(cortex):
    (cortex / promote.APPLICATION).unlink()
    with pytest.raises(SystemExit, match="registrar"):
        promote.promote(ROOT, cortex, DIGEST)
