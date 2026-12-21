
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from movil.mesa import Mesa
from movil.enlace_pc import Link
def blocked(fn):
 try: fn()
 except ValueError: return
 raise AssertionError('Operación no autorizada')
with tempfile.TemporaryDirectory(prefix="Nucleo-test-vinculo-") as tmp:
 pc="100.64.17.1"; phone="100.64.17.2"; other="100.64.17.3"
 m=Mesa(tmp);a=Link(m,pc,18921)
 assert a.info()["remembered"]==0
 blocked(lambda:a.remote({"op":"remember"},phone,""))
 code=a.start("ensayo")["code"]
 t=a.remote({"op":"pair","code":code},phone,"")["token"]
 dev=a.remote({"op":"remember"},phone,t)["device"]
 assert a.info()["remembered"]==1
 blocked(lambda:a.remote({"op":"state","p":"inventario-2026"},phone,t))
 blocked(lambda:a.remote({"op":"resumeSaved","device":dev},other,""))
 a.remote({"op":"bye"},phone,t)
 assert not a.info()["active"] and a.info()["remembered"]==1
 # Compueba que reiniciar el servidor no crea sesión ni pierde la autorización.
 m.close()
 m=Mesa(tmp);b=Link(m,pc,18921)
 assert not b.info()["active"] and b.info()["remembered"]==1
 t2=b.remote({"op":"resumeSaved","device":dev},phone,"")
 assert t2["p"]=="ensayo" and not t2["workspace"] and t2["token"]!=t
 assert b.remote({"op":"state","p":"ensayo"},phone,t2["token"])["qty"]==0
 blocked(lambda:b.remote({"op":"state","p":"ensayo"},phone,t))
 blocked(lambda:b.remote({"op":"state","p":"inventario-2026"},phone,t2["token"]))
 assert b.remote({"op":"forgetSaved","device":dev},phone,"")["forgotten"]
 assert b.info()["remembered"]==0 and not b.info()["active"]
 blocked(lambda:b.remote({"op":"resumeSaved","device":dev},phone,""))
 code=b.start("ensayo",True)["code"]
 ws=b.remote({"op":"pair","code":code},phone,"")["token"]
 blocked(lambda:b.remote({"op":"remember"},phone,ws))
 b.revoke_all();m.close()
 print("OK: vinculación inicial, persistencia tras reinicio, selección manual, alcance limitado, revocación y ningún conteo.")
