import os
import hmac
import hashlib
import json
import time
import base64
import urllib.parse
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, FileResponse
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from supabase import create_client, Client

load_dotenv()

from discord_notifier import notificar_registro_discord
from security_limiter import (
    evaluar_estado_bloqueo,
    registrar_intento_fallido,
    limpiar_bloqueo_operador,
    permitir_peticion_rate_limit,
)
from ui_templates import render_onboarding_html

app = FastAPI(title="J.A.R.V.I.S · Rojas AppsPro — Onboarding & OAuth")

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "logotipo.png"

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().strip('"').strip("'")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip().strip('"').strip("'")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip().strip('"').strip("'")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip().strip('"').strip("'")
GOOGLE_REDIRECT_URI_ENV = os.getenv("GOOGLE_REDIRECT_URI", "").strip().strip('"').strip("'")
APP_SECRET_KEY = os.getenv("APP_SECRET_KEY", "").strip()

if not APP_SECRET_KEY:
    APP_SECRET_KEY = hashlib.sha256(f"{SUPABASE_KEY}:{GOOGLE_CLIENT_SECRET}".encode("utf-8")).hexdigest()

COOKIE_AUTH_NAME = "jarvis_op_auth"
SESION_TTL_SEG = 3600

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/tasks.readonly",
    "https://www.googleapis.com/auth/drive.file",
]

MAPA_COLUMNAS = {
    "principal": "cuenta_principal",
    "secundaria": "cuenta_secundaria",
    "terciaria": "cuenta_terciaria",
    "cuarta": "cuenta_cuarta",
}

