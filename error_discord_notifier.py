import os
import sys
import json
import time
import hashlib
import logging
import traceback
from urllib import request, parse


DISCORD_ERROR_CHANNEL_ID = os.getenv("DISCORD_ERROR_CHANNEL_ID", "1578398116451979278").strip()
DISCORD_ERROR_WEBHOOK_URL = os.getenv("DISCORD_ERROR_WEBHOOK_URL", "").strip()
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()
DISCORD_SERVICE_NAME = os.getenv("RENDER_SERVICE_NAME", "jarvis-onboarding").strip()
COOLDOWN_SEG = int(os.getenv("DISCORD_ERROR_COOLDOWN_SEG", "30"))

_ULTIMOS_ENVIOS: dict[str, float] = {}
_INSTALADO = False
_ORIGINAL_STDERR = sys.stderr
_ORIGINAL_EXCEPTHOOK = sys.excepthook


def _huella_error(fuente: str, detalle: str) -> str:
    raw = f"{fuente}:{detalle[:350]}".encode("utf-8", errors="ignore")
    return hashlib.sha256(raw).hexdigest()


def _debe_omitir(huella: str) -> bool:
    ahora = time.time()
    previo = _ULTIMOS_ENVIOS.get(huella, 0.0)
    if ahora - previo < COOLDOWN_SEG:
        return True
    _ULTIMOS_ENVIOS[huella] = ahora
    return False


def _enviar_http_json(url: str, payload: dict, headers: dict) -> None:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=data, headers=headers, method="POST")
    with request.urlopen(req, timeout=8) as resp:
        resp.read()


def _despachar_embed(fuente: str, detalle: str, extra: dict | None = None) -> None:
    try:
        huella = _huella_error(fuente, detalle)
        if _debe_omitir(huella):
            return

        texto = (detalle or "Sin detalle").strip()
        if len(texto) > 1450:
            texto = texto[:1447] + "..."

        campos = [
            {"name": "Servicio", "value": f"`{DISCORD_SERVICE_NAME[:80]}`", "inline": True},
            {"name": "Fuente", "value": f"`{fuente[:100]}`", "inline": True},
            {"name": "Canal ID", "value": f"`{DISCORD_ERROR_CHANNEL_ID}`", "inline": True},
        ]
        if extra:
            for k, v in list(extra.items())[:3]:
                campos.append({"name": str(k)[:40], "value": f"`{str(v)[:180]}`", "inline": True})

        embed = {
            "title": "🚨 Render Error Log — J.A.R.V.I.S",
            "description": f"```text\n{texto}\n```",
            "color": 0xEF4444,
            "fields": campos,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

        if DISCORD_ERROR_WEBHOOK_URL:
            _enviar_http_json(
                DISCORD_ERROR_WEBHOOK_URL,
                {"embeds": [embed]},
                {"Content-Type": "application/json", "User-Agent": "JARVIS-Render-Log-Forwarder/1.0"},
            )
            return

        if DISCORD_BOT_TOKEN and DISCORD_ERROR_CHANNEL_ID:
            url = f"https://discord.com/api/v10/channels/{parse.quote(DISCORD_ERROR_CHANNEL_ID)}/messages"
            _enviar_http_json(
                url,
                {"embeds": [embed]},
                {
                    "Content-Type": "application/json",
                    "Authorization": f"Bot {DISCORD_BOT_TOKEN}",
                    "User-Agent": "JARVIS-Render-Log-Forwarder/1.0",
                },
            )
    except Exception:
        pass


def notificar_error_discord(
    contexto: str,
    error: BaseException | str,
    extra: dict | None = None,
    incluir_traceback: bool = True,
) -> None:
    if isinstance(error, BaseException):
        if incluir_traceback:
            detalle = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        else:
            detalle = f"{type(error).__name__}: {error}"
    else:
        detalle = str(error)
    _despachar_embed(contexto, detalle, extra=extra)


class DiscordErrorLogHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if record.name == __name__:
            return
        try:
            mensaje = self.format(record)
            _despachar_embed(
                fuente=f"logger:{record.name} ({record.levelname})",
                detalle=mensaje,
            )
        except Exception:
            pass


class _StderrErrorForwarder:
    """Escribe en el stderr original de Render y reenvía líneas/bloques de error a Discord."""

    def __init__(self, stream_original):
        self._stream = stream_original
        self._buffer = ""

    def write(self, data: str) -> int:
        written = self._stream.write(data)
        if not data:
            return written

        self._buffer += data
        if "\n" in self._buffer:
            lineas = self._buffer.splitlines(keepends=True)
            if not self._buffer.endswith("\n"):
                self._buffer = lineas.pop()
            else:
                self._buffer = ""

            bloque = "".join(lineas).strip()
            if bloque and self._parece_error(bloque):
                _despachar_embed(fuente="render:stderr", detalle=bloque)
        return written

    def flush(self) -> None:
        self._stream.flush()
        if self._buffer.strip() and self._parece_error(self._buffer):
            _despachar_embed(fuente="render:stderr", detalle=self._buffer.strip())
            self._buffer = ""

    def _parece_error(self, texto: str) -> bool:
        if "JARVIS-Render-Log-Forwarder" in texto or "discord.com/api" in texto:
            return False
        indicadores = ("error", "exception", "traceback", "critical", "fatal", "failed", "invalid_grant")
        bajo = texto.lower()
        return any(palabra in bajo for palabra in indicadores)

    def __getattr__(self, item):
        return getattr(self._stream, item)


def _hook_excepciones_no_capturadas(exc_type, exc_value, exc_tb):
    detalle = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    _despachar_embed(fuente="sys.excepthook", detalle=detalle)
    if _ORIGINAL_EXCEPTHOOK:
        _ORIGINAL_EXCEPTHOOK(exc_type, exc_value, exc_tb)


def instalar_captura_logs_render(nivel_minimo: int = logging.ERROR) -> None:
    """Activa la captura global de logs de error y stderr para enviarlos a Discord."""
    global _INSTALADO
    if _INSTALADO:
        return

    root_logger = logging.getLogger()
    if root_logger.level > nivel_minimo:
        root_logger.setLevel(nivel_minimo)

    ya_existe = any(isinstance(h, DiscordErrorLogHandler) for h in root_logger.handlers)
    if not ya_existe:
        handler = DiscordErrorLogHandler(level=nivel_minimo)
        handler.setFormatter(logging.Formatter("%(levelname)s [%(name)s]: %(message)s"))
        root_logger.addHandler(handler)

    sys.stderr = _StderrErrorForwarder(_ORIGINAL_STDERR)
    sys.excepthook = _hook_excepciones_no_capturadas
    _INSTALADO = True