"""Prueba portátil del catálogo y humo Ollama real optativo."""
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import ProxyHandler, build_opener
from movil.busqueda_contexto import CatalogRunner, search
from movil.mesa import Mesa


class Catalogo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.mesa = Mesa(tmp.name)
        self.addCleanup(self.mesa.close)

    def find(self, term, family="", revision=""):
        return self.mesa.call(dict(op="find",p="ensayo",voice=True,key=term,family=family,revision=revision))

    def state(self):
        return self.mesa.call(dict(op="state",p="ensayo"))

    def test_contexto_y_coincidencia_sin_escritura(self):
        before = self.state()["lines"]
        x = self.find("batería")
        self.assertEqual(x["family"], "bateria")
        self.assertEqual(x["total"], 3)
        self.assertEqual({i["code"] for i in x["matches"]}, {"LAB-BAT-65", "LAB-BAT-70", "LAB-BAT-55"})
        self.assertEqual(self.find("bateria 12n6.50")["total"], 0)
        y = self.find("12 de la 12n6.5", x["family"], x["revision"])
        self.assertEqual((y["quantity"], y["total"], y["matches"][0]["code"]), (12,1,"LAB-BAT-65"))
        self.assertEqual(self.find("doce de la 12n6.5",x["family"],x["revision"])["quantity"],12)
        self.assertEqual(self.find("buscar código LAB-TER-65",x["family"],x["revision"])["matches"][0]["code"],"LAB-TER-65")
        self.assertEqual(self.find("12n6.5",x["family"],"antigua")["total"],3)
        self.assertEqual(self.find("LAB-001")["matches"][0]["code"],"LAB-001")
        draft = self.mesa.call(dict(op="read",p="ensayo",texts=["12"],awaiting=y["matches"][0]["code"],zone="A-03"))
        self.assertEqual((draft["code"],draft["quantity"]),("LAB-BAT-65",12))
        self.assertEqual(self.state()["lines"],before)

    def test_modelo_configurable_y_cache_local(self):
        calls = []
        model = "fixture:2"
        class Mock(BaseHTTPRequestHandler):
            def send_doc(self, doc):
                raw = json.dumps(doc).encode()
                self.send_response(200)
                self.send_header("Content-Length",str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                calls.append(self.path)
                self.send_doc({"models":[{"name":model},{"name":"externo:1","remote_host":"inutil"}]})
            def do_POST(self):
                b=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path,b["model"],b["keep_alive"]))
                self.send_doc({"done":True,"model":model,"response":json.dumps({"mejor":2})})
            def log_message(self,*args):
                pass
        with ThreadingHTTPServer(("127.0.0.1",0),Mock) as service:
            t=threading.Thread(target=service.serve_forever, daemon=True)
            t.start()
            try:
                runner=CatalogRunner(f"http://localhost:{service.server_port}","10m")
                rows=[("A-001","Batería motoneta"),("B-002","Batería motoneta")]
                result=search(rows,"baterías motoneta",model=model,runner=runner)
                self.assertEqual((result["engine"],result["matches"][0]["code"]),("ollama","B-002"))
                self.assertEqual(runner.models(),{model})
                self.assertEqual(search(rows,"baterías motoneta",model="externo:1",runner=runner)["engine"],"catalogo")
                self.assertEqual(calls,["/api/tags",("/api/generate",model,"10m")])
            finally:
                service.shutdown()
                t.join(3)

    def test_urls_no_loopback_y_retencion_invalida(self):
        for endpoint, duration in [("http://servidor.invalid:11434","0"),("http://127.0.0.1:11434","-1")]:
            with self.assertRaises(ValueError):
                CatalogRunner(endpoint,duration)


def real_smoke():
    model = os.getenv("NUCLEO_MODELO_PRUEBA","qwen2.5:1.5b")
    with tempfile.TemporaryDirectory(prefix="nucleo-contexto-test-") as d:
        m = Mesa(d)
        try:
            m.catalog_model = model
            start = time.monotonic()
            out = m.call(dict(op="find",p="ensayo",voice=True,key="baterías motoneta"))
            qty = m.call(dict(op="state",p="ensayo"))["qty"]
            assert out["engine"]=="ollama" and out["total"]==3 and qty==0, out
            print(json.dumps({"motor":out["engine"],"segundos":round(time.monotonic()-start,2),
                              "resultados":out["total"],"piezas_guardadas":qty},ensure_ascii=False))
            for _ in range(12):
                with build_opener(ProxyHandler({})).open("http://127.0.0.1:11434/api/ps",timeout=2) as r:
                    names = {v["name"] for v in json.load(r)["models"]}
                if model not in names: break
                time.sleep(.5)
            assert model not in names, "El modelo de la prueba sigue cargado."
        finally:
            m.close()


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--ollama-real"]:
        real_smoke()
    else:
        unittest.main()
