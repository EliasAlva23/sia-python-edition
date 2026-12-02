# Arquitectura del Sistema — SIA

**Sistema de Asistencia Inteligente — plataforma multi-institución**  
Tech & Innovation Team · Institución inicial: Instituto de Educación Superior N° 11  
Versión del documento: diciembre de 2026 (esquema de datos v8)  

---

## 1. Visión general

SIA es una aplicación web en **Streamlit** organizada en cuatro capas:

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| Presentación | `views/` | Paneles por perfil, componentes visuales, gráficos, escáner QR, traducción de la interfaz, PWA y estilos. |
| Dominio | `models/` | Clases de negocio (POO): personas, cuentas e invitaciones, instituciones, materias, asistencia de alumnos y docentes, justificativos, datos de demostración y predictor de IA. |
| Infraestructura | `core/` | Base de datos, sesiones, seguridad, validaciones, fechas, reportes PDF/Excel y Google Drive. |
| Utilidades | `utils/` | Generación y lectura de códigos QR y de la credencial del alumno. |

Flujo de una acción típica: la vista (`views/`) recibe la interacción, llama a un método del modelo (`models/`), que valida y persiste mediante `core/database.py`; la vista vuelve a dibujarse con el resultado.

## 2. Estructura del repositorio

```
sia-python-edition/
├── app.py                      Punto de entrada: arranque seguro, enlaces QR, sesión y ruteo por perfil
├── seed_init.py                Verifica e inicializa la base de datos
├── requirements.txt            Dependencias de Python
├── packages.txt                Paquetes del sistema (libzbar0, fonts-dejavu-core)
├── README.md                   Guía de uso y despliegue
├── .streamlit/                 config.toml y plantilla de Secrets
├── assets/                     Logos (institución inicial y Tech & Innovation Team)
├── static/                     PWA: manifiesto e íconos
├── core/
│   ├── database.py             Esquema SQLite v8, migraciones y asegurar_esquema()
│   ├── sesiones.py             Sesiones persistentes (token en cookie, hash en la base)
│   ├── security.py             Hash de contraseñas, firmas HMAC, lectura de Secrets
│   ├── validaciones.py         Nombres, DNI, correo, fechas y opciones de los selectores
│   ├── tiempo.py               Fecha y hora en la zona horaria institucional
│   ├── reportes.py             PDF de la clase, planillas Excel y nombres de los métodos de registro
│   └── drive.py                Subida de archivos a Google Drive
├── models/
│   ├── persona.py              Persona (abstracta), Estudiante, Docente, Preceptor, Directivo, Administrador
│   ├── cuentas.py              Altas sin registro público, claves temporales, invitaciones y bajas
│   ├── institucion.py          Instituciones, carreras, Preceptoría por carrera, roles y opciones del sistema
│   ├── materia.py              Materia: cursada, inscripciones, clases, reapertura y programa PDF
│   ├── asistencia.py           RegistroAsistencia: QR y PIN de 10 s, tardanzas, marcado idempotente
│   ├── asistencia_docente.py   Asistencia del personal docente (registro, historial y períodos)
│   ├── justificativo.py        Justificativos: alta, aprobación en lote y justificación manual
│   ├── demo.py                 Institución de demostración con datos de prueba
│   └── predictor_ia.py         PredictorRiesgoIA: Random Forest y análisis por reglas
├── utils/
│   └── qr.py                   QR de clase, inscripción, invitación y credencial; lectura con OpenCV / pyzbar
├── views/
│   ├── auth.py                 Acceso, invitaciones, alta desde la clase, sesión y cambio de contraseña
│   ├── alumno.py               Panel del estudiante
│   ├── docente.py              Panel docente (Materias, Clase en vivo, Lector QR, Historial, Justificativos)
│   ├── preceptor.py            Panel de Preceptoría
│   ├── directivo.py            Panel de Rectoría / Dirección
│   ├── superadmin.py           Administración general
│   ├── personal.py             Altas del personal y credenciales temporales (compartido)
│   ├── formulario_materia.py   Campos de alta y edición de materias (compartido)
│   ├── config_institucion.py   Identidad visual y umbrales académicos
│   ├── justificativos.py       Bandeja, consulta, justificación manual y formulario personal
│   ├── graficos.py             Gráficos Plotly con estilo único (ver 3.7)
│   ├── escaner.py              Escáner QR en vivo (st.components.v2 + MediaDevices)
│   ├── exportar.py             Excel, CSV, Google Drive y aviso de Drive no activado
│   ├── idioma.py               Traducción al español de los textos de Streamlit y del navegador
│   ├── pwa.py                  PWA y ocultamiento de elementos de Streamlit Cloud
│   └── styles.py               Tokens por institución, paleta, tipografía, indicadores y estilos
├── scripts/
│   └── drive_autorizar.py      Autoriza Google Drive (se ejecuta una vez)
├── tests/                      Pruebas con pytest y AppTest
└── docs/                       Informes del sistema (.md y .pdf) y su generador
```

