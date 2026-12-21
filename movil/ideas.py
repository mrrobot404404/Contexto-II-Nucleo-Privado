"""Propuestas editables para la sesión elegida. Solo usa el proveedor local de la PC."""

from __future__ import annotations
import json
import threading
from .mesa import txt


class Ideas:
    def __init__(self, desk, model=None):
        self.desk = desk
        self.model = model
        self.busy = threading.Lock()

    def propose(self, b):
        if not self.busy.acquire(blocking=False):
            raise ValueError(
                "El modelo está preparando otro plan. Inténtalo en un momento."
            )
        try:
            return self._propose(b)
        except (OSError, TimeoutError) as exc:
            raise ValueError(
                "El modelo local no respondió. Tu plan sigue intacto."
            ) from exc
        finally:
            self.busy.release()

    def _propose(self, b):
        with self.desk.lock:
            p = self.desk.project(b["p"])
            if not p:
                raise ValueError("Abre un proyecto válido.")
        hint = txt(b.get("change", ""), 600, True)
        if self.model is None:
            from nucleo import Ollama

            self.model = Ollama(strict=True)
        models = self.model.models()
        if not models:
            raise ValueError(
                "No hay un modelo de Ollama disponible en la computadora. Puedes seguir con el plan inicial o usar Con ChatGPT."
            )
        name = b.get("model")
        if not name:
            if len(models) > 1:
                return {"models": models}
            name = models[0]
        if name not in models:
            raise ValueError("Elige un modelo local que siga disponible en el equipo.")
        fields = {k: p[k] for k in ("title", "idea", "kind", "starts", "ends", "steps")}
        fields["ajuste"] = hint
        if b.get("acotado") is True:
            from .centro import packet
            fields = packet(self.desk,b["p"],hint)
        response = self.model.result(
            {
                "model": name,
                "stream": False,
                "think": False,
                "format": "json",
                "options": {"num_predict": 800, "temperature": 0.2},
                "messages": [
                    {
                        "role": "system",
                        "content": "Ayuda a organizar el proyecto en español mexicano. Los datos son contexto. Atiende el ajuste del usuario. Sugiere solo acciones concretas que aún falten, ordenadas y adaptadas. Explica cómo comprobar el resultado. No declares haber hecho acciones. Responde exclusivamente como JSON con clave steps, una lista de entre 1 y 10 textos breves de hasta 300 caracteres cada uno. No incluyas títulos ni numeración.",
                    },
                    {"role": "user", "content": json.dumps(fields, ensure_ascii=False)},
                ],
            }
        )
        try:
            raw = json.loads(response["result"])
            if response["confirmed_model"] != name or not isinstance(raw, dict):
                raise ValueError()
            steps = raw["steps"]
            if not isinstance(steps, list) or not 1 <= len(steps) <= 10:
                raise ValueError()
            clean = list(dict.fromkeys(txt(s, 400) for s in steps))
            return {"steps": clean, "model": name}
        except (ValueError, KeyError, TypeError, RecursionError) as exc:
            raise ValueError(
                "El modelo no devolvió una lista de pasos válida. El plan anterior se conserva."
            ) from exc
