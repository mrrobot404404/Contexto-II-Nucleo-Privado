"""Nodos versionados. Las fuentes son datos sin facultades ejecutivas."""

import hashlib
import json
import re
import unicodedata
from datetime import UTC, datetime
from uuid import UUID

KINDS = ("decision", "requisito", "procedimiento", "evidencia")
RELATIONS = ("depende_de", "sustituye_a", "demuestra", "contradice")
DEFAULT_PROJECT = {"budget": 0, "context_bytes": 12000}
SECRET = re.compile(
    r"(?i)(?:-----begin [a-z ]*private key|\bbearer\s+[\w.-]{8,}|\b(?:api[-_]?key|password|contraseña|token|secreto)\s*[:=]\s*\S+|\bsk-[a-z0-9_-]{16,})"
)


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def encode(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(
        value if isinstance(value, bytes) else encode(value)
    ).hexdigest()


def clean(text, limit, multiline=False):
    if not isinstance(text, str):
        raise ValueError("Se esperaba texto.")
    text = unicodedata.normalize("NFC", text.strip())
    text.encode("utf-8")
    if not 0 < len(text) <= limit or any(
        not c.isprintable() and not (multiline and c in "\r\n\t") for c in text
    ):
        raise ValueError(f"Escribe entre 1 y {limit} caracteres válidos.")
    if SECRET.search(text):
        raise ValueError("Se detectó una posible credencial. Usa solo datos ficticios.")
    return text


def uid(value):
    if not isinstance(value, str):
        raise ValueError("Folio no válido.")
    return str(UUID(value))


def project_config(body):
    if set(body) != {"project", "budget", "context_bytes"}:
        raise ValueError("Proyecto incompleto.")
    p = clean(body["project"], 120)
    budget, quota = body["budget"], body["context_bytes"]
    if (
        type(budget) is not int
        or not 0 <= budget <= 2**53 - 1
        or type(quota) is not int
        or not 0 <= quota <= 2**31 - 1
    ):
        raise ValueError("Usa centavos y bytes enteros no negativos.")
    return p, dict(budget=budget, context_bytes=quota)


def latest(nodes, p):
    return {n["id"]: n for n in nodes if n["project"] == p}


def active_nodes(nodes, p):
    current = latest(nodes, p)
    replaced = {
        link["id"]
        for n in current.values()
        if n["active"]
        for link in n["links"]
        if link["rel"] == "sustituye_a"
    }
    return {k: n for k, n in current.items() if n["active"] and k not in replaced}


def append_node(nodes, body):
    if not isinstance(body, dict) or set(body) != {
        "project",
        "id",
        "version",
        "kind",
        "title",
        "summary",
        "source",
        "revision",
        "active",
        "links",
    }:
        raise ValueError("Campos de contexto incompletos.")
    n = {
        k: clean(body[k], limit, k == "summary")
        for k, limit in [
            ("title", 120),
            ("project", 120),
            ("source", 240),
            ("revision", 80),
            ("summary", 3000),
        ]
    }
    n.update(
        id=uid(body["id"]),
        version=body["version"],
        kind=body["kind"],
        active=body["active"],
        links=[],
    )
    if (
        n["kind"] not in KINDS
        or type(n["active"]) is not bool
        or type(n["version"]) is not int
        or not isinstance(body["links"], list)
        or len(body["links"]) > 24
    ):
        raise ValueError("Tipo, versión o relaciones no válidas.")
    own = latest(nodes, n["project"])
    if any(x["id"] == n["id"] and x["project"] != n["project"] for x in nodes):
        raise ValueError("Nodo de otro proyecto.")
    for link in body["links"]:
        if (
            not isinstance(link, dict)
            or set(link) != {"id", "rel"}
            or link["rel"] not in RELATIONS
        ):
            raise ValueError("Relación inválida.")
        target = uid(link["id"])
        if (
            target not in own
            or target == n["id"]
            or any(x["id"] == target for x in n["links"])
        ):
            raise ValueError("Destino repetido, propio o fuera del proyecto.")
        n["links"].append(dict(id=target, rel=link["rel"]))
    prior = own.get(n["id"])
    if prior == n:
        return
    if n["version"] != (prior["version"] + 1 if prior else 1):
        raise ValueError("La versión cambió. Vuelve a abrir el nodo.")
    own[n["id"]] = n
    for rel in ["depende_de", "sustituye_a"]:
        pending = [n["id"]]
        seen = set()
        while pending:
            key = pending.pop()
            if key in seen:
                continue
            seen.add(key)
            for edge in own[key]["links"]:
                if edge["rel"] != rel:
                    continue
                if edge["id"] == n["id"]:
                    raise ValueError("La relación formaría un ciclo.")
                pending.append(edge["id"])
    nodes.append(n)


def tokens(text):
    return set(re.findall(r"\w{3,}", text.casefold()))


def select(db, task):
    p = task["project"]
    quota = db["projects"][p]["context_bytes"]
    available = active_nodes(db["nodes"], p)
    required = set(task.get("nodes", []))
    if task["role"] in ("visual", "faro", "faro_ia", "faro_visual", "plan_visual"):
        if required:
            raise ValueError("Este ensayo usa únicamente su fuente fija.")
        return []
    required.update(k for k, n in available.items() if n["kind"] == "decision")

    def closure(keys):
        picked = set(keys)
        todo = list(keys)
        while todo:
            k = todo.pop()
            if k not in available:
                raise ValueError("Falta un nodo vigente del proyecto.")
            for edge in available[k]["links"]:
                if edge["rel"] == "depende_de" and edge["id"] not in picked:
                    picked.add(edge["id"])
                    todo.append(edge["id"])
        return picked

    def bundle(keys):
        return [available[k] for k in sorted(keys)]

    chosen = closure(required)
    if chosen and len(encode(bundle(chosen))) > quota:
        raise ValueError("Las decisiones y dependencias exceden la cuota de contexto.")
    words = tokens(task["text"])
    hits = sorted(
        (
            (-len(words & tokens(n["title"] + " " + n["summary"])), k)
            for k, n in available.items()
            if k not in chosen
        )
    )
    for score, k in hits[:5]:
        if not score:
            break
        try:
            proposed = closure(chosen | {k})
        except ValueError:
            continue
        if len(encode(bundle(proposed))) <= quota:
            chosen = proposed
    if any(
        e["rel"] == "contradice" and e["id"] in chosen
        for n in bundle(chosen)
        for e in n["links"]
    ):
        raise ValueError("Hay fuentes contradictorias en el contexto.")
    return bundle(chosen)


def export_nodes(db, p):
    if p not in db["projects"]:
        raise ValueError("Proyecto desconocido.")
    rows = [n for n in db["nodes"] if n["project"] == p]
    return (
        b"\n".join(
            [
                encode(
                    dict(
                        schema="nucleo.contexto.v1",
                        project=p,
                        count=len(rows),
                        sha256=digest(rows),
                        classification="ficticio",
                        scope="proyecto",
                    )
                )
            ]
            + [encode(n) for n in rows]
        )
        + b"\n"
    )
