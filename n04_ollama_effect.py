"""Candidato N04, sin registro de capacidad ni arranque automático."""
from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import math
import os
import tempfile
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit
from uuid import UUID

import httpx

FARO_SHA = "278d872fd6fadbce36783467d5e9ef0a7c9d74d30154d25d6fae288fca810a90"
FARO_REQUEST = "Revisa este documento de prueba y dime qué decisiones siguen abiertas"
MAX_BODY = 128 * 1024
Doc = dict[str, Any]


class Effect(Protocol):
    action_id: UUID
    effect_key: str
    fence: int
    policy_version: int
    payload: Doc
    payload_hash: str


def _canonical(data: Doc) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class N04OllamaEffect:
    """Puerto execute/receipt compatible con Dispatcher, limitado al ensayo Faro.

    La función de verificación de fence y política debe venir del servidor del
    motor. Esto no crea permisos ni implementa esa verificación de integración.
    """

    def __init__(self, *, endpoint: str, model: str, journal: Path,
                 fixture: Path, authorize: Callable[[Effect], Awaitable[bool]],
                 timeout: float = 20.0):
        url = urlsplit(endpoint)
        if (url.scheme != "http" or url.username or url.password
                or url.path not in ("", "/") or url.query or url.fragment):
            raise ValueError("N04 acepta únicamente una URL HTTP loopback privada")
        try:
            if not ipaddress.ip_address(url.hostname or "").is_loopback or not url.port:
                raise ValueError
        except ValueError:
            raise ValueError("Se requiere IP loopback explícita y puerto") from None
        if not model or model.strip() != model or ":" not in model:
            raise ValueError("Se requiere nombre exacto de modelo autorizado con etiqueta")
        if not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError("Tiempo de espera inválido")
        self.fixture = fixture.read_bytes()
        if _sha(self.fixture) != FARO_SHA:
            raise ValueError("Solo se permite ejecutar el caso Faro congelado")
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.journal = journal
        self.authorize = authorize
        self.timeout = timeout

    def _validate(self, effect: Effect) -> Path:
        if (_sha(_canonical(effect.payload)) != effect.payload_hash
                or effect.payload != {"caso": "FARO", "hash_entrada": FARO_SHA, "modelo": self.model}
                or not isinstance(effect.action_id, UUID) or not effect.effect_key):
            raise PermissionError("El efecto no coincide con el caso/motor autorizado")
        return self.journal / _sha(effect.effect_key.encode("utf-8"))

    def _sync_dir(self) -> None:
        if os.name=="nt":
            return
        fd = os.open(self.journal, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _once(self, path: Path, doc: Doc) -> bool:
        if os.name=="nt":
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=self.journal, prefix=".n04-", delete=False) as temp:
                    temporary = Path(temp.name)
                    temp.write(_canonical(doc))
                    temp.flush()
                    os.fsync(temp.fileno())
                os.rename(temporary, path)  # Solo tras cerrar; rename no sobrescribe en Windows.
            except FileExistsError:
                return False
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            return True
        with tempfile.NamedTemporaryFile(dir=self.journal, prefix=".tmp-") as f:
            f.write(_canonical(doc))
            f.flush()
            os.fsync(f.fileno())
            try:
                os.link(f.name, path)
            except FileExistsError:
                return False
            self._sync_dir()
        return True

    @staticmethod
    def _read(path: Path) -> Doc | None:
        try:
            return json.loads(path.read_bytes())
        except FileNotFoundError:
            return None

    @staticmethod
    def _binding(effect: Effect) -> Doc:
        return {"effect_key": effect.effect_key, "payload_hash": effect.payload_hash,
                "action_id": str(effect.action_id), "fence": effect.fence,
                "policy_version": effect.policy_version}

    @staticmethod
    def _check(record: Doc | None, effect: Effect) -> None:
        if record is not None and record.get("binding") != N04OllamaEffect._binding(effect):
            raise ValueError("El mismo efecto quedó vinculado a otros datos")

    async def execute(self, effect: Effect) -> Doc | None:
        key = self._validate(effect)
        if await self.authorize(effect) is not True:
            raise PermissionError("El motor no confirmó el fence y la política vigentes")
        self.journal.mkdir(mode=0o700, parents=True, exist_ok=True)
        claim = key.with_suffix(".claim.json")
        if not self._once(claim, {"binding": self._binding(effect)}):
            self._check(self._read(claim), effect)
            return await self.receipt(effect)

        start = time.monotonic()
        try:
            async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=self.timeout,
                                         transport=httpx.AsyncHTTPTransport(retries=0, trust_env=False)) as client:
                prompt = FARO_REQUEST + "\n\n" + self.fixture.decode("utf-8")
                async with asyncio.timeout(self.timeout):
                    async with client.stream("POST", self.endpoint + "/api/generate",
                                             json={"model": self.model, "prompt": prompt,
                                                   "stream": False, "options":{"num_thread":4,"num_ctx":2048,"num_predict":130}}) as response:
                        response.raise_for_status()
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            body.extend(chunk)
                            if len(body) > MAX_BODY:
                                raise ValueError("Respuesta demasiado grande")
                    document = json.loads(body)
                if (not isinstance(document, dict) or document.get("done") is not True
                        or document.get("done_reason") not in (None,"stop") or document.get("error")
                        or document.get("model") != self.model
                        or not isinstance(document.get("response"), str)
                        or not document["response"].strip()):
                    raise ValueError("Ollama no confirmó modelo exacto y resultado completo")
        except (TimeoutError, httpx.TimeoutException):
            self._unknown(key, effect, start, "OLLAMA_TIMEOUT")
            return None
        except (httpx.HTTPError, ValueError):
            self._unknown(key, effect, start, "OLLAMA_RESPUESTA_NO_CONFIRMADA")
            return None
        except asyncio.CancelledError:
            self._unknown(key, effect, start, "OLLAMA_CANCELACION_INCIERTA")
            raise

        output = document["response"]
        reference = f"urn:nucleo:n04:{_sha(output.encode('utf-8'))}"
        record = {"binding": self._binding(effect), "resultado": output,
                  "recibo": self._projection(effect, start, "CONFIRMADO", self.model, reference, None)}
        if not self._once(key.with_suffix(".result.json"), record):
            raise RuntimeError("Se intentó registrar dos resultados para el mismo efecto")
        return await self.receipt(effect)

    def _unknown(self, key: Path, effect: Effect, started: float, code: str) -> None:
        self._once(key.with_suffix(".unknown.json"),
                   {"binding": self._binding(effect),
                    "recibo": self._projection(effect, started, "DESCONOCIDO", None, None, code)})

    @staticmethod
    def _projection(effect: Effect, started: float, state: str, model: str | None,
                    reference: str | None, error: str | None) -> Doc:
        return {"efecto_id": str(effect.action_id), "estado": state, "modelo_usado": model,
                "hash_entrada": FARO_SHA, "latencia_ms": int((time.monotonic() - started) * 1000),
                "resultado_ref": reference, "codigo_error": error}

    async def receipt(self, effect: Effect) -> Doc | None:
        """Conciliar por lectura del mismo efecto: nunca ejecuta ni consulta Ollama."""
        key = self._validate(effect)
        claim = self._read(key.with_suffix(".claim.json"))
        self._check(claim, effect)
        confirmed = self._read(key.with_suffix(".result.json")) if claim else None
        self._check(confirmed, effect)
        if confirmed is None:
            return None
        return {"status": "CONFIRMED", "effect_key": effect.effect_key,
                "payload_hash": effect.payload_hash, "cost_minor": 0,
                "n01_recibo": confirmed["recibo"]}

    def projection(self, effect: Effect) -> Doc | None:
        """Vista auxiliar; solo exponer detrás de sesión comprobada del operador."""
        key = self._validate(effect)
        claim = self._read(key.with_suffix(".claim.json"))
        self._check(claim, effect)
        if claim is None:
            return None
        record = self._read(key.with_suffix(".result.json")) or self._read(key.with_suffix(".unknown.json"))
        self._check(record, effect)
        if record is not None:
            return record["recibo"]
        return {"efecto_id": str(effect.action_id), "estado": "DESCONOCIDO",
                "modelo_usado": None, "hash_entrada": FARO_SHA, "latencia_ms": None,
                "resultado_ref": None, "codigo_error": "OLLAMA_SIN_ACUSE_PERSISTIDO"}
