"""Reconocimiento de dictados y archivos del inventario. No depende de la interfaz ni de VEMSI."""

import csv
import io
import re
import unicodedata
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

CODE = re.compile(r"[A-Z0-9][A-Z0-9._ /+-]{0,49}\Z", re.ASCII)
LETTERS = dict(
    zip(
        "a be ce de e efe ge hache i jota ka ele eme ene o pe cu erre ese te u uve dobleuve equis ye zeta".split(),
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        strict=True,
    )
)
LETTERS.update(
    {
        "uve": "V",
        "ve": "V",
        "uvechica": "V",
        "igriega": "Y",
        "guion": "-",
        "barra": "/",
        "diagonal": "/",
        "punto": ".",
        "dobleve": "W",
    }
)
DIGITS = dict(
    zip(
        "cero uno dos tres cuatro cinco seis siete ocho nueve".split(),
        "0123456789",
        strict=True,
    )
)
DIGITS["un"] = "1"
NAMES = dict(
    zip(
        "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte".split(),
        range(21),
        strict=True,
    )
)
NAMES.update(un=1, una=1, veintiun=21)
for i, d in enumerate("uno dos tres cuatro cinco seis siete ocho nueve".split(), 1):
    NAMES["veinti" + d] = 20 + i
TENS = dict(
    zip(
        "treinta cuarenta cincuenta sesenta setenta ochenta noventa".split(),
        range(30, 100, 10),
        strict=True,
    )
)
HUNDREDS = dict(
    zip(
        "ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos".split(),
        range(100, 1000, 100),
        strict=True,
    )
)


def flat(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", str(s).lower())
        if not unicodedata.combining(c)
    ).strip()


def number(s):
    s = flat(s).strip(" ,;")
    if re.fullmatch("[0-9]{1,6}", s):
        return int(s)
    if s in NAMES:
        return NAMES[s]
    if s in TENS:
        return TENS[s]
    if s == "cien":
        return 100
    if s == "mil":
        return 1000
    t = s.split()
    if (
        len(t) == 3
        and t[0] in TENS
        and t[1] == "y"
        and t[2] in DIGITS
        and t[2] != "cero"
    ):
        return TENS[t[0]] + int(DIGITS[t[2]])
    if t and t[0] in HUNDREDS:
        if len(t) == 1 and t[0] != "ciento":
            return HUNDREDS[t[0]]
        rem = number(" ".join(t[1:])) if len(t) > 1 and len(t) < 5 else None
        if rem is not None and 0 < rem < 100:
            return HUNDREDS[t[0]] + rem
    if len(t) <= 9 and t.count("mil") == 1:
        a, b = s.split("mil")
        hi = number(a) if a.strip() else 1
        lo = number(b) if b.strip() else 0
        if hi and hi < 1000 and lo is not None and lo < 1000:
            return hi * 1000 + lo
    return None


def code_candidates(raw, catalog):
    # Las letras y dígitos se interpretan literalmente. No se convierte O en 0 ni I en 1.
    s = flat(raw).strip(" ,;:")
    if not s:
        return set()
    s = re.sub(r"\bdoble (?:u|ve|uve)\b", "dobleve", s)
    s = re.sub(r"\bi griega\b", "igriega", s)
    s = re.sub(r"\s*([./+-])\s*", r"\1", s)
    parts = s.split()
    candidates = {s.upper(), "".join(parts).upper()}
    for table in (DIGITS, {**LETTERS, **DIGITS}):
        vals = [table.get(w, w.upper()) for w in parts]
        candidates.add("".join(vals))
        candidates.add(" ".join(vals))
    return {c for c in candidates if c in catalog}


