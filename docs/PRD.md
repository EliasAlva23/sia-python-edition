# PRD — Documento de Requisitos del Producto

**SIA · Sistema de Asistencia Inteligente — plataforma multi-institución**  
Tech & Innovation Team · Institución inicial: IES N° 11  
Versión: diciembre de 2026 · Estado: piloto en Streamlit Community Cloud  

---

## 1. Resumen

SIA es una plataforma (SaaS) que varias instituciones de nivel superior usan con su propia identidad. Registra la asistencia de las clases con códigos QR firmados que cambian cada 10 segundos, muestra a docentes, estudiantes, Preceptoría y Rectoría la situación de cada cursada con gráficos fáciles de leer y alerta de forma temprana cuando un alumno puede perder la regularidad, combinando reglas de asistencia con un modelo de aprendizaje automático.

## 2. Problema

- La asistencia en papel es lenta, se pierde y no permite ver tendencias a tiempo.
- Los alumnos no saben cuántas faltas les quedan antes de quedar libres.
- Preceptoría necesita un comprobante formal por clase y un circuito ordenado de justificativos.
- Rectoría no tiene una vista consolidada por carrera, docente y período.

## 3. Objetivos

| Objetivo | Indicador de éxito |
|---|---|
| Tomar asistencia en menos de 2 minutos por curso | Presentes registrados por QR, PIN o credencial desde el inicio de la clase |
| Detectar riesgo de pérdida de regularidad antes del cierre del cuatrimestre | Alumnos alertados con al menos 3 clases de margen para recuperar |
| Entregar a Preceptoría un comprobante por clase | PDF disponible para el 100 % de las clases cerradas |
| Lectura inmediata de la situación | Cada panel analítico combina indicadores con gráficos de distinto tipo según el dato |
| Usable desde cualquier celular o computadora | Cero scroll horizontal; acceso completo sin scroll en escritorio; escáner en webcams y smartphones |

## 4. Usuarios

| Rol | Necesidades principales |
|---|---|
| Docente | Crear materias, abrir y cerrar clases, proyectar el QR, ver quién está en riesgo, exportar la planilla y presentar sus justificativos. |
| Estudiante | Dar presente en segundos, unirse a materias, conocer su situación y su historial, justificar ausencias y mostrar su credencial. |
| Preceptoría | Dar de alta docentes e invitarlos, vincular alumnos a materias, resolver justificativos, registrar la asistencia docente y consultar historiales. |
| Rectoría / Dirección | Ver la situación institucional por período, carrera y docente; gestionar carreras, materias, Preceptoría por carrera, personal y políticas académicas. |
| Administración general | Dar de alta instituciones y su identidad, administrar roles y habilitar funciones. |

## 5. Requisitos funcionales

### 5.1 Cuentas y sesión

| ID | Requisito |
|---|---|
| RF-01 | Sin registro público. El personal lo dan de alta Preceptoría (docentes), Rectoría (Preceptoría y roles) o la Administración general, con DNI, nombre y apellido validados. |
| RF-02 | Invitaciones de un solo uso por QR o enlace (vencen a las 72 horas) con clave temporal; al entrar, el cambio de contraseña es obligatorio. En la base se guarda solo el hash del token. |
| RF-03 | Los estudiantes crean su acceso desde el QR de una clase o de una materia (si la función está habilitada) o Preceptoría los vincula. |
| RF-04 | Inicio de sesión con DNI o correo; bloqueo de 15 minutos tras 5 intentos fallidos. |
| RF-05 | La sesión sobrevive a recargar la página (cookie con token aleatorio; en la base solo su hash). Expira tras 30 minutos sin actividad y a las 12 horas como máximo. |
| RF-06 | Multi-institución: una cuenta por persona (DNI) con roles por institución; acceso por enlace `?i=identificador`; cambio de perfil sin volver a ingresar. |
| RF-07 | Marca blanca: nombre, logo y colores por institución, configurados por la Administración general. |
| RF-08 | Validaciones: nombre y apellido obligatorios, solo letras, con mayúsculas correctas y partículas respetadas; DNI de 8 o 9 números (sin puntos ni espacios); correo con formato válido si se completa; contraseña de al menos 8 caracteres con letras y números. No se pide teléfono. |
| RF-09 | Institución de demostración aparte (`?i=demo`) con datos de prueba, que se recrea sola y no toca datos reales (se desactiva con `SIA_DEMO = "0"`). |

