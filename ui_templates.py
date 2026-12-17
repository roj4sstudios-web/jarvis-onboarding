import html
import json
import urllib.parse


def render_onboarding_html(
    usuario: str = "",
    nombre_trato: str = "",
    mensaje: str = "",
    error: str = "",
    abrir_modal: bool = False,
    autenticado: bool = False,
    estado_cuentas: dict | None = None,
) -> str:
    u_limpio = usuario.strip()
    t_limpio = nombre_trato.strip()
    u_url = urllib.parse.quote(u_limpio)
    u_esc = html.escape(u_limpio, quote=True)
    t_esc = html.escape(t_limpio, quote=True)
    msg_esc = html.escape(mensaje, quote=True)
    err_esc = html.escape(error, quote=True)
    estado_cuentas = estado_cuentas or {}

    slots = [
        ("principal", "Cuenta Principal"),
        ("secundaria", "Cuenta Secundaria"),
        ("terciaria", "Cuenta Terciaria"),
        ("cuarta", "Cuenta Cuarta"),
    ]

    tarjetas_modal = ""
    for slot_key, slot_label in slots:
        slot_esc = html.escape(slot_key, quote=True)
        label_esc = html.escape(slot_label, quote=True)
        correo = estado_cuentas.get(slot_key, "")
        if correo:
            correo_esc = html.escape(str(correo), quote=True)
            badge = f"<span class='badge-ok'>✓ {correo_esc}</span>"
            acciones_slot = f"""
              <a class="btn-cyan-sm" href="/auth/google/start?usuario={u_url}&slot={slot_esc}">Cambiar</a>
              <form method="post" action="/usuarios/token/eliminar" style="display:inline;margin:0;">
                <input type="hidden" name="usuario" value="{u_esc}" />
                <input type="hidden" name="slot" value="{slot_esc}" />
                <button type="submit" class="btn-danger-sm" onclick="return confirm('¿Quitar el token de {label_esc}?')">Quitar</button>
              </form>
            """
        else:
            badge = "<span class='badge-pend'>Sin vincular</span>"
            acciones_slot = (
                f'<a class="btn-cyan-sm" href="/auth/google/start?usuario={u_url}&slot={slot_esc}">Conectar</a>'
            )

        tarjetas_modal += f"""
        <div class="slot-row">
          <div>
            <div class="slot-title">{label_esc}</div>
            {badge}
          </div>
          <div class="slot-actions">
            {acciones_slot}
          </div>
        </div>
        """

    alerta_html = ""
    if error:
        alerta_html = f"<div class='alert alert-err'>⚠️ {err_esc}</div>"
    elif mensaje:
        alerta_html = f"<div class='alert alert-ok'>✅ {msg_esc}</div>"

    modal_clase = "modal-backdrop open" if (abrir_modal and u_limpio and autenticado) else "modal-backdrop"

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="google-site-verification" content="Jw3-61CdbhMkgl-rqBXR-CcsER40ozI_3Uq6WrU8HlM" />
  <title>J.A.R.V.I.S · Rojas AppsPro — Portal de Operadores</title>
  <link rel="icon" type="image/png" href="/logotipo.png" />
  <style>
    :root {{
      --bg: #040b11;
      --panel: rgba(8, 22, 33, 0.92);
      --border: #0e7490;
      --cyan: #22d3ee;
      --cyan-glow: rgba(34, 211, 238, 0.25);
      --text: #e2e8f0;
      --muted: #64748b;
    }}
    *, *::before, *::after {{ box-sizing: border-box; font-family: 'Segoe UI', Consolas, sans-serif; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: radial-gradient(circle at 50% 25%, #0a1f2e 0%, var(--bg) 70%);
      color: var(--text);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: 24px 16px;
    }}
    .brand {{
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 8px;
      letter-spacing: 5px;
      font-weight: 700;
      font-size: 14px;
      color: var(--cyan);
      margin-bottom: 14px;
      text-transform: uppercase;
      text-align: center;
    }}
    .top-logo {{
      width: 68px;
      height: 68px;
      object-fit: contain;
      border-radius: 14px;
      filter: drop-shadow(0 0 12px rgba(34, 211, 238, 0.45));
    }}
    .hud-ring {{
      width: 144px;
      height: 144px;
      border-radius: 50%;
      border: 2px solid rgba(34, 211, 238, 0.35);
      box-shadow: 0 0 28px var(--cyan-glow), inset 0 0 20px rgba(34, 211, 238, 0.15);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      margin-bottom: -18px;
      z-index: 2;
      background: #06131d;
      position: relative;
    }}
    .hud-ring::before {{
      content: "";
      position: absolute;
      inset: 8px;
      border-radius: 50%;
      border: 3px dashed rgba(245, 158, 11, 0.65);
    }}
    .hud-ring small {{ font-size: 9px; letter-spacing: 2px; color: var(--muted); }}
    .hud-ring strong {{ font-size: 11px; color: #cbd5e1; margin-top: 4px; line-height: 1.3; }}

    .card {{
      width: 100%;
      max-width: 620px;
      background: var(--panel);
      border: 1px solid var(--border);
      box-shadow: 0 0 35px rgba(6, 182, 212, 0.16);
      border-radius: 12px;
      padding: 34px 28px 24px;
    }}
    .app-summary {{
      background: rgba(4, 13, 20, 0.75);
      border: 1px solid rgba(34, 211, 238, 0.24);
      border-radius: 8px;
      padding: 12px 14px;
      margin-bottom: 18px;
    }}
    .app-summary-title {{
      margin: 0 0 6px;
      font-size: 14px;
      color: var(--cyan);
      letter-spacing: 0.6px;
      text-align: center;
    }}
    .app-summary-desc {{
      margin: 0;
      font-size: 12.5px;
      line-height: 1.55;
      color: #cbd5e1;
      text-align: center;
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }}
    @media (max-width: 600px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}

    .field {{ margin-bottom: 14px; position: relative; }}
    label {{
      display: block;
      font-size: 11px;
      letter-spacing: 1.5px;
      text-transform: uppercase;
      color: var(--cyan);
      margin-bottom: 6px;
    }}
    .input-wrap {{
      position: relative;
      display: flex;
      align-items: center;
    }}
    input {{
      width: 100%;
      background: #040d14;
      border: 1px solid #155e75;
      color: #f8fafc;
      padding: 11px 38px 11px 12px;
      border-radius: 6px;
      font-size: 14px;
      outline: none;
      transition: border-color 0.2s, box-shadow 0.2s;
    }}
    input:focus {{
      border-color: var(--cyan);
      box-shadow: 0 0 12px var(--cyan-glow);
    }}
    input:disabled {{
      opacity: 0.55;
      cursor: not-allowed;
    }}
    .eye-btn {{
      position: absolute;
      right: 10px;
      background: none;
      border: none;
      color: #94a3b8;
      cursor: pointer;
      font-size: 15px;
      padding: 4px;
    }}
    .eye-btn:hover {{ color: var(--cyan); }}

    .user-status {{
      font-size: 11px;
      margin-top: 4px;
      min-height: 15px;
    }}
    .status-bad {{ color: #f87171; }}
    .status-ok {{ color: #34d399; }}

    .actions {{
      display: flex;
      gap: 10px;
      margin-top: 10px;
      flex-wrap: wrap;
    }}
    .btn-primary {{
      flex: 1;
      background: linear-gradient(90deg, #0891b2, #06b6d4);
      color: #03151e;
      font-weight: 700;
      letter-spacing: 1px;
      text-transform: uppercase;
      border: none;
      border-radius: 6px;
      padding: 12px 16px;
      cursor: pointer;
    }}
    .btn-primary:disabled {{
      opacity: 0.45;
      cursor: not-allowed;
    }}
    .btn-clear {{
      background: transparent;
      color: #94a3b8;
      border: 1px solid #334155;
      border-radius: 6px;
      padding: 12px 14px;
      cursor: pointer;
      font-size: 12px;
      letter-spacing: 1px;
      text-transform: uppercase;
    }}
    .btn-clear:hover {{
      border-color: #f87171;
      color: #fca5a5;
    }}

    .direct-jarvis-box {{
      margin-top: 14px;
      padding-top: 12px;
      border-top: 1px solid rgba(34, 211, 238, 0.2);
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 8px;
      text-align: center;
    }}
    .direct-jarvis-text {{
      font-size: 11px;
      letter-spacing: 1.3px;
      color: #7cc4d1;
      text-transform: uppercase;
    }}
    .btn-direct-jarvis {{
      display: block;
      width: 100%;
      padding: 10px 14px;
      background: rgba(4, 13, 20, 0.85);
      border: 1px solid rgba(34, 211, 238, 0.45);
      border-radius: 6px;
      color: var(--cyan);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 1.6px;
      text-transform: uppercase;
      text-decoration: none;
      transition: all 0.2s ease;
    }}
    .btn-direct-jarvis:hover {{
      background: rgba(34, 211, 238, 0.16);
      border-color: var(--cyan);
      box-shadow: 0 0 14px var(--cyan-glow);
      color: #e6fbff;
    }}

    .manage-bar {{
      margin-top: 14px;
      padding: 10px 12px;
      background: rgba(15, 23, 42, 0.7);
      border: 1px dashed #164e63;
      border-radius: 8px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
      font-size: 12px;
    }}
    .btn-manage {{
      background: #0e7490;
      color: #fff;
      border: none;
      border-radius: 6px;
      padding: 8px 13px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
    .btn-manage:hover {{ background: #06b6d4; color: #04131c; }}

    .btn-danger-sm {{
      background: rgba(127, 29, 29, 0.75);
      color: #fecaca;
      border: 1px solid #ef4444;
      border-radius: 6px;
      padding: 7px 11px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
    .btn-danger-sm:hover {{ background: #dc2626; color: #fff; }}

    .alert {{
      padding: 10px 14px;
      border-radius: 6px;
      font-size: 13px;
      margin-bottom: 16px;
    }}
    .alert-ok {{ background: rgba(6, 78, 59, 0.65); border: 1px solid #10b981; color: #a7f3d0; }}
    .alert-err {{ background: rgba(127, 29, 29, 0.65); border: 1px solid #ef4444; color: #fecaca; }}

    .hud-footer {{
      margin-top: 16px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      font-size: 10px;
      letter-spacing: 1.5px;
      color: var(--muted);
      border-top: 1px solid rgba(14, 116, 144, 0.35);
      padding-top: 12px;
    }}
    .privacy-link {{
      color: var(--cyan);
      text-decoration: none;
      font-weight: 600;
    }}
    .privacy-link:hover {{
      text-decoration: underline;
    }}

    .modal-backdrop {{
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(2, 6, 12, 0.82);
      backdrop-filter: blur(4px);
      align-items: center;
      justify-content: center;
      z-index: 50;
      padding: 16px;
    }}
    .modal-backdrop.open {{ display: flex; }}
    .modal-box {{
      width: 100%;
      max-width: 510px;
      max-height: 90vh;
      overflow-y: auto;
      background: #071622;
      border: 1px solid var(--cyan);
      box-shadow: 0 0 35px rgba(34, 211, 238, 0.25);
      border-radius: 12px;
      padding: 22px;
    }}
    .modal-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 12px;
    }}
    .modal-header h3 {{ margin: 0; font-size: 16px; color: var(--cyan); letter-spacing: 1px; }}
    .close-modal {{
      background: none;
      border: none;
      color: #94a3b8;
      font-size: 20px;
      cursor: pointer;
    }}
    .slot-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 10px 12px;
      background: #040d14;
      border: 1px solid #164e63;
      border-radius: 8px;
      margin-bottom: 10px;
      gap: 8px;
    }}
    .slot-actions {{ display: flex; gap: 6px; align-items: center; }}
    .slot-title {{ font-size: 13px; font-weight: 600; color: #e2e8f0; }}
    .badge-ok {{ font-size: 11px; color: #34d399; }}
    .badge-pend {{ font-size: 11px; color: #64748b; }}
    .btn-cyan-sm {{
      background: #0891b2;
      color: #fff;
      text-decoration: none;
      padding: 7px 11px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 600;
    }}
    .btn-cyan-sm:hover {{ background: #06b6d4; color: #04131c; }}
  </style>
</head>
<body>
  <div class="brand">
    <img src="/logotipo.png" alt="J.A.R.V.I.S · Rojas AppsPro Logo" class="top-logo" />
    <span>◈ J.A.R.V.I.S · Rojas AppsPro</span>
  </div>

  <div class="hud-ring">
    <small>LOCKED</small>
    <strong>Protect by Rojas<br/>AppsPro</strong>
  </div>

  <div class="card">
    <section class="app-summary" aria-label="Acerca de la aplicación">
      <h1 class="app-summary-title">J.A.R.V.I.S · Rojas AppsPro</h1>
      <p class="app-summary-desc">
        Portal de registro y vinculación OAuth para operadores de <strong>J.A.R.V.I.S · Rojas AppsPro</strong>.
        Permite configurar perfiles de operador y conectar de forma autorizada cuentas de Google para asistir en la
        gestión de correos (Gmail), agenda y recordatorios (Google Calendar y Tasks) y archivos de trabajo (Google Drive)
        según las instrucciones explícitas del usuario.
      </p>
    </section>

    {alerta_html}

    <form id="registroForm" method="post" action="/usuarios/crear" autocomplete="off">
      <div class="grid-2">
        <div class="field">
          <label for="usuario">Usuario (ID Operador)</label>
          <div class="input-wrap">
            <input id="usuario" name="usuario" value="{u_esc}" placeholder="Ej: Rojas_03" required />
          </div>
          <div id="userStatus" class="user-status"></div>
        </div>

        <div class="field">
          <label for="nombre_trato">Nombre de Trato</label>
          <div class="input-wrap">
            <input id="nombre_trato" name="nombre_trato" value="{t_esc}" placeholder="Ej: Señor / Reyes" required />
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="field">
          <label for="password">Contraseña</label>
          <div class="input-wrap">
            <input id="password" type="password" name="password" placeholder="••••••••" required />
            <button type="button" class="eye-btn" onclick="toggleSecret('password', this)" title="Mostrar/Ocultar">👁️</button>
          </div>
        </div>

        <div class="field">
          <label for="gemini_api_key">Gemini API Key (Opcional)</label>
          <div class="input-wrap">
            <input id="gemini_api_key" type="password" name="gemini_api_key" placeholder="AIza..." />
            <button type="button" class="eye-btn" onclick="toggleSecret('gemini_api_key', this)" title="Mostrar/Ocultar">👁️</button>
          </div>
        </div>
      </div>

      <div class="actions">
        <button id="btnGuardar" type="submit" class="btn-primary">Registrar Operador</button>
        <button type="button" class="btn-clear" onclick="limpiarCampos()">Limpiar</button>
      </div>

      <div class="direct-jarvis-box">
        <span class="direct-jarvis-text">¿Ya tienes cuenta? No necesitas registrarte</span>
        <a href="https://jarvis-asistente-nxdl.onrender.com/login" class="btn-direct-jarvis">
          Ir a J.A.R.V.I.S
        </a>
      </div>
    </form>

    <div id="manageBar" class="manage-bar" style="display: {'flex' if u_limpio else 'none'};">
      <span>Operador existente: <strong id="activeUserLabel">{u_esc}</strong></span>
      <div class="slot-actions">
        <button type="button" class="btn-manage" onclick="solicitarAcceso('cuentas')">Cuentas / Tokens</button>
        <button type="button" class="btn-danger-sm" onclick="solicitarAcceso('eliminar')">Eliminar usuario</button>
      </div>
    </div>

    <div class="hud-footer">
      <span>● SECURITY PROTOCOL</span>
      <a href="/privacidad" class="privacy-link">Política de Privacidad</a>
      <span>J.A.R.V.I.S · Rojas AppsPro</span>
    </div>
  </div>

  <!-- Modal de verificación de contraseña para operadores existentes -->
  <div id="modalAuth" class="modal-backdrop">
    <div class="modal-box">
      <div class="modal-header">
        <h3>Verificar Contraseña · <span id="authUserTitle">{u_esc}</span></h3>
        <button type="button" class="close-modal" onclick="cerrarModalAuth()">✕</button>
      </div>
      <p style="font-size:12px;color:#94a3b8;margin-top:0;">
        Este operador ya existe. Ingresa su contraseña para continuar (máx. 3 intentos, luego bloqueo de 24h):
      </p>
      <div class="field">
        <label for="authPasswordInput">Contraseña del Operador</label>
        <div class="input-wrap">
          <input id="authPasswordInput" type="password" placeholder="Ingresa la contraseña" />
          <button type="button" class="eye-btn" onclick="toggleSecret('authPasswordInput', this)">👁️</button>
        </div>
        <div id="authErrorMsg" class="user-status status-bad"></div>
      </div>
      <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px;">
        <button type="button" class="btn-clear" onclick="cerrarModalAuth()">Cancelar</button>
        <button id="btnVerificarPwd" type="button" class="btn-manage" onclick="confirmarPassword()">Verificar</button>
      </div>
    </div>
  </div>

  <!-- Modal de cuentas, cambio de contraseña y eliminación -->
  <div id="modalCuentas" class="{modal_clase}">
    <div class="modal-box">
      <div class="modal-header">
        <h3>Vincular / Quitar Cuentas · <span id="modalUserTitle">{u_esc}</span></h3>
        <button type="button" class="close-modal" onclick="cerrarModal()">✕</button>
      </div>
      <p style="font-size:12px;color:#94a3b8;margin-top:0;">
        Conecta, reemplaza o quita los tokens de Google de este operador:
      </p>
      {tarjetas_modal}

      <form method="post" action="/usuarios/cambiar-password" style="margin:14px 0;padding-top:12px;border-top:1px solid #164e63;">
        <input type="hidden" name="usuario" value="{u_esc}" />
        <label for="nuevaPasswordInput">Cambiar Contraseña del Operador</label>
        <div style="display:flex;gap:8px;align-items:center;">
          <div class="input-wrap" style="flex:1;">
            <input id="nuevaPasswordInput" type="password" name="nueva_password" placeholder="Nueva contraseña" required />
            <button type="button" class="eye-btn" onclick="toggleSecret('nuevaPasswordInput', this)">👁️</button>
          </div>
          <button type="submit" class="btn-manage">Actualizar</button>
        </div>
      </form>

      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:14px;">
        <form method="post" action="/usuarios/eliminar" style="margin:0;" onsubmit="return confirm('¿Eliminar este usuario por completo?')">
          <input type="hidden" name="usuario" value="{u_esc}" />
          <button type="submit" class="btn-danger-sm">Eliminar usuario</button>
        </form>
        <button type="button" class="btn-clear" onclick="cerrarModal()">Cerrar</button>
      </div>
    </div>
  </div>

  <script>
    let timerCheck = null;
    let accionPendiente = "cuentas";
    let operadorAutenticado = {json.dumps(bool(autenticado and u_limpio))};

    document.getElementById("authPasswordInput").addEventListener("keydown", (e) => {{
      if (e.key === "Enter") {{
        e.preventDefault();
        confirmarPassword();
      }}
    }});

    function toggleSecret(inputId, btn) {{
      const inp = document.getElementById(inputId);
      if (!inp) return;
      if (inp.type === "password") {{
        inp.type = "text";
        btn.textContent = "🙈";
      }} else {{
        inp.type = "password";
        btn.textContent = "👁️";
      }}
    }}

    function abrirModalCuentas() {{
      const u = document.getElementById("usuario").value.trim();
      if (!u) return;
      document.getElementById("modalUserTitle").textContent = u;
      document.getElementById("modalCuentas").classList.add("open");
    }}

    function cerrarModal() {{
      document.getElementById("modalCuentas").classList.remove("open");
    }}

    function cerrarModalAuth() {{
      document.getElementById("modalAuth").classList.remove("open");
      const pwdInp = document.getElementById("authPasswordInput");
      pwdInp.value = "";
      pwdInp.disabled = false;
      document.getElementById("btnVerificarPwd").disabled = false;
      document.getElementById("authErrorMsg").textContent = "";
    }}

    async function solicitarAcceso(accion) {{
      const u = document.getElementById("usuario").value.trim();
      if (!u) return;
      accionPendiente = accion;

      try {{
        const res = await fetch(`/api/check-usuario?usuario=${{encodeURIComponent(u)}}`);
        const data = await res.json();
        if (data.bloqueado) {{
          const st = document.getElementById("userStatus");
          st.textContent = `🔒 ${{data.mensaje_bloqueo || "Operador bloqueado"}}`;
          st.className = "user-status status-bad";
          return;
        }}
        operadorAutenticado = Boolean(data.autenticado);
      }} catch (e) {{
        console.error(e);
      }}

      if (operadorAutenticado) {{
        if (accion === "eliminar") {{
          if (confirm(`¿Eliminar permanentemente al usuario "${{u}}" de Supabase?`)) {{
            enviarEliminarUsuario(u);
          }}
        }} else {{
          abrirModalCuentas();
        }}
        return;
      }}

      document.getElementById("authUserTitle").textContent = u;
      const pwdInp = document.getElementById("authPasswordInput");
      pwdInp.value = "";
      pwdInp.disabled = false;
      document.getElementById("btnVerificarPwd").disabled = false;
      document.getElementById("authErrorMsg").textContent = "";
      document.getElementById("modalAuth").classList.add("open");
      pwdInp.focus();
    }}

    function enviarEliminarUsuario(u) {{
      const form = document.createElement("form");
      form.method = "post";
      form.action = "/usuarios/eliminar";
      const inp = document.createElement("input");
      inp.type = "hidden";
      inp.name = "usuario";
      inp.value = u;
      form.appendChild(inp);
      document.body.appendChild(form);
      form.submit();
    }}

    async function confirmarPassword() {{
      const u = document.getElementById("usuario").value.trim();
      const pwdInp = document.getElementById("authPasswordInput");
      const btnVer = document.getElementById("btnVerificarPwd");
      const pwd = pwdInp.value;
      const errEl = document.getElementById("authErrorMsg");

      const res = await fetch("/api/verificar-operador", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ usuario: u, password: pwd }}),
      }});
      const data = await res.json();

      if (!res.ok || !data.ok) {{
        errEl.textContent = data.error || "Contraseña incorrecta.";
        if (data.bloqueado) {{
          pwdInp.disabled = true;
          btnVer.disabled = true;
        }}
        return;
      }}

      operadorAutenticado = true;
      cerrarModalAuth();

      if (accionPendiente === "eliminar") {{
        if (confirm(`¿Eliminar permanentemente al usuario "${{u}}" de Supabase?`)) {{
          enviarEliminarUsuario(u);
        }}
      }} else {{
        window.location.href = `/?usuario=${{encodeURIComponent(u)}}&modal=1`;
      }}
    }}

    function limpiarCampos() {{
      document.getElementById("usuario").value = "";
      document.getElementById("nombre_trato").value = "";
      document.getElementById("password").value = "";
      document.getElementById("gemini_api_key").value = "";
      document.getElementById("manageBar").style.display = "none";
      operadorAutenticado = false;
      const status = document.getElementById("userStatus");
      status.textContent = "";
      status.className = "user-status";
      document.getElementById("btnGuardar").disabled = false;
      document.getElementById("usuario").focus();
    }}

    document.getElementById("usuario").addEventListener("input", (e) => {{
      const val = e.target.value.trim();
      const status = document.getElementById("userStatus");
      const btn = document.getElementById("btnGuardar");
      const bar = document.getElementById("manageBar");
      const activeLbl = document.getElementById("activeUserLabel");

      operadorAutenticado = false;
      clearTimeout(timerCheck);
      if (!val) {{
        status.textContent = "";
        btn.disabled = false;
        bar.style.display = "none";
        return;
      }}

      timerCheck = setTimeout(async () => {{
        try {{
          const res = await fetch(`/api/check-usuario?usuario=${{encodeURIComponent(val)}}`);
          const data = await res.json();
          operadorAutenticado = Boolean(data.autenticado);
          if (data.existe) {{
            if (data.bloqueado) {{
              status.textContent = `🔒 ${{data.mensaje_bloqueo || "Operador bloqueado"}}`;
              status.className = "user-status status-bad";
              bar.style.display = "none";
            }} else {{
              status.textContent = "✖ Ese usuario ya existe. Verifica su contraseña para gestionar cuentas o eliminarlo.";
              status.className = "user-status status-bad";
              activeLbl.textContent = val;
              bar.style.display = "flex";
            }}
            btn.disabled = true;
          }} else {{
            status.textContent = "✔ Nombre de usuario disponible";
            status.className = "user-status status-ok";
            btn.disabled = false;
            bar.style.display = "none";
          }}
        }} catch (err) {{
          console.error(err);
        }}
      }}, 300);
    }});
  </script>
</body>
</html>
"""