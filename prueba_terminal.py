import sys, subprocess, json, os, pty, time, select, re, tempfile
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from uuid import uuid4

root = Path(__file__).parent.resolve()
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "lanzar.py"
    f.write_text(
        "import sys,os\nsys.path.insert(0,"
        + repr(str(root))
        + ')\nimport inventario_pc as modulo\nimport movil.enlace_pc as enlace\nmodulo.interface=lambda:"127.0.0.1"\nenlace.private=lambda x:x=="127.0.0.1"\nmodulo.main()'
    )
    master, slave = pty.openpty()
    env = {**os.environ, "PYTHONUTF8": "1"}
    proc = subprocess.Popen(
        [
            sys.executable,
            str(f),
            "--sin-abrir",
            "--data",
            d,
            "--port",
            "0",
            "--compartir",
            "proyectos",
        ],
        env=env,
        stdin=slave,
        stdout=slave,
        stderr=slave,
    )
    opener = build_opener(ProxyHandler({}))

    def receive():
        data = ""
        limit = time.monotonic() + 12
        while time.monotonic() < limit:
            if select.select([master], [], [], 0.5)[0]:
                data += os.read(master, 8192).decode("utf8", "ignore")
                pin = re.search(r"127\.0\.0\.1  ·  (\d{8})", data)
                if pin:
                    return pin[1]
        raise RuntimeError("No hay clave de prueba")

    def post(body, token=""):
        req = Request(
            "http://127.0.0.1:18917/conteo",
            data=json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "X-Mesa": "1",
                "Authorization": "Bearer " + token,
            },
        )
        with opener.open(req, timeout=7) as res:
            return json.loads(res.read())

    try:
        key = receive()
        reply = post(dict(op="pair", code=key))
        assert reply["workspace"]
        first = reply["token"]
        assert post(dict(op="state", p="inventario-2026"), first)["products"] == 2591
        os.write(master, b"renovar\n")
        key = receive()
        assert "error" in post(dict(op="state", p="ensayo"), first)
        token = post(dict(op="pair", code=key))["token"]
        read = post(dict(op="read", p="ensayo", texts=["LAB-001 cantidad doce"]), token)
        save = post(
            dict(read, op="save", p="ensayo", id=str(uuid4()), action="Conteo"), token
        )
        assert save["qty"] == 12
        assert Path(d, "Inventario-ensayo.xlsx").is_file()
        os.write(master, b"cerrar\n")
        time.sleep(0.25)
        assert "error" in post(dict(op="state", p="ensayo"), token)
        print(
            "OK · servidor sin escritorio, terminal privada, red local simulada, vinculación, renovación, cierre y escritura de Excel"
        )
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        os.close(master)
        os.close(slave)