## 3. Módulos principales

### 3.1 `app.py`

1. Configura la página y llama a `asegurar_esquema()` **en cada ejecución**, antes de cualquier consulta (ver 3.2.2).
2. Captura los enlaces que se abren con la cámara del celular: `?asistencia=` (QR de clase, se valida en el momento), `?inscribir=` (QR de materia), `?invitacion=` (alta del personal) y `?credencial=` (credencial del alumno; si quien la abre es un docente con clase abierta, registra el presente).
3. Restaura la sesión desde la cookie, aplica la identidad de la institución, inyecta estilos, PWA y la traducción de la interfaz, arma la barra lateral y deriva al panel del perfil activo. Al panel docente le pasa el contenedor superior de la barra lateral para la carrera y la materia activa.

### 3.2 Modelo de datos (SQLite)

| Tabla | Contenido |
|---|---|
| `instituciones` | Clientes del SaaS: identificador del enlace, nombre, logo, colores, umbrales, tolerancia de tardanza, activa |
| `carreras` / `docente_carreras` / `preceptor_carreras` | Carreras de cada institución, carreras asignadas a cada docente y Preceptoría designada por carrera |
| `usuarios` | DNI, nombre, apellido, correo, hash y sal de la contraseña, cambio de clave pendiente |
| `membresias` | Roles de cada persona en cada institución |
| `sesiones` | Hash del token de la cookie, perfil activo, vencimiento y último uso |
| `invitaciones` | Hash del token de invitación, rol, vencimiento (72 h) y uso único |
| `materias` / `materia_programas` | Datos de cursada, umbrales, código, docente, institución y carrera; programa PDF aparte |
| `inscripciones` | Alumno y materia, fecha, resultado final y observación (motivo de la vinculación) |
| `clases` | Una por materia y fecha: tema, abierta o cerrada y si fue reabierta |
| `asistencias` | Una por alumno y clase (`UNIQUE`): estado, método, quién y cuándo registró |
| `asistencia_docente` | Asistencia del personal docente por fecha (general o por materia) |
| `justificativos` | Persona (alumno o docente), materia o todas, período, motivo, comprobante y estado |
| `clase_reportes` | PDF de la clase, generado a pedido |
| `intentos_login` | Intentos de acceso para el bloqueo temporal |
| `config` | Versión del esquema, clave HMAC y opciones del sistema |

Las migraciones son automáticas e idempotentes: `init_db()` crea tablas e índices faltantes y agrega columnas (`_MIGRACIONES`) sin perder datos. Versión de esquema actual: **8** (agrega `clases.reabierta` e `inscripciones.observacion`).

### 3.2.1 Cuentas, roles y sesiones