def parse(raw, catalog, awaiting=""):
    s = flat(raw).strip(" ,;¿?¡!").rstrip(".")
    if not s or len(s) > 180:
        raise ValueError("Repite el código.")
    s = re.sub(r"\s+", " ", s)
    command = {
        "confirmo": "si",
        "confirmar": "si",
        "correcto": "si",
        "guardar": "si",
        "si": "si",
        "no": "no",
        "cancelar": "no",
        "cancelar captura": "no",
        "pausa": "pausa",
        "detener": "pausa",
        "parar": "pausa",
        "siguiente": "no",
        "deshacer": "deshacer",
        "sumar": "sumar",
        "suma": "sumar",
        "agregar": "sumar",
        "reemplazar": "corregir",
        "corregir": "corregir",
        "sustituir": "corregir",
        "total": "total",
        "repetir": "repetir",
    }
    if s in command:
        return {"command": command[s]}
    s = re.sub(
        r"^(?:busca |buscar |consulta |consultar |anota |registra |captura |tengo )?(?:el )?(?:codigo|sku|clave)\s*[: ]\s*",
        "",
        s,
    )
    s = re.sub(r"^(?:busca|buscar|consulta|consultar|registra|anota)\s+", "", s)
    s = re.sub(r"[,;:]\s*(?=(?:cantidad|son|por|con|hay|tengo|igual a)\b)", " ", s)
    s = re.sub(r"\bcantidad\s*:\s*", "cantidad ", s)
    s = " ".join(s.split())
    unit = bool(re.search(r" (?:piezas?|pzas?|unidades?)$", s))
    s = re.sub(r" (?:piezas?|pzas?|unidades?)$", "", s).strip()
    if awaiting and awaiting in catalog:
        q = number(re.sub(r"^(?:son|cantidad|tengo)\s+", "", s))
        if q is not None:
            return {"code": awaiting, "quantity": q}
    possible = set()
    sep = re.split(r"\s+(?:cantidad|son|por|con|hay|tengo|igual a|x)\s+|\s*[,;:]\s*", s)
    if len(sep) == 2 and sep[0] and sep[1]:
        q = number(sep[1])
        if q is not None:
            for code in code_candidates(sep[0], catalog):
                possible.add((code, q))
    # Solo se divide el dictado en una posición que produzca un código del catálogo.
    if len(sep) == 1 or " x " in s:
        if not unit:
            for c in code_candidates(s, catalog):
                possible.add((c, None))
        parts = s.split()
        for i in range(max(1, len(parts) - 9), len(parts)):
            q = number(" ".join(parts[i:]))
            if q is None:
                continue
            for c in code_candidates(" ".join(parts[:i]), catalog):
                possible.add((c, q))
    if len(possible) > 1:
        raise ValueError("Ambiguo. Di código y luego cantidad.")
    if not possible:
        raise ValueError("Sin coincidencia. Repite código y cantidad.")
    code, q = next(iter(possible))
    return {"code": code, "quantity": q}


def header(s):
    return re.sub(r"[^a-z0-9]", "", flat(s))


def read_excel(raw):
    # Se aceptan solo valores estáticos. No se siguen enlaces ni macros.
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if (
            len(z.infolist()) > 500
            or sum(i.file_size for i in z.infolist()) > 48_000_000
        ):
            raise ValueError("Libro demasiado grande.")

        def xml(k):
            data = z.read(k)
            if re.search(b"<!DOCTYPE|<!ENTITY", data, re.I):
                raise ValueError("Libro no admitido.")
            return ET.fromstring(data)

        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = [
                "".join(t.text or "" for t in n.findall(".//{*}t"))
                for n in xml("xl/sharedStrings.xml")
            ]
        page = xml("xl/worksheets/sheet1.xml")
        for row in page.findall(".//{*}row"):
            out = [""] * 40
            for c in row.findall("{*}c"):
                match = re.match(r"([A-Z]+)", c.get("r", ""))
                if not match:
                    continue
                col = 0
                for a in match[1]:
                    col = 26 * col + ord(a) - 64
                if not 1 <= col <= len(out):
                    continue
                typ = c.get("t", "n")
                v = c.findtext("{*}v", "")
                if c.find("{*}f") is not None:
                    v = "!formula:" + str(v)
                elif typ == "s":
                    v = strings[int(v)]
                elif typ == "inlineStr":
                    v = "".join(t.text or "" for t in c.findall(".//{*}t"))
                elif typ == "n" and v:
                    v = "!numeric:" + v
                elif typ not in ("str", "n"):
                    v = "!invalid"
                out[col - 1] = v
            yield out


