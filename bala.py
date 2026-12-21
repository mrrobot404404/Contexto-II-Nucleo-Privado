"""Arranque de usuario en Ubuntu y ensayo reproducible de la mesa con datos ficticios."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from memoria import digest
from nucleo import DataLock, Lab, NoRedirect, Ollama

ROOT = Path(__file__).resolve().parent
SERVICE = "nucleo-freefall.service"
MARK = "# Núcleo · Mesa local v2\n"
RUNTIME = (
    "inventario_pc.py",
    "nucleo.py",
    "flujo.py",
    "visual.py",
    "memoria.py",
    "enlace.py",
    "almacen.py",
    "n04_ollama_effect.py",
    "index.html",
    "bala.py",
)
CASE = "Revisar las decisiones del caso Faro"


def probe(work, port=11434, model=None):
    """No lee ni altera el buzón normal. Prueba el caso local incluso sin Ollama."""
    work = Path(work)
    work.mkdir(mode=0o700, parents=True, exist_ok=False)
    file = work / "nucleo-ensayo.json"
    provider = Ollama(port, strict=True)
    with DataLock(file):
        lab = Lab(file, provider)
        lab.refresh()
        selected = model or next(iter(lab.models), None)
        ready = selected is not None and selected in lab.models
        if ready:
            lab.update_motor(
                dict(id="ollama", model=selected, roles=["ejecucion"], active=True)
            )
        jobs = [
            dict(
                id=str(uuid.uuid4()),
                text=text,
                role=role,
                project="Faro",
                priority="normal",
            )
            for text, role in [(CASE, "faro"), ("Ensayo de arranque", "visual")]
            + ([(CASE, "faro_visual")] if ready else [])
        ]
        lab.batch(jobs)
        for _ in jobs:
            if not lab.tick():
                break
        rows = lab.state()["tasks"]
        recovered = Lab(file, provider)
        recovered.batch(jobs)
        same = rows == recovered.state()["tasks"] and len(rows) == len(jobs)
        done = {r["role"]: r for r in rows if r["status"] == "terminada"}
        visual = done.get("faro_visual", {}).get("proof", {})
        local = same and {"faro", "visual"}.issubset(done)
        result = dict(
            faro_y_freefall=local,
            modelo_confirmado=visual.get("confirmed_model"),
            decisiones=visual.get("decisions"),
            guardado=visual.get("visual", {}).get("saved"),
            expedientes=len(rows),
            sin_duplicados=same,
            estado="SIN_MODELO_LOCAL"
            if not ready
            else "CONFIRMADO"
            if local
            and visual.get("confirmed_model") == selected
            and visual.get("visual", {}).get("saved") == "Abiertas · D-02 y D-03"
            else "SIN_CONFIRMACION",
            incidencias=[
                r.get("code", r.get("reason"))
                for r in rows
                if r["status"] != "terminada"
            ],
        )
        if not local:
            result["estado"] = "ERROR_LOCAL"
        return result


def files():
    paths = [ROOT / k for k in RUNTIME]
    for sub in ("freefall", "assets", "movil"):
        paths.extend(
            sorted(
                p
                for p in (ROOT / sub).rglob("*")
                if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
            )
        )
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}


def stage(home):
    """Copia los ejecutables en una versión independiente y respalda el estado sin sobrescribirlo."""
    refs = files()
    release = digest(refs)[:16]
    parent = home / ".local/share/nucleo-freefall"
    parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    folder = parent / release
    if not folder.exists():
        with tempfile.TemporaryDirectory(dir=parent) as staging:
            tmp = Path(staging) / "mesa"
            for k in refs:
                dest = tmp / k
                dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                shutil.copyfile(ROOT / k, dest)
            tmp.rename(folder)
    if any(digest((folder / k).read_bytes()) != v for k, v in refs.items()):
        raise ValueError("La copia difiere de la versión a instalar.")
    location = "%h/.local/share/nucleo-freefall/" + release
    unit = (
        MARK
        + f"""[Unit]
Description=Núcleo con Freefall en bucle local

[Service]
Type=simple
WorkingDirectory={location}
ExecStart=/usr/bin/python3 -B -X utf8 {location}/nucleo.py
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=yes