- **Sin registro público** (`models/cuentas.py`): el personal se da de alta con clave temporal e invitación de un solo uso (QR o enlace, 72 horas); al entrar, el cambio de contraseña es obligatorio. Los estudiantes crean su acceso desde el QR de una clase o de una materia. Las validaciones de DNI y nombres se aplican también en el modelo (`_datos_nuevos`), no solo en la pantalla.
- **Administración general:** DNIs listados en `SIA_SUPERADMINS`; el primer ingreso usa `SIA_SUPERADMIN_CLAVE_INICIAL` y luego obliga a cambiarla.
- `core/sesiones.py`: token aleatorio en la cookie; la base guarda solo su hash SHA-256.
- **Demostración** (`models/demo.py`): institución «Instituto Demo SIA» (`?i=demo`) con personal, 14 alumnos, materias, historial y justificativos; se recrea sola y queda separada de las instituciones reales.

### 3.2.2 Arranque e inicialización de la base

`core/database.py` expone `asegurar_esquema()`: comprueba con una consulta liviana que estén las tablas clave y que la versión sea la actual; si algo falta, toma un *lock*, vuelve a comprobar y ejecuta `init_db()`. Si la base no se puede preparar, la app muestra un mensaje y se detiene sin traceback.

**Por qué no se usa `st.cache_resource`:** en Streamlit Cloud el proceso de Python sobrevive a las actualizaciones del repositorio; una migración cacheada podría no volver a correr tras publicar un esquema nuevo. La comprobación por ejecución cuesta una consulta y elimina ese riesgo.

### 3.3 Asistencia por QR

| Código | Formato | Quién lo escanea |
|---|---|---|
| QR de clase (dinámico) | `SIA:C:<clase>:<ventana>:<firma>` o enlace `?asistencia=` | Estudiante |
| PIN | 6 dígitos derivados de la misma ventana | Estudiante (sin cámara) |
| Credencial | Contenido firmado o enlace `?credencial=` (fija) | Docente |
| Inscripción | `SIA:ENROLL:<código>:<firma>` o enlace `?inscribir=` | Estudiante |
| Invitación | Enlace `?invitacion=` (un solo uso) | Personal nuevo |

Las firmas son HMAC-SHA256 con `SIA_SECRET`. La ventana del QR dinámico dura **10 segundos** (`VENTANA_SEGUNDOS`) y se aceptan las 2 anteriores (`VENTANAS_GRACIA`). El marcado es idempotente por la restricción `UNIQUE(clase_id, estudiante_id)`. Un presente posterior al inicio más la tolerancia, o registrado después de reabrir la clase, se guarda como tarde.

**QR en pantalla sin parpadeo:** un fragmento de Streamlit (`st.fragment`, cada 30 s) envía al navegador los QR y PIN de las 4 ventanas siguientes. Un script los va mostrando según la hora (corregida con la del servidor), con la cuenta regresiva 10…1 y una barra: la imagen se reemplaza, no se recarga.

### 3.4 Escáner en vivo (`views/escaner.py`)

Componente `st.components.v2`: `getUserMedia` abre la cámara (la elegida, la recordada o la trasera), decodifica cada 150 ms con `BarcodeDetector` o jsQR, envía el código a Python en una única recarga y muestra los errores en español con «Reintentar».

### 3.5 Reportes y Google Drive

- `core/reportes.py`: PDF de la clase con fpdf2 (generado a pedido, nunca al cerrar la clase) y Excel con openpyxl. `METODOS_REGISTRO` traduce los métodos (`qr_clase` → «QR de clase», `qr_credencial` → «QR credencial», `pin` → «PIN», etc.) para tablas y exportaciones.
- `core/drive.py`: subida multipart a Drive API v3 con permiso `drive.file`.
- `views/exportar.py`: si Drive no está configurado, el botón queda deshabilitado y `aviso_drive()` muestra a todo el ancho por qué y qué se necesita.

### 3.6 Sistema visual, idioma e interfaz responsiva