### 5.2 Carreras y materias

| ID | Requisito |
|---|---|
| RF-10 | Carreras por institución; dentro de cada carrera, Rectoría da de alta y edita sus materias y designa a Preceptoría de la carrera. |
| RF-11 | Materias con nombre, curso, comisión, turno, días, horario (cada 10 minutos), carrera, umbrales de regularidad y promoción, descripción y programa PDF (máx. 8 MB, verificado). |
| RF-12 | Código de inscripción `SIA-XXXXXX` y QR firmado, regenerables. |
| RF-13 | Resultado final de cada alumno (aprobado, reprobado, abandono), que alimenta el modelo de IA; baja de alumnos y archivo de materias. |
| RF-14 | Condición por materia: Promociona, Regular o Libre según los umbrales; Rectoría define los valores por defecto y la tolerancia de llegada tarde. |

### 5.3 Asistencia

| ID | Requisito |
|---|---|
| RF-20 | Abrir la clase del día (tema opcional); una clase por materia y por fecha. |
| RF-21 | QR dinámico firmado con `SIA_SECRET` y PIN de 6 dígitos que cambian juntos cada 10 segundos; se aceptan las 2 ventanas anteriores (unos 30 segundos de validez). Debajo del QR, una cuenta regresiva 10…1 sincronizada con el cambio, sin parpadeo. |
| RF-22 | Con la app publicada, el QR es un enlace: la cámara del celular abre la app y, tras ingresar, el presente se registra sin volver a escanear (hasta 10 minutos). |
| RF-23 | El docente escanea la credencial firmada del alumno con la cámara o la ingresa a mano (DNI o contenido, también con lector USB). |
| RF-24 | Un alumno tiene como máximo un registro por clase; las lecturas repetidas informan «ya tenía presente». |
| RF-25 | Llegada tarde automática después del inicio más la tolerancia; si la clase se reabre, los presentes posteriores cuentan como tarde. |
| RF-26 | Al cerrar la clase no se genera el PDF; el reporte se genera a pedido y se puede descargar desde el historial de clases o desde Preceptoría. |
| RF-27 | Preceptoría registra la asistencia de los docentes (general o por materia). No corrige la asistencia de los alumnos: solo cambia por justificativos aprobados. |
| RF-28 | Justificativos de alumnos y docentes: período con «Desde» anterior o igual a «Hasta», motivo obligatorio, comprobante opcional (PDF o imagen, máx. 10 MB) y sin dos envíos el mismo día. Preceptoría o el docente los aprueban o rechazan en lote; Preceptoría también los consulta y justifica manualmente. Aprobar marca como «justificado» las ausencias del período sin pisar presentes. |

### 5.4 Historial, alertas, gráficos y reportes

| ID | Requisito |
|---|---|
| RF-30 | «Mi historial» del estudiante: porcentaje y condición por materia, íconos por clase, evolución acumulada, estados semana a semana y detalle exportable con la forma de registro en español. |
| RF-31 | Historial del docente por materia elegida o de todas sus materias, con IA o reglas de riesgo y estadísticas. |
| RF-32 | Variedad de gráficos según el dato: dona para proporciones, líneas para evolución, curva clase a clase, recorrido acumulado coloreado por estado, áreas apiladas por estado, histograma por franjas de asistencia, dispersión con línea de tendencia y comparativa entre períodos, además de barras y mapa de calor. Paleta institucional, etiquetas en español y buen contraste en claro y oscuro. |
| RF-33 | Alerta de riesgo: banner al estudiante y aviso rojo en el panel docente cuando un alumno queda bajo el umbral, acumula 3 o más faltas consecutivas o el modelo estima 60 % o más de riesgo. |
| RF-34 | Planilla de asistencia del docente por día, por mes o del ciclo lectivo; historiales y reportes en Excel (y CSV donde corresponde) y envío a Google Drive. Si Drive no está activado, se explica por qué y qué hace falta. |

### 5.5 Rectoría / Dirección

