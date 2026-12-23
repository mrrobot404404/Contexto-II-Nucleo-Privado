"""Diálogo de bodega. Esta operación propone una sola partida. Nunca escribe en SQLite."""

import re
import time
from .conteo import flat, number, DIGITS, code_candidates, load_alias_families
from .busqueda_contexto import in_family

DIGITS_RE = r"(?:cero|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve)"
FILLER = set(
    (
        "no oye hola mira tengo tenemos hay son los las este esta estos estas esas esos otro otra otros otras "
        "ahora ya tambien uno una unos unas un y pues el la de del en por para al que necesito quiero "
        "me busca buscar muestra dame numero clave codigo referencia contiene contienen empieza comienza inicia final terminan termina acabado terminacion "
        "con es modelo tipo digamos ver a favor se cual seria solo aqui va tengo sigue siguiente"
    ).split()
)
YES = {
    "si",
    "correcto",
    "confirmo",
    "confirmar",
    "ese",
    "esa",
    "afirmativo",
    "asi es",
    "exacto",
    "si ese",
    "si esa",
    "guardalo",
    "guardar",
    "si correcto",
}
OPTIONS = {"uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5}
EXPIRES = 240


def clean(text):
    t = flat(text)
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)
    return re.sub(r"\s+", " ", re.sub(r"[,;:¡!¿?]", " ", t)).strip(" .")


def amount(t):
    """Devuelve (cantidad, verbo, afirmación) sin hacer números de códigos parciales."""
    yes = bool(re.match(r"^(si|correcto|confirmo|ese|esa)\s+", t))
    t = re.sub(r"^(si|correcto|confirmo|ese|esa)\s+", "", t)
    t = re.sub(r"^(?:por favor |me |le )", "", t)
    match = re.fullmatch(
        r"(?:(agrega(?:le)?|anade(?:le)?|suma(?:le|r)?|pon(?:le)?|son|anota|registra|corrige|corregir|cantidad|cuenta|mete(?:le)?|tengo|guarda)\s+)?(.+?)(?: piezas?| unidades?)?(?: por favor)?",
        t,
    )
    if not match:
        return None, "", yes
    verb = match[1] or ""
    val = match[2]
    if re.fullmatch(r"0[0-9]+", val) or re.fullmatch(r"cero\s+.+", val):
        return None, verb, yes
    return number(val), verb, yes


def parts(t):
    t = clean(t)
    t = re.sub(r"\bacelerator\b", "acelerador", t)
    t = re.sub(r"\b(?:cloch|cluth|clutch|embrague)\b", "clutch", t)
    t = re.sub(r"\b(?:efe\s+te|f\s+t)\b", "ft", t)
    t = re.sub(r"\b(ft|dt|ws|dm|at|rt|ds)\s+(?:ciento cincuenta|150)\b", r"\g<1>150", t)
    t = re.sub(
        r"\b([a-z]{1,4})[\s-]+([1-9]\d{1,3})\b",
        lambda m: (
            m[1] + m[2] if m[1] in ("ft", "dt", "ws", "dm", "at", "rt", "ds") else m[0]
        ),
        t,
    )
    t = re.sub(
        r"\b" + DIGITS_RE + r"(?:\s+" + DIGITS_RE + r")+\b",
        lambda m: "".join(DIGITS[w] for w in m[0].split()),
        t,
    )
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)*", t)


def form(k):
    return k[:-1] if len(k) > 4 and k.endswith("s") else k


def speak_sku(code):
    return " ".join(
        "guion" if ch == "-" else "punto" if ch == "." else ch for ch in code
    )


def converse(m, req):
    """La sugerencia del modelo es informativa y no cambia el orden ni el SKU."""
    with m.lock:
        result = resolve(m, req)
        info = result.pop("_suggest", None)
    if not info:
        return result
    from .busqueda_contexto import rerank

    key, seen, query = info
    allowed = result["options"]
    proposed = rerank(
        m.catalog_model, query, allowed, runner=getattr(m, "catalog_runner", None)
    )
    with m.lock:
        if (
            m._bodega.get(key, {}).get("at") != seen
            or m.project(key[1])["revision"] != key[3]
        ):
            return {"say": "Cambió la consulta. Repite la referencia."}
        if proposed and proposed[0] in allowed:
            index = allowed.index(proposed[0]) + 1
            result["say"] = (
                f"IA local sugiere la opción {index}. Di opción y número para elegir."
            )
            result["engine"] = "ollama"
        m._bodega[key]["message"] = result["say"]
        return result