[Install]
WantedBy=default.target
"""
    )
    return folder, unit


def backup(home, folder, previous):
    copied = set()
    out = folder.parent / "respaldos" / uuid.uuid4().hex
    out.mkdir(parents=True, mode=0o700)
    if previous is not None:
        (out / SERVICE).write_text(previous, encoding="utf-8")
    for src in [
        home / ".nucleo/nucleo-mesa.json",
        home / ".nucleo/nucleo-acuse.json",
        ROOT / "nucleo-acuse.json",
    ]:
        if src.is_file() and src.resolve() not in copied:
            target = out / (str(len(copied)) + "-" + src.name)
            shutil.copyfile(src, target)
            if digest(target.read_bytes()) != digest(src.read_bytes()):
                raise ValueError("Respaldo de datos sin confirmar.")
            copied.add(src.resolve())
    return out


def system(*args):
    return subprocess.run(
        ["systemctl", "--user", *args], check=True, capture_output=True, timeout=20
    )


def healthy():
    http = build_opener(ProxyHandler({}), NoRedirect())
    for _ in range(24):
        try:
            system("is-active", "--quiet", SERVICE)
            with http.open("http://127.0.0.1:18912/api/state", timeout=2) as resp:
                state = json.load(resp)
            if (
                state.get("version") == 2
                and state.get("mode") == "local"
                and any(m["id"] == "freefall" for m in state["motors"])
            ):
                return True
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        time.sleep(0.25)
    return False


def put(unit, content):
    unit.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    tmp = unit.with_name(str(uuid.uuid4()) + ".tmp")
    try:
        with tmp.open("x", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(unit)
    finally:
        tmp.unlink(missing_ok=True)


def install(home):
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("Ejecuta la instalación como usuario normal de Ubuntu.")
    system("show", "--property=Version", "--value")
    unit = home / ".config/systemd/user" / SERVICE
    if unit.is_symlink():
        raise ValueError("La ruta de servicio ya está administrada.")
    old = unit.read_text(encoding="utf-8") if unit.exists() else None
    if old is not None and not old.startswith(MARK):
        raise ValueError("Se conservará el servicio preexistente.")
    folder, body = stage(home)
    subprocess.run(
        [
            "/usr/bin/python3",
            "-B",
            "-c",
            "import sys,nucleo;sys.exit(int(sys.version_info<(3,12)))",
        ],
        cwd=folder,
        check=True,
        timeout=20,
    )
    if old == body and healthy():
        return "La misma versión ya responde."
    info = subprocess.run(
        [
            "systemctl",
            "--user",
            "show",
            "--property=LoadState,ActiveState,FragmentPath,UnitFileState",
            SERVICE,
        ],
        capture_output=True,
        timeout=10,
    )
    status = dict(
        line.split("=", 1) for line in info.stdout.decode().splitlines() if "=" in line
    )
    if info.returncode not in (0, 4) or status.get("LoadState") not in (
        "loaded",
        "not-found",
    ):
        raise ValueError("No se confirmó el estado del servicio de usuario.")
    if status.get("ActiveState") not in ("inactive", "failed"):
        raise ValueError("Ya hay un servicio activo. Se conserva sin interrupción.")
    if status["LoadState"] == "loaded" and status.get("FragmentPath") != str(unit):
        raise ValueError("Ya existe otra unidad con el mismo nombre.")
    was_enabled = status.get("UnitFileState") == "enabled"
    with socket.socket() as probe_socket:
        probe_socket.bind(("127.0.0.1", 18912))
    with DataLock(home / ".nucleo/nucleo-mesa.json"):
        saved = backup(home, folder, old)
    put(unit, body)
    try:
        system("daemon-reload")
        system("enable", "--now", SERVICE)
        if not healthy():
            raise ValueError("Servicio sin respuesta válida.")
    except Exception as exc:
        try:
            system("stop", SERVICE)
            if not was_enabled:
                system("disable", SERVICE)
        finally:
            if old is None:
                unit.unlink(missing_ok=True)
            else:
                put(unit, old)
            system("daemon-reload")
        raise RuntimeError(
            "El nuevo arranque no se confirmó. Se repuso la configuración anterior."
        ) from exc
    return "Servicio de usuario activo en http://127.0.0.1:18912/ · Respaldo " + str(
        saved
    )


def main():
    parser = argparse.ArgumentParser(description="Núcleo en Bala")
    parser.add_argument("accion", choices=["probar", "instalar"])
    parser.add_argument("--modelo")
    args = parser.parse_args()
    try:
        if args.accion == "probar":
            path = Path.home() / ".nucleo" / "ensayos" / str(uuid.uuid4())
            report = probe(path, model=args.modelo)
            print(json.dumps(report, indent=2, ensure_ascii=False))
            print("Expedientes en", path)
            return int(report["estado"] != "CONFIRMADO")
        if args.modelo:
            parser.error("--modelo solo se usa con probar.")
        print(install(Path.home()))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