- **Tokens de diseño** (`views/styles.py`): se generan en cada ejecución a partir de la institución activa, en claro y oscuro, con contraste automático del acento.
- **Pantalla de acceso:** la página de acceso usa un contenedor flexible de alto completo y centra el contenido con márgenes automáticos (nunca recorta si el contenido es más alto que la ventana). En escritorio la tarjeta crece con la ventana hasta 700 px y centra el formulario; en celular el contenido arranca arriba.
- **Traducción** (`views/idioma.py`): script que corre en el documento de la app (en Streamlit Cloud la app está en un iframe de otro origen, así que no se accede a la página contenedora). Marca `lang="es"` y reemplaza textos, `placeholder`, `aria-label` y `title` conocidos con un diccionario y patrones («Limit 10MB per file» → «Máx. 10 MB por archivo», «Help for X» → «Ayuda sobre X», fechas), también en lo que aparece después.
- **Componentes:** `kpi_grid` (indicadores con anillo), `tarjeta_materia` (situación por materia con barra y marcas de regularidad y promoción), `tabla_html` (tarjetas en pantallas angostas), `grilla_historial`, `banner_riesgo`, `panel_login`.

### 3.7 Gráficos (`views/graficos.py`)

Todos pasan por `mostrar()`, que aplica `estilo_plotly` (tipografía, grilla fina, leyenda debajo, colores de claro u oscuro) y luego permite ajustes propios de cada tipo.

| Función | Gráfico |
|---|---|
| `tendencia` | Línea de evolución con la línea de regularidad (con un solo punto, el eje muestra una semana alrededor) |
| `dona` | Proporciones con el dato principal en el centro |
| `histograma` | Franjas de 10 puntos de asistencia coloreadas por condición |
| `dispersion` | Un punto por persona, color por grupo, tamaño opcional y línea de tendencia (`guia=True`, mínimos cuadrados) |
| `comparativa_periodos` | Dos períodos por grupo unidos por un tramo verde o rojo |
| `clase_a_clase` | Presencia por clase (área con línea), a partir de `presencia_por_clase()` |
| `trayectoria` | Asistencia acumulada con cada clase pintada según su estado |
| `estados_por_periodo` | Áreas apiladas de presente, tarde, justificado y ausente por semana (o por mes en períodos largos) |
| `barras`, `condicion_apilada`, `ranking_riesgo`, `mapa_asistencia`, `importancias` | Barras, barras 100 %, ranking por riesgo, mapa de calor y peso de cada factor de la IA |

Reglas: una serie usa el color institucional, varias usan la paleta categórica validada en orden fijo y los estados usan siempre los mismos colores (presente verde, tarde ámbar, justificado azul, ausente rojo), con leyenda o texto.

## 4. Configuración (Secrets)

| Clave | Uso |
|---|---|
| `SIA_SECRET` | Clave HMAC de QR, credenciales e invitaciones. **Obligatoria en producción.** |
| `SIA_SUPERADMINS` / `SIA_SUPERADMIN_CLAVE_INICIAL` | DNIs de la Administración general y su clave del primer ingreso. |
| `SIA_PUBLIC_URL` | URL pública para que los QR sean enlaces (opcional; se detecta sola). |
| `SIA_TZ` / `SIA_SESSION_MINUTES` | Zona horaria y minutos de inactividad (opcionales). |
| `SIA_DB_PATH` | Ruta de la base (para un volumen durable). |
| `SIA_DEMO` / `SIA_DEMO_CLAVE` | Activar o desactivar la institución de demostración y su clave. |
| `SIA_DRIVE_FOLDER_ID` | Carpeta de destino en Google Drive. |
| `SIA_DRIVE_SERVICE_ACCOUNT` | JSON de la cuenta de servicio (modo 1). |
| `SIA_DRIVE_CLIENT_ID`, `SIA_DRIVE_CLIENT_SECRET`, `SIA_DRIVE_REFRESH_TOKEN` | Cuenta de Google autorizada (modo 2). |

