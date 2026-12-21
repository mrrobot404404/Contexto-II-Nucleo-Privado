"""Teléfono y PC en dos navegadores. Conexión HTTP local real, servicio de IA ficticio."""

import os, tempfile, threading, zipfile
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from inventario_pc import Control, handler
from movil.puerta import Api
from test_servidor import modelo, start_api
from nucleo import Ollama
from movil.mesa import DEMO


def run():
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        folder = Path(temp)
        control = Control(folder / "server", "100.73.60.7")
        device = Api(folder / "movil", Path(__file__).resolve().parent)
        ai = modelo()
        control.link.ideas.model = Ollama(ai.server_port, strict=True)
        private = start_api(control)
        http = ThreadingHTTPServer(("127.0.0.1", 0), handler(control))
        threading.Thread(target=http.serve_forever, args=(0.02,), daemon=True).start()
        browser = pw.chromium.launch(
            executable_path=os.getenv("NUCLEO_CHROMIUM"), args=["--disable-gpu"]
        )
        errors = []
        try:
            desktop = browser.new_page(
                viewport={"width": 1300, "height": 820}, locale="es-MX"
            )
            phone = browser.new_page(
                viewport={"width": 360, "height": 780},
                has_touch=True,
                is_mobile=True,
                locale="es-MX",
            )
            for page in (desktop, phone):
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.set_default_timeout(9000)

            def invoke(b):
                if b["op"] == "stop":
                    return True
                if b["op"] == "pair":
                    assert b["ip"] == control.link.ip
                    b["ip"] = "127.0.0.1"
                return device.call(b)

            phone.expose_function("native", invoke)
            phone.add_init_script("""window.Nucleo={postMessage:async m=>{
             const {id,body}=JSON.parse(m);let value,error;
             try{value=await native(body)}catch(err){error=err.message}
             window.Nucleo.onmessage({data:JSON.stringify({id,value,error})});}}""")

            def click(page, a):
                page.locator('[data-a="' + a + '"]:visible').first.click()

            def see(page, t):
                page.get_by_text(t, exact=False).first.wait_for()

            def snap(page, name):
                if os.getenv("FOTOS"):
                    page.screenshot(
                        path=str(Path(os.environ["FOTOS"]) / (name + ".png"))
                    )

            def count(page, value):
                page.wait_for_function(
                    "expected=>document.querySelectorAll('#stats b')[1]?.innerText===String(expected)",
                    arg=value,
                )

            with (
                patch(
                    "movil.enlace_pc.private", side_effect=lambda ip: ip == "127.0.0.1"
                ),
                patch("movil.enlace_pc.PORT", private.server_port),
            ):
                for page in (desktop, phone):
                    page.goto(f"http://127.0.0.1:{http.server_port}/")
                click(desktop, "link")
                click(desktop, "pairWorkspace")
                pin = desktop.locator("[data-pair]").inner_text()
                click(phone, "link")
                phone.locator("[name=ip]").fill(control.link.ip)
                phone.locator("[name=code]").fill(pin)
                phone.locator("#pair button").click()
                see(phone, "Servidor conectado")
                see(desktop, "Teléfono conectado")
                click(phone, "new")
                phone.locator("[name=idea]").fill(
                    "Comparar etiquetas y referencias por pasillo"
                )
                phone.get_by_text("Organizar idea", exact=True).click()
                phone.get_by_text("Crear proyecto", exact=True).click()
                click(phone, "suggest")
                phone.locator("[name=change]").fill("Primero pasillo C")
                phone.get_by_text("Proponer pasos", exact=True).click()
                phone.locator("[name=model]").select_option("fixture:2")
                phone.get_by_text("Proponer pasos", exact=True).click()
                see(phone, "Revisa la propuesta")
                snap(phone, "propuesta")
                phone.get_by_text("Incorporar pasos", exact=True).click()
                see(phone, "Probar el dictado en la zona C")
                assert len(control.mesa.state(DEMO)["projects"]) == 3
                assert len(device.desk.state(DEMO)["projects"]) == 2
                click(desktop, "home")
                desktop.locator('[data-id="ensayo"]').first.click()
                click(phone, "home")
                phone.locator('[data-id="ensayo"]').first.click()
                count(desktop, 0)
                count(phone, 0)
                phone.locator("#line").fill("ele a be guion cero cero uno")
                phone.locator("#line").press("Enter")
                see(phone, "¿Cantidad?")
                see(desktop, "Consulta del teléfono")
                count(desktop, 0)
                phone.locator("#line").fill("doce")
                phone.locator("#line").press("Enter")
                count(desktop, 12)
                count(phone, 12)
                snap(desktop, "pc-resultado")
                snap(phone, "telefono-resultado")
                assert device.desk.state(DEMO)["qty"] == 0
                path = control.mesa.excel_path(DEMO)
                with zipfile.ZipFile(path) as book:
                    assert b"LAB-001" in book.read("xl/worksheets/sheet1.xml")
                click(phone, "link")
                click(phone, "bye")
                see(phone, "Este teléfono")
                assert not control.link.info()["active"]
                assert not errors, errors
                print(
                    "OK · dos interfaces, sesión de proyectos, modelo de prueba, pasos editables, consulta, Excel en PC, desconexión"
                )
        except Exception:
            print(phone.locator("body").inner_text()[-630:], errors, flush=True)
            raise
        finally:
            browser.close()
            for s in (private, ai, http):
                s.shutdown()
                s.server_close()
            control.mesa.close()
            device.desk.close()


if __name__ == "__main__":
    run()
