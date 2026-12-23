"""Cliente opcional del servidor Freefall MCP local. Solo planes, nunca entrada real."""

import asyncio
import json
import os

from memoria import clean


class Incomplete(Exception):
    def __init__(self, code, task_id=None):
        self.code = code
        self.task_id = task_id


def token():
    secret = os.getenv("FREEFALL_MCP_TOKEN", "")
    if not (
        len(secret) >= 32
        and secret.isascii()
        and secret.isprintable()
        and " " not in secret
    ):
        raise ValueError("Falta un secreto local válido para Freefall.")
    return secret


async def plan(text, model, port, ttl=100):
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    if not model.startswith("ollama:") or "cloud" in model.lower():
        raise ValueError("Destino no local.")
    task_id = None
    failure = "MCP_SIN_ACUSE"
    url = f"http://127.0.0.1:{port}/mcp"

    async def call(session, name, args):
        reply = await session.call_tool(name, arguments=args)
        if reply.isError:
            raise ValueError("Fallo de la herramienta.")
        data = reply.structuredContent
        if data is None and len(reply.content) == 1 and reply.content[0].type == "text":
            data = json.loads(reply.content[0].text)
        if not isinstance(data, dict):
            raise ValueError("Respuesta incompleta.")
        return data

    try:
        async with (
            asyncio.timeout(ttl),
            httpx.AsyncClient(
                headers={"Authorization": "Bearer " + token()},
                follow_redirects=False,
                trust_env=False,
                timeout=8,
            ) as client,
        ):
            async with streamable_http_client(url, http_client=client) as (
                reader,
                writer,
                _,
            ):
                async with ClientSession(reader, writer) as session:
                    info = await session.initialize()
                    if info.serverInfo.name.casefold() != "freefall":
                        raise ValueError("Servidor local equivocado.")
                    accepted = await call(
                        session,
                        "freefall_run_task",
                        {
                            "mode": "dry-run",
                            "text": text,
                            "provider": model,
                            "decider": "local",
                        },
                    )
                    rid = accepted.get("task_id")
                    if (
                        type(rid) is not int
                        or rid <= 0
                        or accepted.get("title") != text
                    ):
                        raise ValueError("Identidad de tarea inválida.")
                    task_id = rid
                    while True:
                        reply = await call(
                            session, "freefall_task_status", {"id": task_id}
                        )
                        if (
                            reply.get("task_id") != task_id
                            or reply.get("title") != text
                        ):
                            failure = "MCP_FOLIO_DISTINTO"
                            raise ValueError("Acuse incompatible.")
                        state, outcome = reply.get("state"), reply.get("outcome")
                        if state == "done" and outcome == "completed":
                            notes = reply.get("notes", [])
                            if not isinstance(notes, list):
                                raise ValueError("Notas inválidas.")
                            entries = [
                                clean(s, 3000, True)
                                for s in notes[:10]
                                if isinstance(s, str) and s.strip()
                            ]
                            return {
                                "result": "Freefall concluyó el ensayo en modo seco. No se aplicaron acciones al escritorio."
                                + ("\n" + "\n".join(entries) if entries else ""),
                                "mcp": {
                                    "task_id": task_id,
                                    "state": state,
                                    "outcome": outcome,
                                    "mode": "dry-run",
                                    "provider_requested": model,
                                },
                            }
                        if state not in ("active", "queued") or outcome is not None:
                            failure = {
                                "stopped": "MCP_DETENIDO",
                                "needs_input": "MCP_INCOMPLETO",
                            }.get(outcome, "MCP_NO_CONFIRMADO")
                            raise ValueError("No hay confirmación.")
                        await asyncio.sleep(0.35)
    except TimeoutError:
        failure = "MCP_TIEMPO_AGOTADO"
    except Exception:
        pass
    raise Incomplete(failure, task_id)