def load_catalog(raw):
    if not 0 < len(raw) <= 5_000_000:
        raise ValueError("Usa un archivo de hasta 5 MB.")
    if raw.startswith(b"PK"):
        rows = read_excel(raw)
    else:
        try:
            txt = raw.decode("utf-8-sig")
        except UnicodeError:
            txt = raw.decode("cp1252")
        delim = max([",", ";", "\t"], key=lambda d: txt[:3000].count(d))
        rows = csv.reader(io.StringIO(txt), delimiter=delim)
    ci = None
    di = None
    pr = None
    out = {}
    for i, row in enumerate(rows, 1):
        if i > 40000:
            raise ValueError("El catálogo supera 40 mil filas.")
        if ci is None:
            columns = [header(x) for x in row]
            ci = next(
                (
                    j
                    for j, h in enumerate(columns)
                    if h
                    in (
                        "codigo",
                        "sku",
                        "clave",
                        "codigodelproducto",
                        "codigoproducto",
                        "codigodeproducto",
                        "clavearticulo",
                        "codigodelarticulo",
                    )
                ),
                None,
            )
            if ci is None:
                if i >= 16:
                    break
                continue
            di = next(
                (
                    j
                    for j, h in enumerate(columns)
                    if h
                    in ("descripcion", "nombre", "producto", "concepto", "articulo")
                ),
                None,
            )
            pr = next((j for j, h in enumerate(columns) if h == "presencia"), None)
            continue
        if not any(x.strip() for x in row):
            continue
        if pr is not None:
            presence = flat(row[pr].removeprefix("!formula:")) if len(row) > pr else ""
            if presence == "solo en sae":
                continue
            if presence not in ("en ambos", "solo en vemsi", "vemsi"):
                raise ValueError(
                    "No se confirmó la presencia en VEMSI. Usa la exportación de productos."
                )
        code = (row[ci] if len(row) > ci else "").strip().upper()
        if code.startswith("!NUMERIC:"):
            raise ValueError(
                f"Fila {i}. Convierte la columna Código a texto para conservar ceros."
            )
        if not CODE.fullmatch(code):
            raise ValueError(f"Código no válido en fila {i}. Revisa el archivo.")
        desc = row[di].strip() if di is not None and di < len(row) else ""
        if desc.startswith("!"):
            desc = ""
        desc = "".join(c for c in desc if c.isprintable())[:200]
        if code in out and out[code] != desc:
            raise ValueError(f"Fila {i}. El código {code} tiene dos descripciones.")
        out[code] = desc
    if not out:
        raise ValueError("Falta una columna Código o SKU con datos en la primera hoja.")
    return out


def sheet(template, title, rows, end):
    a, b = template.split('<x:row r="4"', 1)
    _, tail = b.split("</x:sheetData>", 1)
    a = a.replace("Inventario físico · periodo y proyecto", escape(title))
    body = []
    for i, row in enumerate(rows, 4):
        cells = []
        for j, x in enumerate(row):
            addr = chr(65 + j) + str(i)
            if isinstance(x, int):
                cells.append(f'<x:c r="{addr}" s="11" t="n"><x:v>{x}</x:v></x:c>')
            elif x is not None:
                cells.append(
                    f'<x:c r="{addr}" s="11" t="inlineStr"><x:is><x:t xml:space="preserve">{escape(str(x))}</x:t></x:is></x:c>'
                )
        body.append(
            f'<x:row r="{i}" ht="21" customHeight="1">' + "".join(cells) + "</x:row>"
        )
    return (
        a
        + "".join(body)
        + '</x:sheetData><x:autoFilter ref="A3:'
        + end
        + str(len(rows) + 3)
        + '"/>'
        + tail
    )


def xlsx(template, sub, counts, events):
    out = io.BytesIO()
    with (
        zipfile.ZipFile(template) as src,
        zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=2) as dest,
    ):
        for k in src.namelist():
            d = src.read(k)
            if k == "xl/worksheets/sheet1.xml":
                d = sheet(d.decode(), sub, counts, "F").encode()
            if k == "xl/worksheets/sheet2.xml":
                d = sheet(d.decode(), sub, events, "H").encode()
            dest.writestr(k, d)
    return out.getvalue()
