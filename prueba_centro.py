"""Prueba aislada del centro en el servidor integrado."""
import tempfile,threading,json,os
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from nucleo import Lab,handler
from inventario_pc import Control
class Modelo:
    def models(self):return []
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
    desk=Control(Path(tmp)/'datos',"")
    lab=Lab(Path(tmp)/'prueba.json',Modelo())
    with ThreadingHTTPServer(('127.0.0.1',0),lambda *a: router(*a)) as http:
        router=handler(lab,http.server_port,inventario=desk)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(executable_path=os.getenv("NUCLEO_CHROMIUM"),args=["--disable-gpu"])
        tab=browser.new_page(viewport={"width":360,"height":830})
        tab.set_default_timeout(3500)
        requests=[]
        tab.on("request",lambda r:requests.append(r.url.split('/')[-1]))
        url=f"http://127.0.0.1:{http.server_port}/movil/centro.html"
        tab.on('pageerror',lambda err:print("Error",err))
        tab.goto(url)
        tab.wait_for_selector(".space")
        assert 'movil.js' not in requests and 'app.js' not in requests
        print('Inicio',requests,flush=True)
        def fit():
            for w in [320,360,412,768,1366]:
                tab.set_viewport_size(dict(width=w,height=840))
                assert tab.evaluate("document.documentElement.scrollWidth<=innerWidth"),w
            tab.set_viewport_size(dict(width=360,height=830))
        def click(a):tab.locator('[data-c="'+a+'"]').first.click()
        def see(t):tab.get_by_text(t,exact=False).first.wait_for()
        fit()
        if os.getenv('FOTOS'):tab.screenshot(path=os.environ["FOTOS"]+"/centro.png",full_page=True)
        tab.locator(".space").filter(has_text="ERP Conde").click()
        click("evidence");see("20 cambios");fit()
        click("help");tab.fill("#focus","tesorería");tab.click("#ask button");tab.wait_for_selector("#packet")
        assert "tesorería" in tab.input_value("#packet")
        assert "Nayeli" not in tab.input_value("#packet")
        click("home")
        tab.locator(".space").filter(has_text="Cámaras").click()
        see("300 GB");click("step");see("1 de 4")
        tab.fill("#memo","Prueba de continuidad");tab.click("#note button");see("Prueba de continuidad")
        click("home");click("new");tab.fill("#idea","Probar respuesta del servidor");tab.click("#propose button")
        tab.wait_for_selector("#dest")
        assert tab.input_value("#dest")=="infraestructura"
        tab.click("#save button");see("Siguiente paso");click("home")
        tab.locator(".space").filter(has_text="Inventario").first.click();click("count")
        see("catálogo");tab.click("#logo");tab.wait_for_selector(".space")
        tab.locator(".space").filter(has_text="Inventario").first.click()
        tab.locator('[data-id="ensayo"]').click();see("Dictar conteo")
        tab.click("#logo");tab.wait_for_selector(".space")
        print("OK · ficha ERP, evidencia, contexto, tareas y notas, nuevo proyecto, catálogo, práctica y regreso. Cinco anchos.",flush=True)
        browser.close()
        http.shutdown()
        desk.mesa.close()