### Google Drive

**Modo 1 — Cuenta de servicio (Google Workspace con Unidades compartidas):** crear una cuenta de servicio con la API de Drive habilitada, compartir con su correo una carpeta dentro de una Unidad compartida (rol Editor) y cargar `SIA_DRIVE_SERVICE_ACCOUNT` y `SIA_DRIVE_FOLDER_ID`.

**Modo 2 — Cuenta de Google autorizada (sirve con cuentas @gmail.com):** crear un «ID de cliente de OAuth» de tipo App de escritorio, ejecutar una vez `python scripts/drive_autorizar.py client_secret.json` y pegar en Secrets los valores que muestra, más `SIA_DRIVE_FOLDER_ID`.

Mientras Drive no esté configurado, los botones «Enviar a Google Drive» aparecen deshabilitados y un aviso explica, en lenguaje simple, que falta vincular una cuenta de Google de la institución y elegir la carpeta compartida, y que mientras tanto se puede descargar el Excel.

## 5. Despliegue y persistencia de datos

### 5.1 Streamlit Community Cloud (estado actual)

1. Subir el repositorio a GitHub y crear la app apuntando a `app.py`.
2. Cargar los Secrets (al menos `SIA_SECRET` y `SIA_SUPERADMINS`).
3. `packages.txt` instala `libzbar0` (lectura de QR) y `fonts-dejavu-core` (tildes en la credencial); `requirements.txt`, las dependencias de Python.
4. Cada actualización del repositorio se aplica sola; la base se migra en la primera ejecución.

**Limitación:** el disco del contenedor es efímero. La base sobrevive a recargas y sesiones, pero se pierde al reiniciar o redesplegar. La institución de demostración se recrea sola; los datos reales no. Sirve para demostraciones y pilotos.

### 5.2 Opciones para producción (modelo SaaS)

| Opción | Cómo se implementa | Cuándo conviene |
|---|---|---|
| **A. Contenedor con volumen durable** (recomendada a corto plazo) | Docker en un proveedor con discos persistentes, volumen en `/data` y `SIA_DB_PATH=/data/database.db`. Sin cambios de código. | Una instancia con decenas de instituciones. |
| **B. Copias continuas** (complemento de A) | Litestream hacia S3, R2 o GCS, o `.backup` diario con retención. | Siempre que se use SQLite en producción. |
| **C. Base externa gestionada** (mediano plazo) | PostgreSQL gestionado; requiere adaptar `core/database.py` y portar las migraciones. **Todavía no está implementado.** | Varias instancias, alta disponibilidad o auditoría. |

Recomendación: pasar a **A + B** antes de incorporar instituciones con datos reales y planificar **C** cuando el volumen lo justifique.

## 6. Verificación

| Control | Herramienta |
|---|---|
| Sintaxis de todos los módulos | `python -m compileall` |
| Estilo y errores comunes | `ruff check --select E,F,W,B,I` |
| Flujos (QR de 10 s, reapertura y tardanza, justificativos, validaciones, Preceptoría por carrera, períodos de Rectoría, acceso) | `pytest` (40 pruebas) |
| Todos los paneles y pestañas en claro y oscuro, historiales de Preceptoría y docente con todas sus materias | `streamlit.testing.v1.AppTest` |
| Acceso sin scroll y centrado (1366×650, 1366×768, 1920×950, 375 px), QR con cuenta regresiva, gráficos, traducción y aviso de Drive | Navegador real, claro y oscuro |

## 7. Generación de estos documentos

Los PDF de `docs/` (incluidas las guías por panel de `docs/paneles/`) se generan a partir de los `.md`, con DejaVu Sans si está instalada (`fonts-dejavu-core`) o Arial como alternativa; el generador verifica que la fuente tenga todos los caracteres de cada documento:

```
pip install markdown fpdf2
python docs/generar_pdfs.py
```