| ID | Requisito |
|---|---|
| RF-40 | Resumen por período Diario, Semanal, Mensual o Anual con fecha de referencia y filtros por carrera y docente, enfocado en Carreras y Docencia. |
| RF-41 | Gráficos de condición de las cursadas, comparación de cada carrera con el período anterior, reparto de la asistencia, condición por carrera, relación entre la asistencia de los alumnos de cada docente y la del docente, y evolución. |
| RF-42 | Reporte institucional en Excel o Google Drive. |
| RF-43 | Gestión de carreras y materias, Preceptoría por carrera, personal y políticas académicas (regularidad, promoción y tardanza). |

## 6. Inteligencia artificial

- **Modelo:** Random Forest (scikit-learn, 300 árboles, profundidad máxima 6, clases balanceadas).
- **Variables:** porcentaje de asistencia, máximo de faltas consecutivas, faltas en las últimas 4 clases, tendencia, racha actual de faltas y cantidad de clases.
- **Entrenamiento:** instantáneas parciales del historial de cada alumno, etiquetadas con el resultado final cargado por el docente o, si no existe, con el desenlace de la asistencia. Validación cruzada agrupada por alumno (AUC).
- **Análisis por reglas de asistencia:** con poco historial (o si la Administración desactiva la IA) el riesgo se calcula con reglas transparentes y la interfaz lo informa.
- **Niveles:** ALTO, MEDIO y BAJO, con los motivos en lenguaje claro.

## 7. Requisitos no funcionales

| ID | Requisito |
|---|---|
| RNF-01 | Diseño responsivo sin scroll horizontal (verificado en 375 px y en escritorio). La pantalla de acceso entra completa sin scroll en escritorio desde 650 px de alto y queda centrada. |
| RNF-02 | Claro por defecto y modo oscuro coherente en paneles, controles y gráficos; contraste mínimo 4,5:1 en texto. |
| RNF-03 | Interfaz 100 % en español, incluidos los textos propios de Streamlit y del navegador. |
| RNF-04 | Contraseñas con PBKDF2-HMAC-SHA256, 200 000 iteraciones y sal por usuario. |
| RNF-05 | QR, credenciales e invitaciones firmados o con hash (HMAC-SHA256 con `SIA_SECRET`). |
| RNF-06 | Arranque seguro: el esquema se verifica y migra de forma idempotente en cada ejecución (versión actual: 8). |
| RNF-07 | Instalable como PWA; funciona en Streamlit Community Cloud sin servidores adicionales. |
| RNF-08 | Google Drive con permiso mínimo `drive.file`. |

## 8. Pila tecnológica

| Capa | Tecnología |
|---|---|
| Interfaz | Streamlit (componentes v2 para el escáner), CSS propio, Plotly |
| Lógica | Python 3.11, programación orientada a objetos |
| Datos | SQLite (`sqlite3`), pandas |
| IA | scikit-learn |
| QR | qrcode, OpenCV, pyzbar (servidor); BarcodeDetector o jsQR (navegador) |
| Reportes | fpdf2 (PDF), openpyxl (Excel), Pillow (credencial) |
| Integraciones | Google Drive API v3 con google-auth |

## 9. Limitaciones conocidas y riesgos

| Tema | Detalle y mitigación |
|---|---|
| Persistencia en Streamlit Cloud | El disco del contenedor es efímero: la base se pierde en reinicios o redespliegues. Sirve para pilotos; para el servicio comercial se requiere un volumen durable o una base externa (ver Arquitectura, sección 5). |
| Una sola base SQLite | Funciona con una instancia de la app; para varias en paralelo hace falta PostgreSQL. |
| Google Drive | Hasta que la institución no vincule una cuenta de Google y una carpeta compartida, el envío queda deshabilitado (se explica en pantalla) y se usa la descarga del Excel. |
| Elementos de Streamlit | El ocultamiento de elementos de Cloud y la traducción de sus textos dependen de su estructura actual; si Streamlit la cambia, hay que actualizar los selectores y las frases traducidas. |
| Escáner | Requiere https y permiso de cámara; si el navegador lo bloquea, quedan la foto, el PIN y el ingreso manual. |
| Precisión de la IA | Sin resultados finales cargados, las etiquetas se derivan de la propia asistencia y la precisión informada es optimista. |

## 10. Fuera de alcance (por ahora)

- Integración con el sistema de gestión académica del Ministerio.
- Notificaciones por correo o WhatsApp.
- Base de datos PostgreSQL gestionada y escalado horizontal.
