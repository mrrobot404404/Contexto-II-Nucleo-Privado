"""Interfaz táctil, dictado simulado y comprobación del Excel real en un espacio temporal."""

import os, tempfile, threading, zipfile, io, json
from pathlib import Path
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from inventario_pc import handler, Control
from movil.puerta import Api
from nucleo import Lab, handler as nucleo_handler


def run():
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        temp = Path(temp)
        controller = Control(temp / "desktop", "")
        http = ThreadingHTTPServer(("127.0.0.1", 0), handler(controller))
        threading.Thread(target=http.serve_forever, daemon=True).start()
        central = Control(temp / "unido", "100.78.55.33")

        class Local:
            def models(self):
                return []

        lab = Lab(temp / "prueba.json", Local())
        lab.start()
        unified = ThreadingHTTPServer(("127.0.0.1", 0), lambda *req: router(*req))
        router = nucleo_handler(lab, unified.server_port, inventario=central)
        threading.Thread(target=unified.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            executable_path=os.getenv("NUCLEO_CHROMIUM"), args=["--disable-gpu"]
        )
        try:
            for mode in ["PC", "movil", "integrado"]:
                page = browser.new_page(
                    viewport={"width": 360, "height": 780},
                    locale="es-MX",
                    reduced_motion="reduce",
                    has_touch=True,
                    is_mobile=True,
                )
                page.set_default_timeout(5800)
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                device = Api(temp / "app", Path(__file__).resolve().parent)
                spoken = []
                saved = []

                def invoke(b):
                    op = b.pop("op")
                    if op == "speak":
                        spoken.append(b["text"])
                        return True
                    if op == "photo":
                        return ["LAB-002"]
                    if op == "saveFile":
                        saved.append(b["name"])
                        return True
                    if op == "stop":
                        return True
                    try:
                        return device.call(dict(op=op, **b))
                    except Exception as err:
                        raise RuntimeError(str(err)) from err

                if mode == "movil":
                    for asset in [
                        "index.html",
                        "assets/app.js",
                        "assets/style.css",
                        "assets/mesa.jpg",
                    ]:
                        static = Path(__file__).parent / asset
                        if static.exists():
                            page.route(
                                "**/" + asset,
                                lambda route, request, static=static: route.fulfill(
                                    path=static
                                ),
                            )
                    page.expose_function("invokeNative", invoke)
                    page.add_init_script("""window.inputs=[];window.Nucleo={postMessage:async m=>{
     const {id,body}=JSON.parse(m);let value,error;
     try{value=body.op==='listen'?(window.inputs.shift()||{}):await window.invokeNative(body)}
     catch(e){error=e.message}Nucleo.onmessage({data:JSON.stringify({id,value,error})});}};""")

                def click(a, i=0):
                    page.locator('[data-a="' + a + '"]:visible').nth(i).tap()

                def see(s):
                    page.get_by_text(s, exact=False).first.wait_for()

                def shoot(s):
                    if os.getenv("FOTOS"):
                        page.screenshot(
                            path=str(Path(os.environ["FOTOS"]) / (mode + s + ".png"))
                        )

                def check():
                    assert page.evaluate(
                        "document.documentElement.scrollWidth<=innerWidth+1"
                    )
                    assert not errors, errors

                def phrase(t):
                    page.locator("#line").fill(t)
                    page.locator("#line").press("Enter")

                def count(n):
                    page.wait_for_function(
                        "n=>document.querySelectorAll('#stats b')[1]?.innerText===String(n)",
                        arg=n,
                    )

                page.goto(
                    "http://127.0.0.1:"
                    + (
                        str(unified.server_port) + "/movil/inicio.html"
                        if mode == "integrado"
                        else str(http.server_port) + "/"
                    )
                )
                try:
                    see("Nuevo proyecto")
                    page.evaluate("document.fonts.ready")
                    shoot("home")
                    for width in [320, 360, 375, 412, 480, 768, 1366]:
                        page.set_viewport_size({"width": width, "height": 810})
                        check()
                    page.set_viewport_size({"width": 360, "height": 780})
                    click("new")
                    page.locator("[name=idea]").fill("Comparar resultados semanales")
                    page.locator("#panel form button:not([type=button])").tap()
                    assert page.locator("[name=kind]").input_value() == "analisis"
                    page.locator("[name=title]").fill("Comparar resultados sintéticos")
                    page.locator("[name=steps]").fill("Inspeccionar los datos ficticios\nContrastar el resultado")
                    if mode == "movil":
                        assert page.evaluate("window.atrasNucleo()")
                    else:
                        click("modalBack")
                    assert page.locator("[name=idea]").input_value() == "Comparar resultados semanales"
                    page.get_by_role("button", name="Organizar idea").tap()
                    assert page.locator("[name=title]").input_value() == "Comparar resultados sintéticos"
                    assert page.locator("[name=steps]").input_value().startswith("Inspeccionar")
                    page.locator("[name=steps]").fill("Delimitar consulta\nReunir datos\nComparar diferencias\nResumir")
                    page.get_by_text("Crear proyecto", exact=True).tap()
                    see("Plan de trabajo")
                    page.locator('[data-step="0"]').check()
                    see("1 / 4")
                    click("ask")
                    page.locator("[name=steps]").fill(
                        "Usar el mismo periodo de referencia"
                    )
                    page.get_by_text("Incorporar pasos").tap()
                    see("1 / 5")
                    if mode == "integrado":
                        click("queue")
                        see("Pasos recibidos")
                    elif mode == "movil":
                        assert page.locator('[data-a="queue"]').count() == 0
                        click("readPlan")
                        assert any("pasos terminados" in summary for summary in spoken)
                    click("home")
                    page.locator('[data-id="ensayo"]').tap()
                    see("Dictar conteo")
                    check()
                    shoot("demo")
                    phrase("DESCONOCIDO 11")
                    see("Sin coincidencia")
                    count(0)
                    phrase("LAB guion cero cero uno, cantidad doce")
                    count(12)
                    check()
                    phrase("LAB-001 2")
                    see("¿Sumar")
                    click("sum")
                    count(14)
                    phrase("LAB-001 cantidad cinco")
                    click("correct")
                    count(5)
                    click("undo")
                    click("yes")
                    count(14)
                    if mode == "movil":
                        click("camera")
                        see("¿Cantidad?")
                        phrase("tres")
                        count(17)
                        page.evaluate(
                            "window.inputs=[{texts:['código be cero tres cero cero cuatro ocho cero cero cero dos pe cantidad once'],confidence:.94},{texts:['pausa']}]"
                        )
                        click("mic")
                        count(28)
                        see("Dictar conteo")
                        assert spoken and "11" in spoken[-1], spoken
                        page.evaluate(
                            "window.inputs=[{texts:['LAB-003 cero'],confidence:0.45},{texts:['sí']},{texts:['pausa']}]"
                        )
                        click("mic")
                        page.wait_for_function(
                            "()=>document.querySelectorAll('#stats b')[0].innerText==='4'"
                        )
                        see("Dictar conteo")
                        click("book")
                        see("Copia de Excel")
                        assert saved
                        assert device.desk.call({"op": "state"})["count"] == 0
                    else:
                        with page.expect_download() as f:
                            click("book")
                        excel = f.value.path().read_bytes()
                        with zipfile.ZipFile(io.BytesIO(excel)) as book:
                            assert book.testzip() is None
                            assert (
                                "LAB-001"
                                in book.read("xl/worksheets/sheet1.xml").decode()
                            )
                    shoot("conteo")
                    click("home")
                    page.locator('[data-a="start"][data-id="inventario-2026"]').tap()
                    for width in [320, 360, 375, 412, 480, 768, 1366]:
                        page.set_viewport_size({"width": width, "height": 780})
                        check()
                    page.set_viewport_size({"width": 360, "height": 780})
                    shoot("count")
                    click("import")
                    page.locator("input[type=file]").set_input_files(
                        {
                            "name": "codigos.csv",
                            "mimeType": "text/csv",
                            "buffer": "SKU,Descripción,Existencia teórica\n0004,Tornillo,15\nAZ-02,Empaque,2".encode(),
                        }
                    )
                    page.get_by_role("checkbox", name="Usar la columna de existencia teórica", exact=False).check()
                    page.get_by_text("Revisar códigos").tap()
                    click("modalBack")
                    see("Archivo conservado")
                    page.get_by_text("Revisar códigos").tap()
                    see("2 códigos únicos")
                    page.get_by_text("Usar este catálogo").tap()
                    page.locator("dialog").wait_for(state="hidden")
                    see("codigos.csv")
                    if page.evaluate("view") == "project":
                        page.get_by_role("button", name="Contar", exact=True).tap()
                    see("Dictar conteo")
                    count(0)
                    phrase("0004 12")
                    count(12)
                    click("textExport")
                    if mode == "movil":
                        click("textDownload", 1)
                        see("Copia de JSON guardada.")
                        assert saved[-1].endswith(".json")
                    else:
                        with page.expect_download() as token:
                            click("textDownload", 1)
                        doc = json.loads(token.value.path().read_bytes())
                        assert doc["esquema"] == "nucleo.inventario.conciliacion.v1"
                        assert any("0004" in row.values() and -3 in row.values() for row in doc["filas"]), doc
                    page.reload()
                    see("Nuevo proyecto")
                    see("12 piezas")
                    if mode == "integrado":
                        click("link")
                        page.locator("#sharep").select_option("inventario-2026")
                        click("pairStart")
                        page.locator("[data-pair]").wait_for()
                        code = page.locator("[data-pair]").inner_text()
                        assert len(code) == 8

                        def phone(body, token=""):
                            return central.link.remote(body, "100.64.4.2", token)

                        token = phone(dict(op="pair", code=code))["token"]
                        see("Teléfono conectado")
                        click("start")
                        count(12)
                        p = "inventario-2026"
                        phone(
                            dict(op="read", texts=["AZ-02"], zone="Cajón", p=p), token
                        )
                        see("Consulta del teléfono")
                        see("Empaque")
                        count(12)
                        shoot("consulta")
                        reading = phone(
                            dict(
                                op="read",
                                texts=["cinco"],
                                awaiting="AZ-02",
                                zone="Cajón",
                                p=p,
                            ),
                            token,
                        )
                        import uuid

                        phone(
                            dict(
                                reading,
                                op="save",
                                action="Conteo",
                                p=p,
                                id=str(uuid.uuid4()),
                            ),
                            token,
                        )
                        count(17)
                        see("AZ-02")
                        click("link")
                        click("pairStop")
                        see("Compartir este inventario")
                        click("home")
                    if mode == "integrado":
                        click("centro")
                        page.locator(".space").first.wait_for()
                        assert page.locator(".space").filter(has_text="ERP Conde").count()==1
                        page.goto(page.url.split("/movil/")[0]+"/")
                        page.locator('[data-action="demo"]:visible').first.tap()
                        page.locator(".item .terminada").nth(2).wait_for()
                        page.locator('#nav a[href="#contexto"]').tap()
                        page.locator('#filter[aria-label="Proyecto de contexto"]').wait_for()
                        assert page.locator("#mapProject").count() == 0
                        assert page.locator("#filter").input_value()
                    check()
                    print(
                        mode,
                        "OK · 7 anchos, proyectos, catálogo, alta, duplicado, corrección, deshacer, Excel y reapertura",
                        flush=True,
                    )
                except Exception:
                    shoot("error")
                    print(page.locator("body").inner_text()[-750:], errors, flush=True)
                    raise
                finally:
                    page.close()
                    if device.lab:
                        device.lab.stop.set()
                        device.lab.ready.set()
                    device.desk.close()
        finally:
            unified.shutdown()
            unified.server_close()
            central.mesa.close()
            controller.mesa.close()
            lab.stop.set()
            lab.ready.set()
            http.shutdown()
            http.server_close()
            browser.close()


if __name__ == "__main__":
    run()
