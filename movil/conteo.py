"""Reconocimiento de dictados y archivos del inventario. No depende de la interfaz ni de VEMSI."""

import csv
import io
import json
import posixpath
import re
import unicodedata
import zipfile
from pathlib import Path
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


def load_alias_families(path=None):
    """Editable local data: no expressions, duplicate aliases, or unbounded file."""
    source = Path(path) if path is not None else Path(__file__).with_name("familias_catalogo.json")
    def pairs(rows):
        result = {}
        for k, v in rows:
            if k in result:
                raise ValueError("La configuración de familias contiene claves repetidas.")
            result[k] = v
        return result
    try:
        with source.open("rb") as f:
            raw = f.read(32769)
        if not 1 <= len(raw) <= 32768:
            raise ValueError("La configuración de familias excede el tamaño permitido.")
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=pairs)
    except (OSError, UnicodeError, RecursionError) as exc:
        raise ValueError("No se pudo leer la configuración de familias.") from exc
    if not isinstance(data, dict) or not 1 <= len(data) <= 24:
        raise ValueError("Configura entre 1 y 24 familias.")
    ownership = set()
    out = {}
    for key, config in data.items():
        if (not re.fullmatch(r"[a-z][a-z0-9_-]{0,29}", key) or not isinstance(config, dict) or
                set(config) != {"label", "aliases", "exclude_before"}):
            raise ValueError("Formato inválido para una familia.")
        label = config["label"]
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 60 or not label.isprintable():
            raise ValueError("Nombre de familia no válido.")
        def terms(values, *, allow_empty=False):
            if not isinstance(values, list) or not (0 if allow_empty else 1) <= len(values) <= 48:
                raise ValueError("Usa una lista de términos de familia.")
            out = []
            for item in values:
                if not isinstance(item, str) or not re.fullmatch(r"[a-z0-9]+", flat(item)) or len(item) > 32:
                    raise ValueError("Cada término de familia debe ser una sola palabra.")
                value = flat(item)
                if value in out:
                    raise ValueError("Término de familia repetido.")
                out.append(value)
            return tuple(out)
        aliases = terms(config["aliases"])
        if ownership.intersection(aliases):
            raise ValueError("Un alias debe pertenecer a una sola familia.")
        ownership.update(aliases)
        out[key] = {"label":label.strip(), "aliases":aliases,
                    "exclude_before":terms(config["exclude_before"], allow_empty=True)}
    return out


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


CODE_HEADERS = frozenset(("codigo", "sku", "clave", "codigodelproducto",
                          "codigoproducto", "codigodeproducto", "clavearticulo",
                          "codigodelarticulo"))


def catalog_header(row):
    return [i for i, value in enumerate(row) if header(value) in CODE_HEADERS]


