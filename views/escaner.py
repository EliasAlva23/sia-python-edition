"""Escáner QR en vivo con selector de cámara (MediaDevices API), para PC y celulares.

Reemplaza a `st.camera_input`, que solo saca fotos y usa la cámara por defecto del navegador (en PC con
varias webcams, o con la webcam ocupada por otra app, fallaba sin explicación). Este componente:
  * lista las cámaras con `enumerateDevices()` y deja elegir; recuerda la elección en el navegador;
  * prefiere la cámara trasera en celulares (`facingMode: environment`);
  * decodifica en vivo, sin sacar fotos: `BarcodeDetector` nativo si existe (Chrome Android/macOS, Safari)
    o jsQR como alternativa universal (Chrome/Edge en Windows no traen BarcodeDetector);
  * explica en español cada error (permiso denegado, cámara en uso, sin cámara, sitio sin https);
  * evita lecturas repetidas: el mismo código no se vuelve a enviar durante unos segundos.

Usa `st.components.v2` (Streamlit ≥ 1.50): el JavaScript corre en la página y devuelve el texto leído a
Python con `setTriggerValue`, que provoca una única recarga con el valor.
"""
from __future__ import annotations

import streamlit as st

from views.styles import modo_oscuro

_HTML = """
<div class="sia-esc">
  <ol class="pasos">
    <li>Si el navegador te pregunta, tocá <b>«Permitir»</b> para usar la cámara.</li>
    <li>Apuntá al código QR y mantenelo dentro del recuadro.</li>
    <li>Se lee solo: no hace falta sacar foto ni tocar nada.</li>
  </ol>
  <div class="barra">
    <label class="etiqueta-camara" hidden>Cámara
      <select class="camara" aria-label="Elegir cámara"></select>
    </label>
    <button type="button" class="cambiar" hidden>Cambiar de cámara</button>
    <button type="button" class="alternar">Pausar cámara</button>
  </div>
  <div class="visor">
    <video playsinline muted></video>
    <div class="mira"></div>
  </div>
  <div class="estado" role="status">Preparando la cámara…</div>
  <button type="button" class="reintentar" hidden>Reintentar</button>
</div>
"""

_CSS = """
.sia-esc { font-family: 'Inter', system-ui, sans-serif; max-width: 100%; }
.pasos { margin: 0 0 .6rem; padding-left: 1.3rem; color: #26344A; font-size: .95rem; line-height: 1.45; }
.pasos li { margin: .1rem 0; }
.barra { display: flex; gap: .5rem; flex-wrap: wrap; align-items: flex-end; margin-bottom: .5rem; }
.etiqueta-camara { flex: 1 1 200px; min-width: 0; display: grid; gap: .2rem; font-size: .85rem; font-weight: 600; color: #26344A; }
.etiqueta-camara[hidden] { display: none; }
.camara { width: 100%; min-width: 0; max-width: 100%; padding: .5rem .6rem; border-radius: 8px;
  border: 1px solid #73897D; background: #fff; color: #111827; font: inherit; font-size: .95rem; font-weight: 400; }
button { border-radius: 6px; border: 1px solid #D1D5DB; background: #fff; color: #111827; padding: .45rem .9rem;
  font: inherit; font-size: .9rem; font-weight: 500; cursor: pointer; }
button:hover { background: #F1F3F6; }
.visor { position: relative; width: 100%; aspect-ratio: 4 / 3; background: #111827; border-radius: 8px;
  overflow: hidden; }
video { width: 100%; height: 100%; object-fit: cover; display: block; }
.mira { position: absolute; inset: 18%; border: 2px solid rgba(255,255,255,.9); border-radius: 10px;
  box-shadow: 0 0 0 9999px rgba(0,0,0,.25); transition: border-color .15s ease; pointer-events: none; }
.sia-esc.leido .mira { border-color: #0ca30c; }
.estado { margin-top: .5rem; font-size: .88rem; color: #374151; background: #F1F3F6; border-left: 3px solid #6B7280;
  border-radius: 6px; padding: .5rem .7rem; overflow-wrap: anywhere; }
.estado.error { background: #FDF2F2; border-left-color: #d03b3b; color: #7f1d1d; }
.reintentar { margin-top: .5rem; }
.sia-esc.oscuro .pasos, .sia-esc.oscuro .etiqueta-camara { color: #E1E8EF; }
.sia-esc.oscuro .camara, .sia-esc.oscuro button { background: #101A2B; color: #EEF0EC; border-color: #667E94; }
.sia-esc.oscuro button:hover { background: #1D3147; }
.sia-esc.oscuro .estado { background: #1D3147; color: #E1E8EF; border-left-color: #B8C7D5; }
.sia-esc.oscuro .estado.error { background: #3A1E24; color: #FFD7D7; border-left-color: #FFA9A9; }
"""