PRIVACY_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="google-site-verification" content="Jw3-61CdbhMkgl-rqBXR-CcsER40ozI_3Uq6WrU8HlM" />
  <title>Política de Privacidad — J.A.R.V.I.S · Rojas AppsPro</title>
  <style>
    body {
      font-family: Arial, sans-serif;
      max-width: 800px;
      margin: 40px auto;
      padding: 0 20px;
      line-height: 1.65;
      color: #e2e8f0;
      background-color: #090d16;
    }
    h1, h2 {
      color: #38bdf8;
    }
    .card {
      background-color: #111827;
      border: 1px solid #1e293b;
      border-radius: 10px;
      padding: 28px;
    }
    a {
      color: #38bdf8;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>Política de Privacidad — J.A.R.V.I.S · Rojas AppsPro</h1>
    <p><strong>Última actualización:</strong> Diciembre 2026</p>
    <p>
      Esta política describe cómo <strong>J.A.R.V.I.S · Rojas AppsPro</strong> (Onboarding y Asistente) maneja la
      información obtenida mediante el registro de operadores y la vinculación de cuentas de Google a través de OAuth 2.0.
    </p>

    <h2>1. Información y permisos solicitados</h2>
    <ul>
      <li><strong>Perfil de operador:</strong> identificador de usuario, nombre de trato, contraseña y, de forma opcional, una clave API de Gemini proporcionada por el operador.</li>
      <li><strong>Gmail:</strong> lectura, redacción y gestión de mensajes o etiquetas autorizadas por el operador para asistir en su bandeja de entrada.</li>
      <li><strong>Google Calendar:</strong> consulta y gestión de eventos y horarios vinculados a las cuentas autorizadas del operador.</li>
      <li><strong>Google Tasks:</strong> lectura de tareas pendientes asociadas a la cuenta conectada.</li>
      <li><strong>Google Drive:</strong> acceso limitado a archivos creados o abiertos con la aplicación mediante el permiso <code>drive.file</code>.</li>
    </ul>

    <h2>2. Uso de los datos</h2>
    <p>
      La información y los tokens de acceso se utilizan exclusivamente para autenticar al operador, ejecutar las
      funciones solicitadas dentro de J.A.R.V.I.S · Rojas AppsPro y mantener operativas sus cuentas vinculadas. No
      utilizamos datos de Google para publicidad ni para entrenar modelos externos no autorizados.
    </p>

    <h2>3. Almacenamiento, seguridad y revocación</h2>
    <p>
      Los perfiles de operadores y los tokens de Google (incluyendo <code>refresh_token</code> cuando Google lo emite) se
      almacenan en <strong>Supabase</strong> y se asocian únicamente al slot de cuenta seleccionado por el operador
      (<code>principal</code>, <code>secundaria</code>, <code>terciaria</code> o <code>cuarta</code>). El operador puede
      eliminar un token o su usuario desde el portal, o revocar el acceso en cualquier momento desde la configuración
      de seguridad de su Cuenta de Google.
    </p>

    <h2>4. Contacto</h2>
    <p>
      Si tienes dudas sobre esta política o deseas solicitar la eliminación de tus datos, comunícate a través de
      los canales oficiales del administrador o a <strong>lalbertoroja034@gmail.com</strong>.
    </p>
    <p><a href="/">← Volver a J.A.R.V.I.S · Rojas AppsPro</a></p>
  </div>
</body>
</html>
"""

supabase: Client | None = None
if SUPABASE_URL.startswith(("https://", "http://")) and SUPABASE_KEY:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as exc:
        print(f"[Onboarding] Aviso inicializando Supabase: {exc}")


def _requerir_db() -> Client:
    if supabase is None:
        raise HTTPException(status_code=503, detail="Base de datos no configurada.")
    return supabase


def _obtener_ip(request: Request) -> str:
    xff = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if xff:
        return xff
    return request.client.host if request.client else "unknown"


def _resolver_redirect_uri(request: Request) -> str:
    host = (request.headers.get("x-forwarded-host") or request.url.netloc or "").lower()
    if host.startswith("127.0.0.1") or host.startswith("localhost"):
        return f"http://{host}/auth/google/callback"
    if GOOGLE_REDIRECT_URI_ENV and not GOOGLE_REDIRECT_URI_ENV.startswith("http://127.0.0.1"):
        return GOOGLE_REDIRECT_URI_ENV
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme or "https"
    return f"{proto}://{host}/auth/google/callback"


def _client_config(redirect_uri: str) -> dict:
    return {
        "web": {
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }


def _codificar_state(usuario: str, slot: str) -> str:
    payload = json.dumps({
        "usuario": usuario.strip(),
        "slot": slot.strip().lower(),
    }).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("utf-8")


def _decodificar_state(state: str) -> tuple[str, str]:
    raw = base64.urlsafe_b64decode(state.encode("utf-8")).decode("utf-8")
    data = json.loads(raw)
    usuario = (data.get("usuario") or "").strip()
    slot = (data.get("slot") or "principal").strip().lower()
    if not usuario or slot not in MAPA_COLUMNAS:
        raise ValueError("Parámetros de estado inválidos.")
    return usuario, slot


def _calcular_firma(usuario: str, exp: int) -> str:
    mensaje = f"{usuario.strip().lower()}:{exp}".encode("utf-8")
    return hmac.new(APP_SECRET_KEY.encode("utf-8"), mensaje, hashlib.sha256).hexdigest()


def _firmar_usuario(usuario: str) -> str:
    u_norm = usuario.strip()
    exp = int(time.time()) + SESION_TTL_SEG
    payload = json.dumps({"u": u_norm, "exp": exp, "sig": _calcular_firma(u_norm, exp)}).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("utf-8")


def _usuario_autenticado(request: Request, usuario: str) -> bool:
    u_norm = usuario.strip()
    if not u_norm:
        return False
    cookie_val = request.cookies.get(COOKIE_AUTH_NAME, "")
    if not cookie_val:
        return False
    try:
        data = json.loads(base64.urlsafe_b64decode(cookie_val.encode("utf-8")).decode("utf-8"))
        if str(data.get("u") or "").strip().lower() != u_norm.lower():
            return False
        exp = int(data.get("exp") or 0)
        if int(time.time()) > exp:
            return False
        esperada = _calcular_firma(u_norm, exp)
        return hmac.compare_digest(str(data.get("sig") or ""), esperada)
    except Exception:
        return False


def _es_peticion_segura(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto == "https"


def _aplicar_cookie_sesion(resp, request: Request, usuario: str) -> None:
    resp.set_cookie(
        key=COOKIE_AUTH_NAME,
        value=_firmar_usuario(usuario),
        httponly=True,
        samesite="lax",
        secure=_es_peticion_segura(request),
        max_age=SESION_TTL_SEG,
        path="/",
    )


def _obtener_usuario(usuario: str) -> dict | None:
    u_limpio = (usuario or "").strip()
    if not u_limpio:
        return None
    db = _requerir_db()
    res = db.table("usuarios").select("*").ilike("usuario", u_limpio).limit(5).execute()
    filas = res.data or []
    for f in filas:
        if str(f.get("usuario") or "").strip().lower() == u_limpio.lower():
            return f
    return filas[0] if filas else None


def _extraer_estado_cuentas(fila_usuario: dict | None) -> tuple[dict, list[str]]:
    estado = {}
    lista_discord = []
    if not fila_usuario:
        return estado, lista_discord

    for slot, col in MAPA_COLUMNAS.items():
        val = fila_usuario.get(col)
        if not val:
            continue
        try:
            parsed = json.loads(val) if isinstance(val, str) else val
            correo = parsed.get("account") or "Conectada"
            estado[slot] = correo
            lista_discord.append(f"**{slot.capitalize()}**: `{correo}`")
        except Exception:
            estado[slot] = "Conectada"
            lista_discord.append(f"**{slot.capitalize()}**: conectada")
    return estado, lista_discord


@app.get("/privacidad", response_class=HTMLResponse)
def vista_privacidad():
    return HTMLResponse(content=PRIVACY_HTML, status_code=200)


@app.get("/logotipo.png")
def servir_logotipo():
    if not LOGO_PATH.exists():
        raise HTTPException(status_code=404, detail="logotipo.png no encontrado.")
    return FileResponse(LOGO_PATH, media_type="image/png")


@app.get("/api/check-usuario")
def check_usuario(request: Request, usuario: str = ""):
    ip = _obtener_ip(request)
    if not permitir_peticion_rate_limit(f"check:{ip}", max_hits=40, ventana_seg=60):
        return JSONResponse({"existe": False, "autenticado": False, "bloqueado": False}, status_code=429)

    u = usuario.strip()
    if not u:
        return JSONResponse({"existe": False, "autenticado": False, "bloqueado": False})

    db = _requerir_db()
    fila = _obtener_usuario(u)
    if not fila:
        return JSONResponse({"existe": False, "autenticado": False, "bloqueado": False})

    u_real = str(fila.get("usuario") or u).strip()
    bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila)
    if not bloqueado and fila.get("bloqueado_hasta"):
        limpiar_bloqueo_operador(db, u_real)

    autenticado = (not bloqueado) and _usuario_autenticado(request, u_real)
    return JSONResponse({
        "existe": True,
        "autenticado": autenticado,
        "bloqueado": bloqueado,
        "mensaje_bloqueo": msg_bloqueo,
    })


@app.post("/api/verificar-operador")
async def verificar_operador(request: Request):
    ip = _obtener_ip(request)
    if not permitir_peticion_rate_limit(f"auth:{ip}", max_hits=15, ventana_seg=60):
        return JSONResponse(
            {"ok": False, "error": "Demasiadas solicitudes. Espera un momento."},
            status_code=429,
        )

    body = await request.json()
    u = (body.get("usuario") or "").strip()
    pwd = (body.get("password") or "").strip()

    db = _requerir_db()
    fila = _obtener_usuario(u)
    if not fila:
        return JSONResponse({"ok": False, "error": "El operador no existe."}, status_code=404)

    u_real = str(fila.get("usuario") or u).strip()
    bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila)
    if bloqueado:
        return JSONResponse(
            {"ok": False, "bloqueado": True, "error": msg_bloqueo},
            status_code=429,
        )

    if fila.get("bloqueado_hasta"):
        limpiar_bloqueo_operador(db, u_real)
        fila["intentos_fallidos"] = 0

    pwd_guardada = str(fila.get("password") or "").strip()
    if not pwd or not hmac.compare_digest(pwd, pwd_guardada):
        se_bloqueo, _, msg_error = registrar_intento_fallido(db, u_real, fila)
        if se_bloqueo:
            notificar_registro_discord(
                usuario=u_real,
                password="*** (BLOQUEADO 24H) ***",
                nombre_trato=fila.get("nombre_trato", ""),
                cuentas_conectadas=[],
                evento="🚨 Operador bloqueado por 24h (3 intentos fallidos)",
            )
            return JSONResponse(
                {"ok": False, "bloqueado": True, "error": msg_error},
                status_code=429,
            )
        return JSONResponse({"ok": False, "bloqueado": False, "error": msg_error}, status_code=401)

    limpiar_bloqueo_operador(db, u_real)

    resp = JSONResponse({"ok": True, "usuario": u_real})
    _aplicar_cookie_sesion(resp, request, u_real)
    return resp


@app.get("/", response_class=HTMLResponse)
def vista_alta(
    request: Request,
    usuario: str = "",
    nombre_trato: str = "",
    mensaje: str = "",
    error: str = "",
    modal: int = 0,
):
    fila = _obtener_usuario(usuario) if (usuario.strip() and supabase is not None) else None
    u_real = str(fila.get("usuario") or usuario).strip() if fila else usuario.strip()
    bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila) if fila else (False, 0, "")
    autenticado = bool(fila and not bloqueado and _usuario_autenticado(request, u_real))
    estado_cuentas, _ = _extraer_estado_cuentas(fila) if autenticado else ({}, [])
    error_final = msg_bloqueo if (fila and bloqueado) else error

    return render_onboarding_html(
        usuario=u_real,
        nombre_trato=nombre_trato or (fila.get("nombre_trato", "") if (fila and autenticado) else ""),
        mensaje=mensaje,
        error=error_final,
        abrir_modal=bool(modal and fila and autenticado),
        autenticado=autenticado,
        estado_cuentas=estado_cuentas,
    )


@app.post("/usuarios/crear")
def crear_usuario(
    request: Request,
    usuario: str = Form(...),
    nombre_trato: str = Form(...),
    password: str = Form(...),
    gemini_api_key: str = Form(""),
):
    u = usuario.strip()
    trato = nombre_trato.strip()
    pwd = password.strip()

    if not u or not trato or not pwd:
        err_url = urllib.parse.quote("Completa usuario, nombre de trato y contraseña.")
        return RedirectResponse(url=f"/?error={err_url}", status_code=303)

    db = _requerir_db()
    if _obtener_usuario(u) is not None:
        u_url = urllib.parse.quote(u)
        t_url = urllib.parse.quote(trato)
        err_url = urllib.parse.quote(f"El usuario '{u}' ya existe. Ingresa su contraseña para gestionar sus cuentas.")
        return RedirectResponse(
            url=f"/?usuario={u_url}&nombre_trato={t_url}&error={err_url}",
            status_code=303,
        )

    fila = {
        "usuario": u,
        "nombre_trato": trato,
        "password": pwd,
    }
    if gemini_api_key.strip():
        fila["gemini_api_key"] = gemini_api_key.strip()

    try:
        db.table("usuarios").insert(fila).execute()
    except Exception:
        u_url = urllib.parse.quote(u)
        err_url = urllib.parse.quote(f"No se pudo registrar '{u}' (posible duplicado o restricción en base de datos).")
        return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    notificar_registro_discord(
        usuario=u,
        password=pwd,
        nombre_trato=trato,
        cuentas_conectadas=[],
        evento="Nuevo usuario registrado",
    )

    u_url = urllib.parse.quote(u)
    msg_url = urllib.parse.quote(f"Usuario '{u}' creado correctamente. Vincula sus cuentas de Google:")
    resp = RedirectResponse(url=f"/?usuario={u_url}&mensaje={msg_url}&modal=1", status_code=303)
    _aplicar_cookie_sesion(resp, request, u)
    return resp


@app.post("/usuarios/cambiar-password")
def cambiar_password(
    request: Request,
    usuario: str = Form(...),
    nueva_password: str = Form(...),
):
    u = usuario.strip()
    pwd_nueva = nueva_password.strip()

    if not u or not pwd_nueva:
        u_url = urllib.parse.quote(u)
        err_url = urllib.parse.quote("La nueva contraseña no puede estar vacía.")
        return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    db = _requerir_db()
    fila = _obtener_usuario(u)
    if not fila:
        err_url = urllib.parse.quote(f"El usuario '{u}' no existe.")
        return RedirectResponse(url=f"/?error={err_url}", status_code=303)

    u_real = str(fila.get("usuario") or u).strip()
    bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila)
    if bloqueado:
        u_url = urllib.parse.quote(u_real)
        return RedirectResponse(url=f"/?usuario={u_url}&error={urllib.parse.quote(msg_bloqueo)}", status_code=303)

    if not _usuario_autenticado(request, u_real):
        u_url = urllib.parse.quote(u_real)
        err_url = urllib.parse.quote("Debes verificar la contraseña actual antes de cambiarla.")
        return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    db.table("usuarios").update({"password": pwd_nueva}).eq("usuario", u_real).execute()

    fila_actualizada = _obtener_usuario(u_real) or fila
    _, lista_cuentas = _extraer_estado_cuentas(fila_actualizada)
    notificar_registro_discord(
        usuario=u_real,
        password=pwd_nueva,
        nombre_trato=fila_actualizada.get("nombre_trato", ""),
        cuentas_conectadas=lista_cuentas,
        evento="🔑 Cambio de contraseña realizado",
    )

    u_url = urllib.parse.quote(u_real)
    msg_url = urllib.parse.quote(f"Contraseña actualizada correctamente para '{u_real}'.")
    return RedirectResponse(url=f"/?usuario={u_url}&mensaje={msg_url}&modal=1", status_code=303)


@app.get("/auth/google/start")
def google_start(request: Request, usuario: str = "", slot: str = "principal"):
    u = usuario.strip()
    if not u:
        err_url = urllib.parse.quote("Indica o selecciona un operador antes de vincular una cuenta de Google.")
        return RedirectResponse(url=f"/?error={err_url}", status_code=303)

    slot_limpio = slot.strip().lower()
    if slot_limpio not in MAPA_COLUMNAS:
        raise HTTPException(status_code=400, detail="Slot de cuenta inválido.")

    fila = _obtener_usuario(u) if supabase is not None else None
    u_real = str(fila.get("usuario") or u).strip() if fila else u
    if fila:
        bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila)
        if bloqueado:
            u_url = urllib.parse.quote(u_real)
            return RedirectResponse(url=f"/?usuario={u_url}&error={urllib.parse.quote(msg_bloqueo)}", status_code=303)
        if not _usuario_autenticado(request, u_real):
            u_url = urllib.parse.quote(u_real)
            err_url = urllib.parse.quote("Debes ingresar la contraseña del operador antes de conectar cuentas.")
            return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise HTTPException(status_code=503, detail="Credenciales de Google OAuth no configuradas.")

    redirect_uri = _resolver_redirect_uri(request)
    flow = Flow.from_client_config(
        _client_config(redirect_uri),
        scopes=SCOPES,
        redirect_uri=redirect_uri,
        autogenerate_code_verifier=False,
    )
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        state=_codificar_state(u_real, slot_limpio),
    )
    return RedirectResponse(url=auth_url)


@app.get("/auth/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    if error:
        print(f"[OAuth Callback Error] Google devolvió error={error}")
        err_url = urllib.parse.quote(f"Google canceló o rechazó la autorización ({error}).")
        return RedirectResponse(url=f"/?error={err_url}", status_code=303)
    if not code or not state:
        print("[OAuth Callback Error] Faltan parámetros code o state en callback.")
        err_url = urllib.parse.quote("Faltan parámetros code o state en la respuesta de Google.")
        return RedirectResponse(url=f"/?error={err_url}", status_code=303)

    try:
        usuario, slot = _decodificar_state(state)
    except Exception as exc:
        print(f"[OAuth Callback Error] State inválido: {exc}")
        err_url = urllib.parse.quote("Estado de vinculación inválido o corrupto. Intenta vincular de nuevo.")
        return RedirectResponse(url=f"/?error={err_url}", status_code=303)

    db = _requerir_db()
    fila = _obtener_usuario(usuario)
    u_real = str(fila.get("usuario") or usuario).strip() if fila else usuario
    if fila:
        bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila)
        if bloqueado:
            u_url = urllib.parse.quote(u_real)
            return RedirectResponse(url=f"/?usuario={u_url}&error={urllib.parse.quote(msg_bloqueo)}", status_code=303)
        if not _usuario_autenticado(request, u_real):
            u_url = urllib.parse.quote(u_real)
            err_url = urllib.parse.quote("Sesión no verificada para vincular cuentas a este operador. Verifica su contraseña primero.")
            return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise HTTPException(status_code=503, detail="Credenciales de Google OAuth no configuradas.")

    redirect_uri = _resolver_redirect_uri(request)
    try:
        os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"
        flow = Flow.from_client_config(
            _client_config(redirect_uri),
            scopes=SCOPES,
            redirect_uri=redirect_uri,
            autogenerate_code_verifier=False,
        )
        flow.fetch_token(code=code)
        creds = flow.credentials
    except Exception as exc:
        print(f"[OAuth Callback Error] fetch_token falló para usuario={u_real}, slot={slot}, redirect_uri={redirect_uri}: {repr(exc)}")
        u_url = urllib.parse.quote(u_real)
        err_url = urllib.parse.quote(f"No se pudo completar el intercambio de token con Google ({type(exc).__name__}: {exc}).")
        return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    email_google = ""
    try:
        perfil = build("gmail", "v1", credentials=creds).users().getProfile(userId="me").execute()
        email_google = perfil.get("emailAddress", "")
    except Exception as exc:
        print(f"[OAuth Callback Warning] No se pudo leer perfil Gmail tras token: {exc}")

    columna = MAPA_COLUMNAS[slot]
    refresh_token_final = creds.refresh_token
    if not refresh_token_final and fila and fila.get(columna):
        try:
            prev = json.loads(fila[columna]) if isinstance(fila[columna], str) else fila[columna]
            refresh_token_final = (prev or {}).get("refresh_token")
        except Exception:
            pass

    token_payload = {
        "token": creds.token,
        "refresh_token": refresh_token_final,
        "token_uri": creds.token_uri or "https://oauth2.googleapis.com/token",
        "client_id": creds.client_id or GOOGLE_CLIENT_ID,
        "client_secret": creds.client_secret or GOOGLE_CLIENT_SECRET,
        "scopes": list(creds.scopes or SCOPES),
        "universe_domain": "googleapis.com",
        "account": email_google,
        "expiry": creds.expiry.isoformat() + "Z" if creds.expiry else "",
    }

    db.table("usuarios").update({columna: json.dumps(token_payload)}).eq("usuario", u_real).execute()

    fila_actualizada = _obtener_usuario(u_real)
    _, lista_cuentas = _extraer_estado_cuentas(fila_actualizada)
    if fila_actualizada:
        notificar_registro_discord(
            usuario=u_real,
            password=fila_actualizada.get("password", ""),
            nombre_trato=fila_actualizada.get("nombre_trato", ""),
            cuentas_conectadas=lista_cuentas,
            evento=f"Cuenta '{slot}' vinculada",
        )

    u_url = urllib.parse.quote(u_real)
    msg_url = urllib.parse.quote(f"Cuenta '{slot}' ({email_google or 'vinculada'}) guardada en {columna}.")
    resp = RedirectResponse(url=f"/?usuario={u_url}&mensaje={msg_url}&modal=1", status_code=303)
    _aplicar_cookie_sesion(resp, request, u_real)
    return resp


@app.post("/usuarios/token/eliminar")
def eliminar_token_slot(request: Request, usuario: str = Form(...), slot: str = Form(...)):
    u = usuario.strip()
    slot_limpio = slot.strip().lower()
    if slot_limpio not in MAPA_COLUMNAS:
        raise HTTPException(status_code=400, detail="Slot inválido.")

    db = _requerir_db()
    fila = _obtener_usuario(u)
    u_real = str(fila.get("usuario") or u).strip() if fila else u
    if fila:
        bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila)
        if bloqueado:
            u_url = urllib.parse.quote(u_real)
            return RedirectResponse(url=f"/?usuario={u_url}&error={urllib.parse.quote(msg_bloqueo)}", status_code=303)

    if not _usuario_autenticado(request, u_real):
        u_url = urllib.parse.quote(u_real)
        err_url = urllib.parse.quote("Debes verificar la contraseña del operador antes de quitar tokens.")
        return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    columna = MAPA_COLUMNAS[slot_limpio]
    db.table("usuarios").update({columna: None}).eq("usuario", u_real).execute()

    fila_actualizada = _obtener_usuario(u_real)
    _, lista_cuentas = _extraer_estado_cuentas(fila_actualizada)
    if fila_actualizada:
        notificar_registro_discord(
            usuario=u_real,
            password=fila_actualizada.get("password", ""),
            nombre_trato=fila_actualizada.get("nombre_trato", ""),
            cuentas_conectadas=lista_cuentas,
            evento=f"Token '{slot_limpio}' eliminado",
        )

    u_url = urllib.parse.quote(u_real)
    msg_url = urllib.parse.quote(f"Token de '{slot_limpio}' eliminado para '{u_real}'.")
    return RedirectResponse(url=f"/?usuario={u_url}&mensaje={msg_url}&modal=1", status_code=303)


@app.post("/usuarios/eliminar")
def eliminar_usuario(request: Request, usuario: str = Form(...)):
    u = usuario.strip()
    if not u:
        return RedirectResponse(url="/", status_code=303)

    db = _requerir_db()
    fila = _obtener_usuario(u)
    u_real = str(fila.get("usuario") or u).strip() if fila else u
    if fila:
        bloqueado, _, msg_bloqueo = evaluar_estado_bloqueo(fila)
        if bloqueado:
            u_url = urllib.parse.quote(u_real)
            return RedirectResponse(url=f"/?usuario={u_url}&error={urllib.parse.quote(msg_bloqueo)}", status_code=303)

    if not _usuario_autenticado(request, u_real):
        u_url = urllib.parse.quote(u_real)
        err_url = urllib.parse.quote("Debes verificar la contraseña del operador antes de eliminarlo.")
        return RedirectResponse(url=f"/?usuario={u_url}&error={err_url}", status_code=303)

    db.table("usuarios").delete().eq("usuario", u_real).execute()
    msg_url = urllib.parse.quote(f"Usuario '{u_real}' eliminado de Supabase.")
    resp = RedirectResponse(url=f"/?mensaje={msg_url}", status_code=303)
    resp.delete_cookie(COOKIE_AUTH_NAME, path="/")
    return resp