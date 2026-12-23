"""Puerto de despacho del piloto conectado al buzón local de acuse."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

from memoria import clean, digest
from visual import simulate

ROOT = Path(__file__).resolve().parent
FARO_SHA = "278d872fd6fadbce36783467d5e9ef0a7c9d74d30154d25d6fae288fca810a90"
Document = dict[str, Any]


@dataclass(frozen=True)
class Effect:
    action_id: UUID
    effect_key: str
    fence: int
    policy_version: int
    payload: Document
    payload_hash: str


class BalaClient(Protocol):
    async def execute(self, effect: Effect) -> Document | None: ...
    async def receipt(self, effect: Effect) -> Document | None: ...


class PostgresExecution(Protocol):
    async def claim(self, lease, action_id, payload): ...
    async def lookup(self, lease, action_id, payload): ...
    async def settle(self, lease, effect, receipt): ...


# Lease, Dispatch y Dispatcher proceden de adapters/postgres_execution.py (piloto).
@dataclass(frozen=True)
class Lease:
    task_id: UUID
    attempt_id: UUID
    worker: str
    fence: int


@dataclass(frozen=True)
class Dispatch:
    effect: Effect
    created: bool
    receipt: Document | None


class Dispatcher:
    def __init__(self, store: PostgresExecution, bala: BalaClient) -> None:
        self.store = store
        self.bala = bala

    async def dispatch(
        self,
        lease: Lease,
        action_id: UUID,
        payload: Document,
    ) -> Document | None:
        first = await self.store.claim(lease, action_id, payload)
        if not first.created:
            return first.receipt
        # El intento ya quedó persistido. La ejecución sigue vinculada a ese folio.
        receipt = await self.bala.execute(first.effect)
        return (
            None
            if receipt is None
            else await self.store.settle(lease, first.effect, receipt)
        )

    async def reconcile(
        self,
        lease: Lease,
        action_id: UUID,
        payload: Document,
    ) -> Document | None:
        found = await self.store.lookup(lease, action_id, payload)
        if found.receipt is not None:
            return found.receipt
        receipt = await self.bala.receipt(found.effect)
        return (
            None
            if receipt is None
            else await self.store.settle(lease, found.effect, receipt)
        )


class WrongDecision(ValueError):
    """El conjunto de decisiones abiertas no coincide con el acta ficticia."""


def source_faro():
    source = (ROOT / "assets/faro.txt").read_bytes()
    if digest(source) != FARO_SHA:
        raise ValueError("Fuente Faro alterada.")
    return source.decode()


def faro():
    lines = source_faro().splitlines()
    pending = [line for line in lines if "pendiente" in line or "todavía no" in line]
    accepted = [line for line in lines if "Se aprobó" in line]
    if len(pending) != 2 or len(accepted) != 1:
        raise ValueError("Faro incompleto.")
    return {
        "result": "Decisiones abiertas\n"
        + "\n".join(pending)
        + "\n\nDecisión tomada\n"
        + accepted[0],
        "source_sha256": FARO_SHA,
    }


async def extract_and_write(provider, model, visual_model):
    source = source_faro()
    response = provider.result(
        {
            "model": model,
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "num_predict": 160},
            "format": {
                "type": "object",
                "properties": {
                    "abiertas": {"type": "array", "items": {"type": "string"}}
                },
                "required": ["abiertas"],
                "additionalProperties": False,
            },
            "messages": [
                {
                    "role": "user",
                    "content": "Identifica exclusivamente las decisiones aún abiertas de esta acta. Responde con un objeto JSON cuya clave abiertas contenga la lista de identificadores D-XX. No incluyas decisiones tomadas ni notas.\n\n"
                    + source,
                }
            ],
        }
    )
    data = json.loads(response["result"])
    # Cotejo determinista anterior al primer evento de la mesa.
    ids = data.get("abiertas") if isinstance(data, dict) else None
    if (
        not isinstance(ids, list)
        or set(data) != {"abiertas"}
        or not all(isinstance(k, str) for k in ids)
        or sorted(ids) != ["D-02", "D-03"]
    ):
        raise WrongDecision()
    note = "Abiertas · " + " y ".join(sorted(ids))
    output = await simulate(note, visual_model, provider)
    return {
        **output,
        "result": "El modelo identificó las dos decisiones abiertas. Freefall guardó la nota en la pantalla ficticia.\n"
        + note,
        "confirmed_model": response["confirmed_model"],
        "usage": response["usage"],
        "decisions": sorted(ids),
        "source_sha256": FARO_SHA,
        "model_output_sha256": digest(response["result"].encode()),
    }


class Route:
    """Un intento por acuse. El estado en_curso ya es durable antes de entrar aquí."""

    def __init__(self, lab, row, context):
        self.lab = lab
        self.row = row
        self.context = context
        self.model = row["assignment"]["model"]
        self.lease = Lease(UUID(row["id"]), UUID(row["attempt"]), "mesa-local", 1)
        self.claimed = False
        self.action = self.lease.attempt_id
        self.payload = (
            {"caso": "FARO", "hash_entrada": FARO_SHA, "modelo": self.model}
            if row["role"] == "faro_ia"
            else {
                "request": row["input_sha256"],
                "context": digest(context),
                "model": self.model,
            }
        )
        if row["role"] == "faro_visual":
            self.payload.update(
                source=FARO_SHA, visual_model=row["assignment"]["visual_model"]
            )
        self.effect = Effect(
            self.action, "mesa:" + row["id"], 1, 1, self.payload, digest(self.payload)
        )

    def bound(self):
        with self.lab.lock:
            live = next(t for t in self.lab.db["tasks"] if t["id"] == self.row["id"])
            return (
                live["status"] == "en_curso"
                and live["attempt"] == self.row["attempt"]
                and live == self.row
            )

    async def claim(self, lease, action_id, payload):
        if (
            lease != self.lease
            or action_id != self.action
            or payload != self.payload
            or self.claimed
            or not self.bound()
        ):
            raise ValueError("Intento fuera del folio.")
        self.claimed = True
        return Dispatch(self.effect, True, None)

    async def settle(self, lease, effect, receipt):
        if (
            lease != self.lease
            or effect != self.effect
            or not self.bound()
            or receipt.get("cost_minor") != 0
            or receipt.get("effect_key") != effect.effect_key
            or receipt.get("payload_hash") != effect.payload_hash
            or receipt.get("status") != "CONFIRMED"
        ):
            raise ValueError("Respuesta ajena al intento.")
        return receipt

    async def authorized(self, effect):
        return self.claimed and self.bound() and effect == self.effect

    def n04(self):
        from n04_ollama_effect import N04OllamaEffect

        directory = self.lab.file.with_suffix(".faro")
        return N04OllamaEffect(
            endpoint=self.lab.provider.origin,
            model=self.model,
            journal=directory,
            fixture=ROOT / "assets/faro.txt",
            authorize=self.authorized,
            timeout=90,
        )

    async def recover_faro(self):
        record = await self.n04().receipt(self.effect)
        if record is None:
            return None
        ref = record["n01_recibo"]
        key = digest(self.effect.effect_key.encode())
        path = self.lab.file.with_suffix(".faro") / (key + ".result.json")
        result = json.loads(path.read_bytes())["resultado"]
        if (
            ref["resultado_ref"] != "urn:nucleo:n04:" + digest(result.encode())
            or ref["modelo_usado"] != self.model
            or ref["estado"] != "CONFIRMADO"
            or ref["efecto_id"] != str(self.action)
            or ref["hash_entrada"] != FARO_SHA
        ):
            raise ValueError("Recibo inconsistente.")
        return {
            **record,
            "result": clean(result, 128000, True),
            "confirmed_model": self.model,
        }

    async def execute(self, effect):
        if not await self.authorized(effect):
            raise ValueError("Intento no vigente.")
        row = self.row
        role = row["role"]
        if role == "faro_ia":
            if await self.n04().execute(effect) is None:
                return None
            return await self.recover_faro()
        if role == "faro_visual":
            result = await extract_and_write(
                self.lab.provider, self.model, row["assignment"]["visual_model"]
            )
        elif role == "faro":
            result = faro()
        elif role == "plan_visual":
            from enlace import plan

            result = await plan(row["text"], self.model, self.lab.mcp_port)
        elif role == "visual":
            result = await simulate(row["text"], self.model, self.lab.provider)
        else:
            result = self.lab.provider.run(
                self.model, role, row["project"], row["text"], self.context
            )
        return {
            **result,
            "status": "CONFIRMED",
            "effect_key": effect.effect_key,
            "payload_hash": effect.payload_hash,
            "cost_minor": 0,
        }

    async def receipt(self, effect):
        if effect != self.effect:
            raise ValueError("Intento incompatible.")
        return await self.recover_faro() if self.row["role"] == "faro_ia" else None

    async def lookup(self, lease, action_id, payload):
        if lease != self.lease or action_id != self.action or payload != self.payload:
            raise ValueError("Intento incompatible.")
        return Dispatch(self.effect, False, None)

    def run(self, recover=False):
        dispatcher = Dispatcher(self, self)
        fn = dispatcher.reconcile if recover else dispatcher.dispatch
        return asyncio.run(fn(self.lease, self.action, self.payload))
