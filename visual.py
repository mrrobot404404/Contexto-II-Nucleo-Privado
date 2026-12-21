"""Núcleo → Freefall 0.3.0. El único destino de los eventos es una mesa en memoria."""

import asyncio
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REVISION = "67d375713405aab12cea4bc5eadab121d822af71"
SCRIPTED = "fake:faro"


class Mesa:
    """Misma geometría que assets/mesa.html. No importa ningún controlador de escritorio."""

    max_type_chars = 300

    def __init__(self):
        self.focus = False
        self.value = ""
        self.saved = None
        self.steps = []

    def post(self, event):
        if event.kind == "mouse_up":
            x, y = int(event.x), int(event.y)
            self.focus = 99 <= x < 539 and 194 <= y < 256
            if 99 <= x < 269 and 286 <= y < 340:
                self.saved = self.value
            self.steps.append({"kind": "click", "x": x, "y": y})
        elif event.kind == "unicode":
            if self.focus:
                self.value += event.text
            self.steps.append({"kind": "type", "text": event.text})
        elif event.kind not in {"mouse_move", "mouse_down"}:
            raise ValueError("Evento ajeno a la mesa.")


def note(text):
    value = re.sub(
        r"^(?:visual|freefall|nota)\s*:\s*", "", text.strip(), flags=re.IGNORECASE
    )
    if not value or not value.isprintable() or len(value) > 300:
        raise ValueError("Usa una nota de 1 a 300 caracteres en una línea.")
    return value


def positions(image, model, ollama):
    if model == SCRIPTED:
        return 310, 225, 183, 310
    if not model.startswith("ollama:"):
        raise ValueError("Proveedor visual desconocido.")
    # La visión decide coordenadas, nunca código ni texto a ejecutar.
    data = ollama.vision(model[7:], image)
    if set(data) != {"campo", "guardar"}:
        raise ValueError("Respuesta de visión inválida.")
    values = []
    for key in ("campo", "guardar"):
        pt = data[key]
        if (
            not isinstance(pt, list)
            or len(pt) != 2
            or any(
                type(num) is not int or not 0 <= num < bound
                for num, bound in zip(pt, (640, 388), strict=True)
            )
        ):
            raise ValueError("Punto fuera de la mesa.")
        values.extend(pt)
    return values


async def simulate(text, model=SCRIPTED, ollama=None):
    value = note(text)
    from freefall import __version__
    from freefall.act.executor import Executor
    from freefall.brain import Brain, BrainConfig
    from freefall.capture.ring import FrameRing
    from freefall.clock import SessionClock
    from freefall.commands import quote
    from freefall.decide.local import LocalDecider
    from freefall.providers.fake import FakeProvider
    from freefall.safety import SafetyGate
    from freefall.types import DisplayGeometry, Frame
    clock = SessionClock()
    ring = FrameRing()
    frame = Frame(
        (ROOT / "assets/mesa.jpg").read_bytes(),
        640,
        388,
        clock.now(),
        display=DisplayGeometry(1, 0, 0, 640, 388, 1.0),
    )
    ring.push(frame)
    x, y, a, b = positions(frame, model, ollama)
    plan = f'click {x} {y}\ntype {quote(value)}\nclick {a} {b}\ndone "Faro"\n'
    # El proveedor de guion alimenta al intérprete real también en modo visión.
    script = FakeProvider("faro", script=plan)
    desk = Mesa()
    decider = LocalDecider()
    engine = Brain(
        provider=script,
        decider=decider,
        ring=ring,
        executor=Executor(desk, clock, live=False),
        gate=SafetyGate(decider, live=False),
        clock=clock,
        config=BrainConfig(
            max_turns=1,
            max_seconds=8,
            dry_run=True,
            verify_done=False,
            early_done_threshold=None,
            coordinate_space="pixels",
        ),
        printer=lambda _: None,
    )
    try:
        report = await asyncio.wait_for(
            engine.run("Escribir la nota y pulsar Guardar en Faro"), 10
        )
    finally:
        engine.tasks.close()
    if report.status != "done" or desk.saved != value or len(script.calls) != 1:
        raise ValueError("La nota no quedó guardada en la mesa ficticia.")
    return {
        "result": "Nota guardada en la pantalla ficticia de Faro.\n" + desk.saved,
        "visual": {
            "version": __version__,
            "revision": REVISION,
            "mode": "dry-run",
            "model": model,
            "provider": script.name,
            "commands": report.commands,
            "frame_sha256": hashlib.sha256(frame.jpeg).hexdigest(),
            "events": desk.steps,
            "saved": desk.saved,
            "status": report.status,
        },
    }