def read_excel(raw, requested_sheet=None):
    # Only static data. Resolve worksheet order from local workbook relations.
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = set(z.namelist())
        if (len(names) != len(z.infolist()) or len(names) > 500
                or sum(i.file_size for i in z.infolist()) > 48_000_000):
            raise ValueError("Libro demasiado grande o con entradas repetidas.")

        def xml(k):
            data = z.read(k)
            if re.search(br"<!DOCTYPE|<!ENTITY", data.replace(b"\x00", b""), re.I):
                raise ValueError("Libro no admitido.")
            return ET.fromstring(data)

        strings = []
        if "xl/sharedStrings.xml" in names:
            strings = [
                "".join(t.text or "" for t in n.findall(".//{*}t"))
                for n in xml("xl/sharedStrings.xml")
            ]

        def cells(row):
            out = [""] * 256
            for c in row.findall("{*}c"):
                match = re.fullmatch(r"([A-Z]{1,3})[1-9][0-9]{0,6}", c.get("r", ""))
                if not match:
                    continue
                col = 0
                for character in match[1]:
                    col = 26 * col + ord(character) - 64
                if not 1 <= col <= len(out):
                    continue
                typ = c.get("t", "n")
                v = c.findtext("{*}v", "")
                if c.find("{*}f") is not None:
                    v = "!formula:" + str(v)
                elif typ == "s":
                    if not re.fullmatch(r"[0-9]{1,9}", v) or int(v) >= len(strings):
                        raise ValueError("El libro contiene una referencia de texto inválida.")
                    v = strings[int(v)]
                elif typ == "inlineStr":
                    v = "".join(t.text or "" for t in c.findall(".//{*}t"))
                elif typ == "n" and v:
                    v = "!numeric:" + v
                elif typ not in ("str", "n"):
                    v = "!invalid"
                out[col - 1] = v
            return out

        order = []
        if {"xl/workbook.xml", "xl/_rels/workbook.xml.rels"} <= names:
            relationships = {}
            for r in xml("xl/_rels/workbook.xml.rels").findall("{*}Relationship"):
                if r.get("TargetMode") == "External" or not (r.get("Type") or "").endswith("/worksheet"):
                    continue
                target = r.get("Target", "")
                resolved = posixpath.normpath(target.lstrip("/") if target.startswith("/")
                                               else posixpath.join("xl", target))
                if re.fullmatch(r"xl/worksheets/[^/]+\.xml", resolved) and resolved in names:
                    relationships[r.get("Id")] = resolved
            for sh in xml("xl/workbook.xml").findall(".//{*}sheet"):
                if sh.get("state", "visible") != "visible":
                    continue
                rid = next((v for k, v in sh.attrib.items() if k.endswith("}id")), "")
                if rid in relationships:
                    order.append((sh.get("name", ""), relationships[rid]))
        else:
            order = [(Path(k).stem, k) for k in sorted(
                (k for k in names if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", k)),
                key=lambda k: int(re.search(r"([0-9]+)\.xml$", k)[1]))]
        if len(order) > 32:
            raise ValueError("El libro tiene más de 32 hojas; conserva solo la hoja del catálogo.")
        if requested_sheet is not None:
            order = [record for record in order if record[0] == requested_sheet]
            if len(order) != 1:
                raise ValueError("La hoja solicitada no existe, no es visible o no es única.")
        for _, path in order:
            rows = iter(xml(path).findall(".//{*}sheetData/{*}row"))
            for row_number, row in enumerate(rows, 1):
                values = cells(row)
                if catalog_header(values):
                    yield values
                    for next_row in rows:
                        yield cells(next_row)
                    return
                if row_number >= 16:
                    break


def csv_catalog_rows(raw):
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        doc = raw.decode("utf-16")
    else:
        try:
            doc = raw.decode("utf-8-sig")
        except UnicodeError:
            doc = raw.decode("cp1252")
    if "\x00" in doc:
        raise ValueError("Usa CSV UTF-8, CSV Unicode o un libro XLSX.")
    choices = []
    for delimiter in (",", ";", "\t"):
        reader = csv.reader(io.StringIO(doc, newline=""), delimiter=delimiter, strict=True)
        try:
            for i, row in enumerate(reader, 1):
                if catalog_header(row):
                    choices.append((len(row), i, delimiter))
                    break
                if i >= 16:
                    break
        except csv.Error:
            continue
    if not choices:
        raise ValueError("Falta una columna Código o SKU en el CSV.")
    best = max(choices, key=lambda q: (q[0], -q[1]))
    try:
        yield from csv.reader(io.StringIO(doc, newline=""), delimiter=best[2], strict=True)
    except csv.Error as exc:
        raise ValueError("El CSV tiene delimitadores o comillas no válidos.") from exc


def load_catalog_details(raw, *, sheet=None, ignore_presence=False, theoretical=False):
    if not 0 < len(raw) <= 5_000_000:
        raise ValueError("Usa un archivo de hasta 5 MB.")
    if type(ignore_presence) is not bool or type(theoretical) is not bool:
        raise ValueError("Las opciones de importación deben ser booleanas.")
    if sheet is not None and (not isinstance(sheet, str) or not sheet.strip() or len(sheet) > 31 or not sheet.isprintable()):
        raise ValueError("Indica el nombre exacto de la hoja.")
    if raw.startswith(b"PK"):
        rows = read_excel(raw, sheet)
    else:
        if sheet is not None:
            raise ValueError("La selección de hoja es solo para libros XLSX.")
        rows = csv_catalog_rows(raw)
    ci = None
    di = None
    pr = None
    th = None
    out = {}
    baseline = {}
    for i, row in enumerate(rows, 1):
        if i > 40000:
            raise ValueError("El catálogo supera 40 mil filas.")
        if ci is None:
            columns = [header(x) for x in row]
            codes = catalog_header(row)
            if len(codes) > 1:
                raise ValueError("Hay más de una columna Código o SKU; conserva solo la autorizada.")
            ci = codes[0] if codes else None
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
            if theoretical:
                ths = [j for j,h in enumerate(columns) if h in
                       {"existenciateorica","existenciasteoricas","stockteorico",
                        "existenciavemsi","existenciasvemsi","stockvemsi"}]
                if len(ths) != 1:
                    raise ValueError("Usa una sola columna de Existencia teórica o Existencias VEMSI.")
                th = ths[0]
            continue
        if not any(x.strip() for x in row):
            continue
        if pr is not None and not ignore_presence:
            presence = flat(row[pr].removeprefix("!formula:")) if len(row) > pr else ""
            if presence == "solo en sae":
                continue
            if presence not in ("en ambos", "solo en vemsi", "vemsi"):
                raise ValueError(
                    f"Fila {i}. No se confirmó Presencia en VEMSI. Corrige la columna o elige Ignorar presencia conscientemente."
                )
        code = (row[ci] if len(row) > ci else "").strip().upper()
        if code.startswith("!NUMERIC:"):
            raise ValueError(
                f"Fila {i}. Convierte la columna Código a texto para conservar ceros."
            )
        if not CODE.fullmatch(code):
            raise ValueError(f"Código no válido en fila {i}. Revisa el archivo.")
        desc = row[di].strip() if di is not None and di < len(row) else ""
        if desc.startswith(("!formula:", "!numeric:")):
            desc = ""
        desc = "".join(c for c in desc if c.isprintable())[:200]
        if code in out and out[code] != desc:
            raise ValueError(f"Fila {i}. El código {code} tiene dos descripciones.")
        out[code] = desc
        if th is not None and th < len(row) and (v := row[th].strip()):
            if v.startswith("!numeric:"):
                v = v.removeprefix("!numeric:")
                if re.fullmatch(r"-?[0-9]{1,9}\.0+", v):
                    v = v.split(".", 1)[0]
            if not re.fullmatch(r"-?[0-9]{1,9}", v):
                raise ValueError(f"Fila {i}. La existencia teórica debe ser un entero estático.")
            n = int(v)
            if code in baseline and baseline[code] != n:
                raise ValueError(f"Fila {i}. El código {code} tiene dos existencias teóricas.")
            baseline[code] = n
    if not out:
        raise ValueError("Falta una columna Código o SKU con datos en una hoja visible.")
    if theoretical and not baseline:
        raise ValueError("No hay existencias teóricas con valores en la hoja.")
    return out, baseline


def load_catalog(raw):
    return load_catalog_details(raw)[0]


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


RECONCILIATION_SCHEMA = "nucleo.inventario.conciliacion.v1"
RECONCILIATION_COLUMNS = ("sku", "descripcion", "existencia_teorica", "conteo_fisico",
                          "diferencia", "estado", "ubicaciones_contadas")
RECONCILIATION_UNIT = "pieza"
RECONCILIATION_SCOPE = "total_por_codigo_en_todas_las_ubicaciones"


def spreadsheet_text(value):
    if not isinstance(value, str):
        return value
    # Prefix text with an apostrophe only if a spreadsheet could infer a formula.
    # Numeric quantities (including negative values) remain numeric.
    probe = value.lstrip()
    if value.startswith(("\t", "\r", "\n")) or probe.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")):
        return "'" + value
    return value


def reconciliation_csv(rows, source):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(("esquema", "unidad", "alcance", "fuente_teorica") + RECONCILIATION_COLUMNS)
    for row in rows:
        values = (RECONCILIATION_SCHEMA, RECONCILIATION_UNIT, RECONCILIATION_SCOPE,
                  source, *row)
        writer.writerow(tuple(spreadsheet_text(v) for v in values))
    return out.getvalue().encode("utf-8-sig")


def reconciliation_json(rows, source):
    return json.dumps({
        "esquema": RECONCILIATION_SCHEMA,
        "unidad": RECONCILIATION_UNIT,
        "alcance": RECONCILIATION_SCOPE,
        "fuente_teorica": source,
        "filas": [dict(zip(RECONCILIATION_COLUMNS, row, strict=True)) for row in rows],
    }, ensure_ascii=False, separators=(",", ":")).encode()


def reconciliation_sheet(caption, rows):
    headings = ("Código", "Descripción", "Existencia teórica (corte)",
                "Conteo físico total", "Diferencia física - teórica", "Estado", "Ubicaciones contadas")
    title = '<x:row r="1"><x:c r="A1" t="inlineStr"><x:is><x:t>Inventario físico · periodo y proyecto</x:t></x:is></x:c></x:row>'
    header_cells = "".join(
        f'<x:c r="{chr(65+i)}3" t="inlineStr"><x:is><x:t>{escape(value)}</x:t></x:is></x:c>'
        for i, value in enumerate(headings)
    )
    skeleton = (
        '<x:worksheet xmlns:x="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<x:cols><x:col min="1" max="1" width="21" customWidth="1"/>'
        '<x:col min="2" max="2" width="45" customWidth="1"/>'
        '<x:col min="3" max="7" width="28" customWidth="1"/></x:cols>'
        '<x:sheetData>' + title + '<x:row r="3">' + header_cells +
        '</x:row><x:row r="4"/></x:sheetData></x:worksheet>'
    )
    return sheet(skeleton, caption, rows, "G").encode()


def xlsx(template, sub, counts, events, reconciliation=None):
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
            if reconciliation:
                sid = 'rReconciliacion'
                if k == "xl/workbook.xml":
                    d = d.replace(b"</x:sheets>", (
                        '<x:sheet name="Conciliación" sheetId="3" r:id="' + sid +
                        '" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/></x:sheets>'
                    ).encode())
                elif k == "xl/_rels/workbook.xml.rels":
                    d = d.replace(b"</Relationships>", (
                        '<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                        'Target="/xl/worksheets/sheet3.xml" Id="' + sid + '"/></Relationships>'
                    ).encode())
                elif k == "[Content_Types].xml":
                    d = d.replace(b"</Types>", (
                        '<Override PartName="/xl/worksheets/sheet3.xml" '
                        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
                    ).encode())
            dest.writestr(k, d)
        if reconciliation:
            dest.writestr("xl/worksheets/sheet3.xml", reconciliation_sheet(sub, reconciliation))
    return out.getvalue()