_JS = """
export default function (component) {
  const { parentElement, data, setTriggerValue } = component;
  const raiz = parentElement.querySelector('.sia-esc');
  const select = raiz.querySelector('.camara');
  const video = raiz.querySelector('video');
  const estadoEl = raiz.querySelector('.estado');
  const btnAlternar = raiz.querySelector('.alternar');
  const btnReintentar = raiz.querySelector('.reintentar');
  const btnCambiar = raiz.querySelector('.cambiar');
  const opciones = data || {};
  const etiquetaCamara = raiz.querySelector('.etiqueta-camara');
  raiz.classList.toggle('oscuro', !!opciones.oscuro);
  const CLAVE = 'sia_camara_' + (opciones.perfil || 'general');
  const ESPERA = opciones.espera_ms || 4000;
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  let stream = null, timer = null, detector = null, pausado = false, ultimo = '', ultimoTs = 0, contador = 0, vivo = true;

  const estado = (texto, error) => { estadoEl.textContent = texto; estadoEl.classList.toggle('error', !!error); btnReintentar.hidden = !error; };

  async function cargarJsQR() {
    if (window.jsQR) return;
    await new Promise((ok, falla) => {
      const s = document.createElement('script');
      s.src = 'https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.min.js';
      s.onload = ok; s.onerror = falla; document.head.appendChild(s);
    });
  }
  async function prepararDecodificador() {
    if ('BarcodeDetector' in window) {
      try {
        const formatos = await window.BarcodeDetector.getSupportedFormats();
        if (formatos.includes('qr_code')) { detector = new window.BarcodeDetector({ formats: ['qr_code'] }); return; }
      } catch (e) { /* sigue con jsQR */ }
    }
    await cargarJsQR();
  }
  function detener() {
    if (timer) { clearTimeout(timer); timer = null; }
    if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null; }
  }
  // Los navegadores nombran las cámaras en inglés y con jerga técnica («camera2 0, facing back»,
  // «Back Ultra Wide Camera»): se traducen a nombres simples en español.
  function nombresCamaras(camaras) {
    const cuenta = {};
    return camaras.map((c, i) => {
      const l = (c.label || '').toLowerCase();
      let tipo = 'Cámara ' + (i + 1);
      if (/back|rear|environment|trasera|posterior/.test(l)) tipo = 'Cámara trasera';
      else if (/front|user|frontal|facetime|selfie|delantera/.test(l)) tipo = 'Cámara frontal';
      else if (/webcam|integrated|integrada|built-in|usb|hd camera|camera|cámara/.test(l)) tipo = 'Cámara de la computadora';
      let extra = '';
      if (/ultra|wide|gran angular/.test(l)) extra = ' (gran angular)';
      else if (/tele|zoom/.test(l)) extra = ' (zoom)';
      else if (/dual|triple/.test(l)) extra = ' (combinada)';
      const base = tipo + extra;
      cuenta[base] = (cuenta[base] || 0) + 1;
      return { base, n: cuenta[base] };
    }).map(x => cuenta[x.base] > 1 ? x.base + ' ' + x.n : x.base);
  }
  async function listarCamaras(actual) {
    const camaras = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');
    const nombres = nombresCamaras(camaras);
    select.innerHTML = '';
    camaras.forEach((c, i) => {
      const o = document.createElement('option');
      o.value = c.deviceId; o.textContent = nombres[i]; o.title = c.label || '';
      select.appendChild(o);
    });
    if (actual) select.value = actual;
    etiquetaCamara.hidden = camaras.length < 2;
    btnCambiar.hidden = camaras.length < 2;
    return camaras;
  }
  // Pasos concretos para volver a dar permiso, según el dispositivo.
  function ayudaPermiso() {
    const ua = navigator.userAgent || '';
    if (/iPhone|iPad|iPod/.test(ua)) return ' En iPhone: tocá «aA» (o el ícono de la izquierda de la dirección) → ' +
      '«Configuración del sitio web» → «Cámara» → «Permitir», y después «Reintentar».';
    if (/Android/.test(ua)) return ' En Android: tocá el candado (o el ícono de ajustes) junto a la dirección → ' +
      '«Permisos» → «Cámara» → «Permitir», y después «Reintentar».';
    return ' En la computadora: hacé clic en el candado junto a la dirección → «Cámara» → «Permitir» y después «Reintentar».';
  }
  function mensajeError(e) {
    const tipo = e && e.name;
    const textos = {
      NotAllowedError: 'El navegador tiene bloqueada la cámara para esta página.' + ayudaPermiso() +
        ' Mientras tanto podés usar el PIN o el código.',
      SecurityError: 'El navegador no deja usar la cámara en esta dirección. Abrí la app desde el enlace oficial (empieza con https) o usá el PIN.',
      NotFoundError: 'No encontramos ninguna cámara en este dispositivo. Usá el PIN o el ingreso manual.',
      NotReadableError: 'Otra aplicación está usando la cámara (por ejemplo, Zoom, Meet o WhatsApp). Cerrala y tocá «Reintentar».',
      OverconstrainedError: 'La cámara elegida ya no está disponible. Elegí otra en la lista «Cámara».',
      AbortError: 'La cámara tardó en responder. Tocá «Reintentar».',
    };
    return textos[tipo] || 'No se pudo abrir la cámara. Tocá «Reintentar»; si sigue sin funcionar, usá el PIN o el ingreso manual.';
  }
  // Si la cámara elegida está ocupada o no responde, se prueban las demás antes de mostrar un error.
  async function abrirAlguna(deviceId) {
    try { return await abrir(deviceId); }
    catch (e) {
      if (e.name !== 'NotReadableError' && e.name !== 'AbortError' && e.name !== 'OverconstrainedError') throw e;
      const otras = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput' && d.deviceId && d.deviceId !== deviceId);
      for (const otra of otras) {
        try { return await navigator.mediaDevices.getUserMedia({ video: { deviceId: { exact: otra.deviceId } }, audio: false }); }
        catch (e2) { /* se prueba la siguiente */ }
      }
      throw e;
    }
  }
  async function abrir(deviceId) {
    const base = { width: { ideal: 1280 }, height: { ideal: 720 } };
    if (deviceId) {
      try { return await navigator.mediaDevices.getUserMedia({ video: { ...base, deviceId: { exact: deviceId } }, audio: false }); }
      catch (e) { if (e.name !== 'OverconstrainedError' && e.name !== 'NotFoundError') throw e; }
    }
    try { return await navigator.mediaDevices.getUserMedia({ video: { ...base, facingMode: { ideal: opciones.preferir || 'environment' } }, audio: false }); }
    catch (e) {
      if (e.name === 'NotAllowedError' || e.name === 'SecurityError') throw e;
      return await navigator.mediaDevices.getUserMedia({ video: true, audio: false });  // cualquier cámara
    }
  }
  async function iniciar(deviceId) {
    detener();
    if (!window.isSecureContext) {
      estado('La cámara solo funciona en una dirección segura (https). Abrí la app desde su enlace oficial o usá el PIN.', true); return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      estado('Este navegador no permite usar la cámara. Probá con Chrome o Safari actualizados, o usá el PIN.', true); return;
    }
    try {
      const permiso = navigator.permissions && await navigator.permissions.query({ name: 'camera' });
      if (permiso && permiso.state === 'denied') { estado(mensajeError({ name: 'NotAllowedError' }), true); return; }
    } catch (e) { /* Safari y Firefox no informan el permiso: se pide directamente */ }
    estado('Abriendo la cámara… Si aparece un aviso del navegador, tocá «Permitir».');
    const demora = setTimeout(() => estado('Esperando tu permiso: buscá el aviso del navegador (arriba o abajo de la ' +
      'pantalla) y tocá «Permitir».'), 6000);
    try {
      let guardada = null; try { guardada = localStorage.getItem(CLAVE); } catch (e) {}
      stream = await abrirAlguna(deviceId || guardada);
      clearTimeout(demora);
      if (!vivo) { detener(); return; }
      video.srcObject = stream;
      await video.play().catch(() => {});
      const actual = stream.getVideoTracks()[0].getSettings().deviceId;
      try { if (actual) localStorage.setItem(CLAVE, actual); } catch (e) {}
      await listarCamaras(actual);
      await prepararDecodificador();
      pausado = false; btnAlternar.textContent = 'Pausar cámara';
      estado('Cámara lista. Apuntá al código QR y mantenelo dentro del recuadro.');
      bucle();
    } catch (e) {
      clearTimeout(demora);
      detener();
      estado(mensajeError(e), true);
    }
  }
  function decodificarFrame() {
    if (detector) return detector.detect(video).then(r => (r[0] && r[0].rawValue) || null);
    const escala = Math.min(1, 720 / Math.max(video.videoWidth, 1));
    canvas.width = Math.floor(video.videoWidth * escala); canvas.height = Math.floor(video.videoHeight * escala);
    if (!canvas.width || !canvas.height) return Promise.resolve(null);
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const codigo = window.jsQR(img.data, img.width, img.height, { inversionAttempts: 'attemptBoth' });
    return Promise.resolve(codigo ? codigo.data : null);
  }
  async function bucle() {
    if (!stream || pausado || !vivo) return;
    if (video.readyState >= 2) {
      try {
        const texto = await decodificarFrame();
        if (texto) leido(texto);
      } catch (e) { /* frame inválido: se reintenta */ }
    }
    timer = setTimeout(bucle, 150);
  }
  function leido(texto) {
    const ahora = Date.now();
    if (texto === ultimo && ahora - ultimoTs < ESPERA) return;  // misma credencial: no repetir
    ultimo = texto; ultimoTs = ahora; contador += 1;
    raiz.classList.add('leido'); setTimeout(() => raiz.classList.remove('leido'), 600);
    if (navigator.vibrate) navigator.vibrate(60);
    estado('¡Código leído! Registrando…');
    setTriggerValue('codigo', { texto: texto, n: contador, ts: ahora });
  }

  select.addEventListener('change', () => iniciar(select.value));
  btnCambiar.addEventListener('click', () => {
    const opcionesCam = Array.from(select.options);
    if (opcionesCam.length < 2) return;
    const siguiente = opcionesCam[(select.selectedIndex + 1) % opcionesCam.length];
    select.value = siguiente.value;
    iniciar(siguiente.value);
  });
  btnReintentar.addEventListener('click', () => iniciar(select.value || null));
  btnAlternar.addEventListener('click', () => {
    if (pausado || !stream) { iniciar(select.value || null); }
    else { pausado = true; detener(); btnAlternar.textContent = 'Reanudar cámara'; estado('Cámara en pausa. Tocá «Reanudar cámara» para seguir leyendo.'); }
  });
  iniciar(null);
  return () => { vivo = false; detener(); };
}
"""

_componente = st.components.v2.component("sia_escaner_qr", html=_HTML, css=_CSS, js=_JS)


def _sin_accion() -> None:
    """El valor leído se procesa en la recarga que dispara el componente."""


def escaner_qr(clave: str, perfil: str = "general", preferir: str = "environment") -> str | None:
    """Muestra el escáner y devuelve el texto de un QR recién leído (una sola vez por lectura)."""
    resultado = _componente(
        key=f"escaner_{clave}",
        data={"perfil": perfil, "preferir": preferir, "espera_ms": 8000, "oscuro": modo_oscuro()},
        on_codigo_change=_sin_accion,
    )
    valor = getattr(resultado, "codigo", None)
    if not isinstance(valor, dict) or not valor.get("texto"):
        return None
    marca = (valor.get("texto"), valor.get("ts"))
    if st.session_state.get(f"_escaner_ultimo_{clave}") == marca:
        return None
    st.session_state[f"_escaner_ultimo_{clave}"] = marca
    return str(valor["texto"])
