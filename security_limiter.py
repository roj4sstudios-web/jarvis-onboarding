import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

MAX_INTENTOS = 3
HORAS_BLOQUEO = 24
_RATE_WINDOW_SEC = 60
_RATE_MAX_HITS = 25
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def permitir_peticion_rate_limit(clave: str, max_hits: int = _RATE_MAX_HITS, ventana_seg: int = _RATE_WINDOW_SEC) -> bool:
    """Limita ráfagas rápidas por IP/clave para mitigar fuerza bruta o escaneo."""
    ahora = time.monotonic()
    bucket = _rate_buckets[clave]
    while bucket and (ahora - bucket[0]) > ventana_seg:
        bucket.popleft()
    if len(bucket) >= max_hits:
        return False
    bucket.append(ahora)
    return True


def evaluar_estado_bloqueo(fila_usuario: dict) -> tuple[bool, int, str]:
    """Devuelve (esta_bloqueado, segundos_restantes, mensaje_legible)."""
    bloqueado_hasta_raw = fila_usuario.get("bloqueado_hasta")
    if not bloqueado_hasta_raw:
        return False, 0, ""

    try:
        dt_bloqueo = datetime.fromisoformat(str(bloqueado_hasta_raw).replace("Z", "+00:00"))
        if dt_bloqueo.tzinfo is None:
            dt_bloqueo = dt_bloqueo.replace(tzinfo=timezone.utc)
    except Exception:
        return False, 0, ""

    ahora = datetime.now(timezone.utc)
    if ahora >= dt_bloqueo:
        return False, 0, ""

    restante = int((dt_bloqueo - ahora).total_seconds())
    horas = restante // 3600
    minutos = (restante % 3600) // 60
    msg = (
        f"Operador bloqueado por demasiados intentos fallidos. "
        f"Intenta nuevamente en {horas}h {minutos}m."
    )
    return True, restante, msg


def registrar_intento_fallido(supabase_client, usuario: str, fila_usuario: dict) -> tuple[bool, int, str]:
    """Incrementa intentos fallidos y aplica bloqueo de 24h al alcanzar MAX_INTENTOS."""
    intentos_previos = int(fila_usuario.get("intentos_fallidos") or 0)
    nuevos_intentos = intentos_previos + 1

    if nuevos_intentos >= MAX_INTENTOS:
        fin_bloqueo = datetime.now(timezone.utc) + timedelta(hours=HORAS_BLOQUEO)
        supabase_client.table("usuarios").update({
            "intentos_fallidos": nuevos_intentos,
            "bloqueado_hasta": fin_bloqueo.isoformat(),
        }).eq("usuario", usuario).execute()
        return (
            True,
            0,
            f"Límite de {MAX_INTENTOS} intentos alcanzado. Operador bloqueado durante {HORAS_BLOQUEO} horas.",
        )

    supabase_client.table("usuarios").update({
        "intentos_fallidos": nuevos_intentos,
    }).eq("usuario", usuario).execute()

    restantes = MAX_INTENTOS - nuevos_intentos
    return (
        False,
        restantes,
        f"Contraseña incorrecta. Te quedan {restantes} intento(s) antes del bloqueo por 1 día.",
    )


def limpiar_bloqueo_operador(supabase_client, usuario: str) -> None:
    """Reinicia el contador y limpia bloqueo cuando ingresa la contraseña correcta."""
    supabase_client.table("usuarios").update({
        "intentos_fallidos": 0,
        "bloqueado_hasta": None,
    }).eq("usuario", usuario).execute()