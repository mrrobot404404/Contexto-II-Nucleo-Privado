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

            turns = iter(
                [
                    "oye tengo baterías",
                    "chicotes de cero cero tres",
                    "el de freno de efe te ciento cincuenta",
                    "sí, agrégale 50",
                    "oye y ahora tengo de 02",
                    "pausa",
                ]
            )
            spoken = []
            saved = []

            def invoke(b):
                if b["op"] == "speak":
                    spoken.append(b["text"])
                    return True
                if b["op"] == "listen":
                    return {"texts": [next(turns)], "confidence": 0.96}
                if b["op"] == "save":
                    saved.append(b.copy())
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
                click(desktop, "home")
                desktop.locator('[data-id="ensayo"]').first.click()
                click(phone, "home")
                phone.locator('[data-id="ensayo"]').first.click()
                count(desktop, 0)
                count(phone, 0)
                click(phone, "bodega")
                phone.wait_for_function("() => !live", timeout=16000)
                print("Voz simulada", spoken, flush=True)
                assert any("acelerador" in x and "freno" in x for x in spoken)
                assert len([x for x in spoken if "Confirmas" in x]) == 2
                count(phone, 50)
                count(desktop, 50)
                assert device.desk.state(DEMO)["qty"] == 0
                assert len(saved) == 1
                # Reenvío del mismo folio tras pérdida de respuesta.
                replay = device.call(saved[0])
                assert replay["qty"] == 50
                import time, shutil
                from openpyxl import load_workbook

                path = control.mesa.excel_path(DEMO)
                for _ in range(80):
                    if path.is_file() and not control.mesa.state(DEMO)["dirty"]:
                        break
                    time.sleep(0.05)
                with zipfile.ZipFile(path) as z:
                    assert z.testzip() is None
                book = load_workbook(path, read_only=True)
                for sh in book.worksheets[:2]:
                    values = list(sh.values)
                    print(sh.title, values[:4])
                    entries = [r for r in values if "CH-F-003" in r]
                    assert len(entries) == 1 and (
                        50 in entries[0] or "50" in entries[0]
                    )
                    assert all(
                        "CH-A-003" not in r and "CH-F-002" not in r for r in values
                    )
                book.close()
                if os.getenv("FOTOS"):
                    shutil.copyfile(
                        path, Path(os.getenv("FOTOS")) / "Practica-bodega.xlsx"
                    )
                snap(desktop, "bodega-pc")
                phone.click("#ensayar summary")

                def phrase(t):
                    phone.fill("#frase", t)
                    phone.press("#frase", "Enter")
                    phone.wait_for_function("() => !processing")

                phrase("chicotes de 003")
                see(phone, "acelerador")
                for w in [320, 360, 412, 720]:
                    phone.set_viewport_size({"width": w, "height": 910})
                    assert phone.evaluate(
                        "document.documentElement.scrollWidth<=innerWidth"
                    ), w
                phone.set_viewport_size({"width": 390, "height": 950})
                snap(phone, "bodega-opciones")
                phrase("el de freno de FT150")
                phrase("sí agrégale 50")
                see(phone, "¿Sumar")
                phrase("cancelar")
                count(phone, 50)
                assert len(saved) == 1
                assert not errors, errors
                print(
                    "OK · teléfono simulado, HTTP real a PC aislada, una partida, reenvío seguro y Excel verificado."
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
