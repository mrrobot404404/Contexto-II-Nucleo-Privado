"""Arranque de usuario en Ubuntu y ensayo reproducible de la mesa con datos ficticios."""

from __future__ import annotations

import argparse
import json
import os
import re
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
    return folder, _unit_definition(release)


def _unit_definition(release):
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
    return unit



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



def healthy_state():
    http = build_opener(ProxyHandler({}), NoRedirect())
    for _ in range(24):
        try:
            system("is-active", "--quiet", SERVICE)
            with http.open("http://127.0.0.1:18912/api/state", timeout=2) as resp:
                raw = resp.read(16 * 1024 * 1024 + 1)
            if len(raw) > 16 * 1024 * 1024:
                raise ValueError("Estado desmesurado.")
            state = json.loads(raw)
            if (
                state.get("version") == 2
                and state.get("mode") == "local"
                and any(m["id"] == "freefall" for m in state["motors"])
            ):
                return state
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
            pass
        time.sleep(0.25)
    return None


def healthy():
    return healthy_state() is not None


def put(unit, content):
    unit.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    tmp = unit.with_name(str(uuid.uuid4()) + ".tmp")
    try:
        with tmp.open("x", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(unit)
    finally:
        tmp.unlink(missing_ok=True)


def _unit_status():
    info = subprocess.run(
        [
            "systemctl",
            "--user",
            "show",
            "--property=LoadState,ActiveState,FragmentPath,UnitFileState,DropInPaths,NeedDaemonReload,Transient,WorkingDirectory",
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
    return status


def _paused_state(state):
    if (
        not isinstance(state, dict)
        or state.get("version") != 2
        or state.get("paused") is not True
        or not isinstance(state.get("tasks"), list)
        or any(
            not isinstance(t, dict) or not isinstance(t.get("status"), str)
            or t["status"] == "en_curso"
            for t in state["tasks"]
        )
    ):
        raise ValueError("La cola debe estar en pausa y sin tareas en curso.")


def _healthy_paused(state):
    if (
        not isinstance(state, dict)
        or state.get("mode") != "local"
        or state.get("storage") != "JSON local"
        or state.get("queue") != []
        or state.get("problem") != ""
    ):
        raise ValueError("No se confirmó el servicio local sano y sin incidencias.")
    _paused_state(state)


def _normal_path(path, root):
    if path.resolve() != path or not path.is_relative_to(root):
        raise ValueError("No se admiten rutas redirigidas en la actualización.")


def _snapshot(home, *, check_paused=True):
    """Lee exclusivamente archivos completos del buzón JSON fijo y de sus recibos Faro."""
    parent = home / ".nucleo"
    data = parent / "nucleo-mesa.json"
    _normal_path(data, home)
    _normal_path(data.with_name(data.name + ".lock"), home)
    inventory = parent / "Nucleo-Inventario"
    if inventory.exists() or inventory.is_symlink():
        raise ValueError("El inventario local requiere una actualización específica.")
    journal = data.with_suffix(".faro")
    _normal_path(journal, home)
    if not data.is_file():
        raise ValueError("No se encontró el buzón JSON canónico.")
    paths = [data]
    if journal.exists():
        if not journal.is_dir():
            raise ValueError("La ruta de recibos Faro no es un directorio.")
        for p in sorted(journal.rglob("*")):
            _normal_path(p, home)
            if p.is_file():
                paths.append(p)
            elif not p.is_dir():
                raise ValueError("Recibo no compatible con el respaldo controlado.")
            if len(paths) > 2048:
                raise ValueError("El buzón supera el límite de respaldo controlado.")
    result = {}
    remaining = 64 * 1024 * 1024
    for p in paths:
        if p.stat().st_size > remaining:
            raise ValueError("El buzón supera el límite de respaldo controlado.")
        with p.open("rb") as f:
            raw = f.read(remaining + 1)
        remaining -= len(raw)
        if remaining < 0:
            raise ValueError("El buzón supera el límite de respaldo controlado.")
        result[str(p.relative_to(parent))] = raw
    if check_paused:
        _paused_state(json.loads(result[data.name]))
    return result


def _controlled_backup(folder, prior, snapshot):
    out = folder.parent / "respaldos" / uuid.uuid4().hex
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    manifest = {}
    for name, raw in {SERVICE: prior.encode("utf-8"), **snapshot}.items():
        dst = out / name
        dst.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd = os.open(dst, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        manifest[name] = digest(raw)
        if digest(dst.read_bytes()) != manifest[name]:
            raise ValueError("El respaldo no coincide con los archivos de origen.")
    put(out / "SHA256.json", json.dumps(manifest, ensure_ascii=False, sort_keys=True))
    if json.loads((out / "SHA256.json").read_bytes()) != manifest:
        raise ValueError("No se confirmó el manifiesto del respaldo.")
    return out


def _controlled_preflight(home, unit, old, status):
    match = re.search(r"(?m)^WorkingDirectory=%h/\.local/share/nucleo-freefall/([0-9a-f]{16})$", old or "")
    if not match or old != _unit_definition(match[1]):
        raise ValueError("Solo se actualiza una unidad canónica administrada sin personalizaciones.")
    old_folder = home / ".local/share/nucleo-freefall" / match[1]
    _normal_path(old_folder / "nucleo.py", home)
    if (
        not (old_folder / "nucleo.py").is_file()
        or status.get("FragmentPath") != str(unit)
        or status.get("WorkingDirectory") != str(old_folder)
        or status.get("DropInPaths") != ""
        or status.get("NeedDaemonReload") != "no"
        or status.get("Transient") != "no"
        or status.get("UnitFileState") not in ("enabled", "disabled")
    ):
        raise ValueError("La unidad activa no coincide con el servicio canónico.")
    current = healthy_state()
    _healthy_paused(current)
    return _snapshot(home)


def _controlled_update(home, unit, old, folder, body, initial):
    if old == body:
        return "La misma versión ya responde. No se reinició."
    if unit.read_text(encoding="utf-8") != old:
        raise ValueError("La unidad cambió antes de iniciar la actualización.")
    saved = None
    try:
        system("stop", SERVICE)
        data = home / ".nucleo/nucleo-mesa.json"
        with socket.socket() as probe_socket:
            probe_socket.bind(("127.0.0.1", 18912))
        with DataLock(data):
            frozen = _snapshot(home)
            if frozen != initial:
                raise ValueError("El estado cambió mientras se detenía la unidad.")
            if unit.read_text(encoding="utf-8") != old:
                raise ValueError("La configuración cambió mientras se detenía la unidad.")
            saved = _controlled_backup(folder, old, frozen)
            put(unit, body)
        system("daemon-reload")
        system("start", SERVICE)
        _healthy_paused(healthy_state())
        if _snapshot(home) != initial:
            raise ValueError("El candidato alteró los datos del corte.")
    except (Exception, KeyboardInterrupt) as exc:
        # Reponer configuración, nunca sobreescribir el buzón con el respaldo.
        try:
            current_unit = unit.read_text(encoding="utf-8")
            if current_unit == body:
                system("stop", SERVICE)
                put(unit, old)
                system("daemon-reload")
            elif current_unit != old:
                raise ValueError("La unidad cambió fuera del flujo controlado.")
            system("start", SERVICE)
            old_state = healthy_state()
            _healthy_paused(old_state)
        except (Exception, KeyboardInterrupt) as rollback:
            raise RuntimeError(
                "Reversión no confirmada. Verifica la unidad antes de continuar; no se restauraron datos."
                + (f" Respaldo: {saved}." if saved is not None else "")
            ) from rollback
        try:
            unchanged = _snapshot(home) == initial
        except Exception:
            unchanged = False
        note = (
            " Los datos cambiaron o no se pudieron cotejar: se conservaron y requieren conciliación."
            if not unchanged
            else " Se conservaron los datos."
        )
        where = f" Respaldo: {saved}." if saved is not None else ""
        raise RuntimeError(
            "La actualización no se confirmó; se restableció la unidad anterior."
            + note + where
        ) from exc
    return "Actualización controlada confirmada. Cola en pausa. Respaldo: " + str(saved)


def install(home, *, actualizar_controlado=False):
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("Ejecuta la instalación como usuario normal de Ubuntu.")
    system("show", "--property=Version", "--value")
    home = Path(home).resolve()
    unit = home / ".config/systemd/user" / SERVICE
    _normal_path(unit, home)
    guard = unit.with_name(SERVICE + ".upgrade")
    _normal_path(guard.with_name(guard.name + ".lock"), home)
    with DataLock(guard):
        return _install(home, unit, actualizar_controlado)


def _install(home, unit, actualizar_controlado):
    old = unit.read_text(encoding="utf-8") if unit.exists() else None
    if old is not None and not old.startswith(MARK):
        raise ValueError("Se conservará el servicio preexistente.")
    status = _unit_status()
    active = status.get("ActiveState") == "active"
    if active and not actualizar_controlado:
        raise ValueError("Ya hay un servicio activo. Se conserva sin interrupción.")
    if active and status.get("LoadState") != "loaded":
        raise ValueError("No se confirmó la unidad activa.")
    if not active and actualizar_controlado:
        raise ValueError("La actualización controlada requiere una unidad activa y conocida.")
    if not active and status.get("ActiveState") not in ("inactive", "failed"):
        raise ValueError("Ya hay un servicio activo. Se conserva sin interrupción.")
    if status["LoadState"] == "loaded" and status.get("FragmentPath") != str(unit):
        raise ValueError("Ya existe otra unidad con el mismo nombre.")
    initial = _controlled_preflight(home, unit, old, status) if active else None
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
    if active:
        return _controlled_update(home, unit, old, folder, body, initial)
    if old == body and healthy():
        return "La misma versión ya responde."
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
    parser.add_argument("--actualizar-controlado", action="store_true")
    args = parser.parse_args()
    try:
        if args.accion == "probar":
            if args.actualizar_controlado:
                parser.error("--actualizar-controlado solo se usa con instalar.")
            path = Path.home() / ".nucleo" / "ensayos" / str(uuid.uuid4())
            report = probe(path, model=args.modelo)
            print(json.dumps(report, indent=2, ensure_ascii=False))
            print("Expedientes en", path)
            return int(report["estado"] != "CONFIRMADO")
        if args.modelo:
            parser.error("--modelo solo se usa con probar.")
        print(install(Path.home(), actualizar_controlado=args.actualizar_controlado))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
