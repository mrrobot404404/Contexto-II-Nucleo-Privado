"""Recorrido reproducible contra un proceso real y un servidor HTTP ficticio."""

import json
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

from test_integracion import mock_server, task

ROOT = Path(__file__).resolve().parent
PROOF = Path(os.getenv("EVIDENCIA", "evidencia"))
DB = os.getenv("PG_MESA")


def check_state(origin, path="state", data=None):
    headers = {"Origin": origin, "X-Nucleo": "1", "Content-Type": "application/json"}
    with urlopen(
        Request(
            origin + "/api/" + path,
            headers=headers,
            data=json.dumps(data).encode() if data else None,
        ),
        timeout=5,
    ) as r:
        return json.load(r)


@contextmanager
def service(tmp, port):
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        str(ROOT / "nucleo.py"),
        "--data",
        str(tmp / "estado.json"),
        "--port",
        "0",
        "--ollama-port",
        str(port),
    ]
    if DB:
        cmd += ["--postgres", DB, "--pg-port", os.environ["PGPORT"]]
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, encoding="utf8")
    try:
        url = process.stdout.readline().strip().split(" ")[-1]
        assert url.startswith("http://127.0.0.1:"), url
        yield url, process
    finally:
        if process.poll() is None:
            process.terminate()
        process.communicate(timeout=6)


def wait_for(url, test):
    for _ in range(160):
        db = check_state(url)
        if test(db):
            return db
        time.sleep(0.06)
    raise AssertionError(
        [(t["text"], t["status"], t.get("reason")) for t in db["tasks"]]
    )