def resolve(m, req):
    from .mesa import uid, txt

    p = req.get("p")
    sid = uid(req.get("dialog"))
    raw = req.get("texts")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 5:
        raise ValueError("Repite la frase.")
    t = clean(txt(raw[0], 180))
    zone = txt(req.get("zone", ""), 50, True).upper()
    pr = m.project(p)
    if not pr or pr["kind"] != "inventario":
        raise ValueError("Abre un inventario.")
    key = (sid, p, zone, pr["revision"], bool(req.get("remote")))
    ts = time.monotonic()
    sessions = getattr(m, "_bodega", {})
    sessions = {k: v for k, v in sessions.items() if k[0] != sid or k == key}
    sessions = {k: v for k, v in sessions.items() if ts - v["at"] < EXPIRES}
    m._bodega = sessions
    state = sessions.get(key, {})
    if len(sessions) >= 32 and key not in sessions:
        sessions.pop(min(sessions, key=lambda k: sessions[k]["at"]))

    def answer(message, ctx=None, **extra):
        if ctx is None:
            sessions.pop(key, None)
        else:
            ctx["at"] = ts
            ctx["message"] = message
            sessions[key] = ctx
        return {"say": message, "familia": (ctx or {}).get("label", ""), **extra}

    if t in (
        "pausa",
        "paramos",
        "detente",
        "fin del dictado",
        "silencio",
        "detener",
        "detener dictado",
        "terminar",
        "parar",
    ):
        return answer("En pausa.", stop=True)
    if t in (
        "no",
        "cancelar",
        "cancela",
        "cancelar conteo",
        "olvida",
        "quitar filtro",
        "reiniciar",
        "otra familia",
        "limpiar",
    ):
        return answer("Cancelado.")
    if t == "repetir" and state:
        return answer(state["message"], state)
    if t in ("total", "cuantas piezas", "cuanto llevo"):
        total = m.db.execute(
            "select coalesce(sum(total),0) from stock where p=?", (p,)
        ).fetchone()[0]
        return answer(f"{total} piezas.", state)
    rows = dict(
        m.db.execute(
            "select code,description from products where p=? order by code", (p,)
        )
    )
    if not rows:
        return answer("Falta el catálogo.")
    family_path = m.root / "familias_catalogo.json"
    families = load_alias_families(
        family_path if family_path.is_file() else m.src / "familias_catalogo.json"
    )
    if not any("chicote" in f["aliases"] for f in families.values()):
        families["chicote"] = {
            "label": "Chicotes",
            "aliases": ("chicote", "chicotes"),
            "exclude_before": ("soporte", "guia", "lubricante", "funda", "abrazadera"),
        }
    stage = state.get("stage")
    sku = state.get("sku")
    family = state.get("family", "")
    if family not in families:
        family = ""

    def base(f):
        return {"family": f, "label": families[f]["label"] if f else ""}

    def selected(c, f):
        ctx = dict(base(f), sku=c, stage="confirm")
        return answer(
            f"{speak_sku(c)}. ¿Confirmas?",
            ctx,
            code=c,
            description=rows[c],
            zone=zone,
            quantity=None,
            prior=None,
        )

    if not t:
        return answer("Repite.", state)
    if stage == "list" and re.match(
        r"^(?:oye )?(?:ayudame|recomienda(?:me)?|sugiere|cual me sirve|el que sirve para)\b",
        t,
    ):
        if state.get("total", 0) > len(state["choice"]):
            return answer("Hay más de cinco. Dime el tipo o el modelo.", state)
        choices = [dict(code=c, description=rows[c]) for c in state["choice"]]
        return answer(
            "Sin sugerencia de IA. Elige una opción.",
            state,
            options=choices,
            engine="catalogo",
            _suggest=(key, ts, t),
        )
    if t in (
        "todos",
        "todas",
        "guarda todos",
        "guarda todas",
        "agrega todos",
        "todos los chicotes",
    ) or re.search(r"\b(?:todos|todas|al grupo|por grupo)\b", t):
        return answer("Solo una referencia. ¿Cuál?", base(family))
    if t in ("no ese", "otra opcion", "no es ese", "cambiar codigo"):
        return answer("¿Qué referencia?", base(family))
    if stage in ("confirm", "quantity", "amount", "duplicate") and sku in rows:
        qty, verb, yes = amount(t)
        if stage == "duplicate" and t in (
            "sumar",
            "suma",
            "sumale",
            "agregar",
            "agrega",
            "corregir",
            "corrige",
            "reemplazar",
        ):
            qty = state["qty"]
            action = "Sumar" if t.startswith(("sum", "agreg")) else "Corregir"
        else:
            action = ""
        if t in YES:
            if stage == "amount":
                qty = state["qty"]
            elif stage == "duplicate":
                return answer("¿Sumar o corregir?", state)
            else:
                state["stage"] = "quantity"
                return answer("¿Cuántas piezas?", state)
        if qty is not None:
            alts = [
                amount(clean(x))[0]
                for x in raw[1:]
                if isinstance(x, str) and len(x) <= 180
            ]
            if any(v is not None and v != qty for v in alts) or any(
                clean(x) in ("no", "cancelar", "cancela", "pausa")
                for x in raw[1:]
                if isinstance(x, str)
            ):
                state["stage"] = "quantity"
                return answer("Oí dos cantidades. Repite.", state)
            if (
                t not in YES
                and not action
                and (
                    (stage == "confirm" and not yes)
                    or req.get("doubt") is True
                    or req.get("strict") is True
                )
            ):
                state.update(stage="amount", qty=qty)
                return answer(f"{speak_sku(sku)}, {qty}. ¿Confirmas?", state)
            read = m.call(
                dict(op="read", p=p, texts=[str(qty)], zone=zone, awaiting=sku)
            )
            if read["code"] != sku or read["quantity"] != qty:
                return answer("Repite la referencia.")
            if action and state["seq"] != read["seq"]:
                return answer("Cambió el conteo. Vuelve a buscar.")
            if read["prior"] is not None and not action:
                state.update(stage="duplicate", qty=qty, seq=read["seq"])
                return answer(f"Hay {read['prior']}. ¿Sumar {qty} o corregir?", state)
            return answer("Listo.", base(family), ready=read, action=action or "Conteo")
        if (
            (verb and verb != "tengo")
            or t.startswith(("menos ", "-"))
            or re.fullmatch(r"\d+\.\d+", t)
        ):
            if stage in ("amount", "duplicate"):
                state["stage"] = "quantity"
                state.pop("qty", None)
            return answer("Repite la cantidad entera.", state)
    if t in YES or t in ("sumar", "corregir", "guardar"):
        return answer("Elige una referencia.", state)
    if amount(t)[1] not in ("", "tengo", "son") or (
        stage == "list" and number(t) is not None and not t.startswith("0")
    ):
        return answer("Elige una referencia antes de indicar piezas.", state)
    choice = re.fullmatch(
        r"(?:(?:elijo|selecciona|elige|elegir|opcion|la opcion|numero|la|el)\s+)([1-5]|uno|una|dos|tres|cuatro|cinco)",
        t,
    )
    if choice and stage == "list":
        i = OPTIONS.get(choice[1], int(choice[1]) if choice[1].isdigit() else 0) - 1
        if 0 <= i < len(state["choice"]):
            return selected(state["choice"][i], family)
        return answer("Esa opción no aparece.", state)
    direct = code_candidates(re.sub(r"^(?:codigo|clave|sku) ", "", t), rows)
    if len(direct) == 1 and not (t.isdigit() and family):
        c = next(iter(direct))
        f = next((f for f in families if in_family(rows[c], f, families)), "")
        return selected(c, f)
    words = parts(t)
    lookup_motos = getattr(m, "lookup_motos", None)
    if lookup_motos is not None:
        term = " ".join(w for w in words if w not in FILLER)
        if term and len(term) <= 100:
            knowledge = lookup_motos(term, p)
            if knowledge["status"] == "unknown" and words and words[0] == "sprocket":
                knowledge = lookup_motos("sprocket", p)
            if knowledge["status"] == "ambiguous":
                labels = ", ".join(r["label"] for r in knowledge["matches"][:4])
                return answer(f"{labels}. Dime la pieza exacta o el código.")
            if knowledge["status"] == "matched" and knowledge["matches"][0]["id"] == "bateria":
                words = ["bateria"]
    explicit = [
        f
        for f in families
        if set(words) & set(families[f]["aliases"])
        and not set(words) & set(families[f]["exclude_before"])
    ]
    if len(explicit) > 1:
        return answer("Una familia a la vez.")
    if explicit:
        family = explicit[0]
    if family and set(words) & set(families[family]["exclude_before"]):
        family = ""
    alias = set(families[family]["aliases"]) if family else set()
    words = [w for w in words if w not in FILLER and w not in alias]
    suffix = next((k for k in words if k.isdigit()), "")
    if suffix:
        words.remove(suffix)
    if len(words) > 12:
        return answer("Di la referencia más corta.")
    match_kind = (
        "end"
        if set(t.split()) & {"termina", "terminan", "terminacion", "final", "acabado"}
        else ("start" if set(t.split()) & {"empieza", "comienza", "inicia"} else "any")
    )
    fresh = bool(explicit or suffix or "ahora" in t.split())
    if not fresh and stage == "list":
        suffix = state.get("suffix", "")
        match_kind = state.get("kind", "any")
        words = list(dict.fromkeys(state.get("words", []) + words))
    if not suffix and not words and not family:
        return answer("Dime el producto y las últimas cifras.")
    if not words and not suffix and family:
        return answer(
            f"{families[family]['label']}. ¿Qué terminación o modelo?", base(family)
        )
    if (
        suffix
        and not family
        and not words
        and number(t) is not None
        and not t.startswith("0")
    ):
        return answer("¿Qué producto?")
    matches = []
    for code, desc in rows.items():
        if family and not in_family(desc, family, families):
            continue
        clean_code = re.sub(r"[^a-z0-9]", "", flat(code))
        if suffix:
            if match_kind == "end" and not clean_code.endswith(suffix):
                continue
            if match_kind == "start" and not clean_code.startswith(suffix):
                continue
            if suffix not in clean_code:
                continue
        terms = parts(desc) + parts(code)
        variants = {form(k) for k in terms}
        if all(
            form(k) in variants or (len(k) >= 3 and k in clean_code and not k.isdigit())
            for k in words
        ):
            matches.append(code)
    if not matches:
        return answer("Sin coincidencia. Repite la referencia.", base(family))
    if len(matches) == 1:
        return selected(matches[0], family)
    if suffix:
        matches.sort(
            key=lambda c: (
                not c.endswith(suffix),
                not re.sub(r"[A-Z]+$", "", c).endswith(suffix),
                c,
            )
        )
    short = matches[:5]
    ctx = dict(
        base(family),
        stage="list",
        suffix=suffix,
        kind=match_kind,
        words=words,
        choice=short,
        total=len(matches),
    )
    labels = [re.sub(re.escape(c), " ", rows[c], flags=re.I) for c in short]
    common = set.intersection(*(set(parts(s)) for s in labels))
    names = []
    for c, label in zip(short, labels):
        specific = [
            w
            for w in parts(label)
            if w not in common and w not in FILLER and w != flat(c)
        ]
        names.append(" ".join(list(dict.fromkeys(specific))[:4]) or speak_sku(c))
    if len(set(names)) < len(names):
        names = [speak_sku(c) for c in short]
    spoken = (
        (
            f"{len(matches)} opciones. "
            + ". ".join(f"{i + 1}, {label}" for i, label in enumerate(names))
            + ". ¿Cuál?"
        )
        if len(matches) <= 3
        else f"{len(matches)} opciones. Dime tipo o modelo."
    )
    return answer(
        spoken,
        ctx,
        options=[dict(code=c, description=rows[c]) for c in short],
        total=len(matches),
    )
