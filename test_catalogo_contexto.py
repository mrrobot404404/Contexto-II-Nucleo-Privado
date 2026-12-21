
import sys, time, json, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from movil.mesa import Mesa
from movil.busqueda_contexto import search
from urllib.request import urlopen, ProxyHandler, build_opener
orig = Path(r"C:\Users\Usuario\AppData\Local\Temp\Nucleo-Contexto-123")
with tempfile.TemporaryDirectory(prefix="nucleo-contexto-test-") as dir:
 m=Mesa(dir)
 def find(t,f="",r=""):
  return m.call(dict(op="find",p="ensayo",voice=True,key=t,family=f,revision=r))
 def state(): return m.call(dict(op="state",p="ensayo"))
 before=state()["lines"]
 x=find("batería")
 assert x["family"]=="bateria" and x["total"]==3 and {i["code"] for i in x["matches"]}=={"LAB-BAT-65","LAB-BAT-70","LAB-BAT-55"},x
 assert find("bateria 12n6.50")["total"]==0
 y=find("12 de la 12n6.5",x["family"],x["revision"])
 assert y["quantity"]==12 and y["total"]==1 and y["matches"][0]["code"]=="LAB-BAT-65",y
 a=find("doce de la 12n6.5",x["family"],x["revision"])
 assert a["quantity"]==12
 assert find("buscar código LAB-TER-65",x["family"],x["revision"])["matches"][0]["code"]=="LAB-TER-65"
 assert find("12n6.5",x["family"],"antigua")["total"]==3
 assert find("LAB-001")["matches"][0]["code"]=="LAB-001"
 p=m.call(dict(op="read",p="ensayo",texts=["12"],awaiting=y["matches"][0]["code"],zone="A-03"))
 assert p["code"]=="LAB-BAT-65" and p["quantity"]==12 and state()["lines"]==before
 m.catalog_model="qwen2.5:1.5b"
 t=time.monotonic(); ai=find("baterias motoneta")
 print(json.dumps({"motor":ai["engine"],"segundos":round(time.monotonic()-t,2),"resultados":ai["total"],"piezas_sin_guardar":state()["qty"]},ensure_ascii=False),flush=True)
 assert ai["total"]==3 and state()["qty"]==0
 for i in range(12):
  with build_opener(ProxyHandler({})).open("http://127.0.0.1:11434/api/ps",timeout=2) as res:
   names=[z["name"] for z in json.load(res)["models"]]
  if "qwen2.5:1.5b" not in names: break
  time.sleep(.5)
 assert "qwen2.5:1.5b" not in names, names
 m.close()
 print("OK: alias, accesorios excluidos, familia, variante decimal, modo offline, coincidencia exacta, 12 piezas solo borrador y descarga del modelo.")