def run():
    if DB and not DB.startswith("nucleo_mesa_prueba_"):
        raise ValueError(
            "Reserva una base nueva nucleo_mesa_prueba_… para este ensayo."
        )
    PROOF.mkdir(exist_ok=True, parents=True)
    server = mock_server()
    errors = []
    try:
        with tempfile.TemporaryDirectory() as tmpdir, sync_playwright() as playwright:
            tmp = Path(tmpdir)
            browser = playwright.chromium.launch(
                executable_path=os.getenv("NUCLEO_CHROMIUM"), args=["--disable-gpu"]
            )
            page = browser.new_page(
                viewport={"width": 1366, "height": 850},
                locale="es-MX",
                reduced_motion="reduce",
            )
            page.set_default_timeout(7000)
            page.on("pageerror", lambda e: errors.append(str(e)))

            def check_width():
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=window.innerWidth"
                ), page.url
                if page.locator("dialog[open]").count():
                    assert page.locator("dialog").evaluate(
                        "e=>e.scrollWidth<=e.clientWidth+1"
                    )

            def action(name):
                page.locator(f'[data-action="{name}"]:visible').first.click()

            def submit(form):
                page.locator("#" + form + " button.primary").click()
                page.locator("dialog").wait_for(state="hidden")

            def nav(key):
                page.locator('nav a[href="#' + key + '"]').click()
                page.locator('nav a.active[href="#' + key + '"]').wait_for()
                check_width()

            with service(tmp, server.server_port) as (url, process):
                page.goto(url)
                page.wait_for_selector(".stat")
                assert not check_state(url)["tasks"], "Usa una base vacía y desechable."
                action("demo")
                page.locator(".item .terminada").nth(2).wait_for()
                check_width()
                action("detail")
                action("replay")
                page.locator(".pin").wait_for(state="hidden")
                with page.expect_download() as down:
                    action("download")
                row = json.loads(down.value.path().read_bytes())
                assert row["proof"]["visual"]["mode"] == "dry-run"
                action("close")
                # Aplica los eventos al formulario HTML real en Chromium, sin modificar el escritorio.
                fixture = browser.new_page(viewport={"width": 640, "height": 388})
                fixture.goto((ROOT / "assets/mesa.html").as_uri())
                for e in row["proof"]["visual"]["events"]:
                    if e["kind"] == "click":
                        fixture.mouse.click(e["x"], e["y"])
                    else:
                        fixture.keyboard.insert_text(e["text"])
                assert (
                    fixture.locator("button").get_attribute("data-value")
                    == row["proof"]["visual"]["saved"]
                )
                fixture.close()
                action("pause")
                page.get_by_text("Reanudar", exact=True).wait_for()
                nav("proyectos")
                page.locator('[data-action="project"][data-id="Faro"]').click()
                page.locator("[name=budget]").fill("102.35")
                submit("project")
                assert check_state(url)["projects"]["Faro"]["budget"] == 10235
                nav("contexto")
                for i, title in enumerate(
                    ("Documento de prueba", "Revisar el acta vigente")
                ):
                    action("node")
                    page.locator("[name=kind]").select_option(
                        "decision" if i else "evidencia"
                    )
                    page.locator("[name=title]").fill(title)
                    page.locator("[name=summary]").fill(
                        "Consulta el acta de ensayo."
                        if i
                        else "D-02 y D-03 siguen abiertas."
                    )
                    page.locator("[name=source]").fill("Acta Faro")
                    page.locator("[name=revision]").fill("v1")
                    if i:
                        page.locator("[name^=rel]").select_option("depende_de")
                    submit("node")
                with page.expect_download() as take:
                    action("export")
                nodes = take.value.path().read_text()
                assert len(nodes.splitlines()) == 3
                nav("motores")
                page.locator("[data-id=ollama][data-action=motor]").click()
                page.locator("[name=model]").select_option("fixture:2")
                submit("motor")
                page.set_viewport_size({"width": 375, "height": 812})
                action("new")
                page.locator("[name=text]").fill(
                    "Planear el ensayo\nVisual: Segunda captura\nERROR de ejemplo"
                )
                check_width()
                submit("batch")
                assert len(check_state(url)["tasks"]) == 6
                action("new")
                page.locator("[name=role]").select_option("faro_ia")
                submit("batch")
                nav("inicio")
                action("pause")
                d = wait_for(
                    url,
                    lambda d: (
                        len(d["tasks"]) == 7
                        and all(
                            t["status"] in ["terminada", "fallida"] for t in d["tasks"]
                        )
                    ),
                )
                assert (
                    len(server.calls) == 3
                    and sum(t["status"] == "fallida" for t in d["tasks"]) == 1
                )
                assert (
                    d["tasks"][0]["proof"]["n01_recibo"]["modelo_usado"] == "fixture:2"
                )
                plan = next(t for t in d["tasks"] if t["role"] == "planeacion")
                assert (
                    len(plan["manifest"]["nodes"]) == 2
                    and plan["proof"]["confirmed_model"] == "fixture:2"
                )
                for key in (
                    "tareas",
                    "contexto",
                    "proyectos",
                    "motores",
                    "medidas",
                    "inicio",
                ):
                    nav(key)
                page.locator("#theme").click()
                nav("tareas")
                page.locator("#search").fill("Segunda captura")
                page.locator(".item .terminada").wait_for()
                action("detail")
                check_width()
                action("close")
                assert not errors, errors
                nav("motores")
                page.locator('[data-id="ollama-alterno"][data-action=motor]').click()
                page.locator("[name=active]").check()
                page.locator("[name=model]").select_option("fixture:1")
                page.locator("[name=roles][value=ejecucion]").check()
                submit("motor")
                action("new")
                page.locator("[name=role]").select_option("ejecucion")
                page.locator("[name=target]").select_option("pair")
                page.locator("[name=text]").fill(
                    "Ensayo | baja | Describir un semáforo"
                )
                submit("batch")
                snapshot = wait_for(
                    url,
                    lambda d: (
                        len(d["tasks"]) == 9
                        and all(t["status"] == "terminada" for t in d["tasks"][:2])
                    ),
                )
                pair = snapshot["tasks"][:2]
                assert {t["proof"]["confirmed_model"] for t in pair} == {
                    "fixture:1",
                    "fixture:2",
                }
                assert all(
                    t["project"] == "Ensayo"
                    and t["priority"] == "baja"
                    and not t["manifest"]["nodes"]
                    for t in pair
                )
                assert (
                    server.calls[-1][1]["messages"] == server.calls[-2][1]["messages"]
                )
                for width in [320, 390, 768, 1024, 1440]:
                    page.set_viewport_size({"width": width, "height": 820})
                    for section in [
                        "inicio",
                        "medidas",
                        "proyectos",
                        "contexto",
                        "motores",
                        "tareas",
                    ]:
                        nav(section)
                page.set_viewport_size({"width": 375, "height": 812})
                action("new")
                page.locator("[name=role]").select_option("faro_visual")
                page.locator("[name=target]").select_option("auto")
                submit("batch")
                snapshot = wait_for(
                    url,
                    lambda d: (
                        len(d["tasks"]) == 10 and d["tasks"][0]["status"] == "terminada"
                    ),
                )
                connected = snapshot["tasks"][0]
                assert connected["proof"]["confirmed_model"] == "fixture:2"
                assert connected["proof"]["visual"]["saved"] == "Abiertas · D-02 y D-03"
                test_screen = browser.new_page(viewport={"width": 640, "height": 388})
                test_screen.goto((ROOT / "assets/mesa.html").as_uri())
                for ev in connected["proof"]["visual"]["events"]:
                    if ev["kind"] == "click":
                        test_screen.mouse.click(ev["x"], ev["y"])
                    else:
                        test_screen.keyboard.insert_text(ev["text"])
                assert (
                    test_screen.locator("button").get_attribute("data-value")
                    == "Abiertas · D-02 y D-03"
                )
                test_screen.close()
                blocked = task("LENTO")
                following = task("Visual: Recuperada")
                check_state(url, "batch", {"tasks": [blocked, following]})
                assert server.entered.wait(4)
                assert check_state(url)["tasks"][1]["status"] == "en_curso"
                process.kill()
                process.wait(timeout=4)
                pid = process.pid
            server.release.set()
            with service(tmp, server.server_port) as (url, new):
                assert new.pid != pid
                after = wait_for(url, lambda d: d["tasks"][0]["status"] == "terminada")
                assert after["tasks"][1]["code"] == "INTERRUMPIDA"
                assert after["tasks"][2:] == snapshot["tasks"]
                repeated = check_state(url, "batch", {"tasks": [blocked, following]})
                assert repeated["tasks"] == after["tasks"]
                assert len(server.calls) == 7
                assert len(after["tasks"]) == 12
                assert sum(t["status"] == "terminada" for t in after["tasks"]) == 10
                assert sorted(
                    t["code"] for t in after["tasks"] if t["status"] == "fallida"
                ) == ["INTERRUMPIDA", "RESPUESTA_INVALIDA"]
                assert (
                    len(after["nodes"]) == 2
                    and after["projects"]["Faro"]["budget"] == 10235
                )
                page.goto(url)
                page.locator(".item .terminada").first.wait_for()
                check_width()
                assert not errors, errors
                if DB:
                    from almacen import Pg

                    try:
                        Pg(DB, int(os.environ["PGPORT"]))
                    except RuntimeError:
                        pass
                    else:
                        raise AssertionError("Doble escritor")
                report = dict(
                    storage=snapshot["storage"],
                    browser=browser.version,
                    views=[
                        "1366x850",
                        "375x812",
                        "320x820",
                        "390x820",
                        "768x820",
                        "1024x820",
                        "1440x820",
                    ],
                    compared_models=["fixture:1", "fixture:2"],
                    committed_before_restart=len(snapshot["tasks"]),
                    pid_changed=pid != new.pid,
                    recovered=len(after["tasks"]),
                    inference_http_calls=len(server.calls),
                    repeated_requests_added=0,
                    interrupted_replayed=False,
                    real_desktop=False,
                    ollama="simulado por HTTP",
                    freefall="Brain, SafetyGate, Executor y reproducción de eventos en Chromium",
                    fixture_saved=row["proof"]["visual"]["saved"],
                    ollama_to_freefall_saved=connected["proof"]["visual"]["saved"],
                    completed=sum(t["status"] == "terminada" for t in after["tasks"]),
                    expected_failures=[
                        t["code"] for t in after["tasks"] if t["status"] == "fallida"
                    ],
                    js_errors=errors,
                )
                print(report)
                (PROOF / "recorrido.json").write_text(
                    json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8"
                )
                (PROOF / "casos.json").write_text(
                    json.dumps(after, indent=2, ensure_ascii=False), encoding="utf8"
                )
            browser.close()
    finally:
        server.release.set()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    run()
