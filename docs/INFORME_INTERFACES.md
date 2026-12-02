# Informe de Interfaces — SIA

**Sistema de Asistencia Inteligente — plataforma multi-institución**  
Tech & Innovation Team · Institución inicial: Instituto de Educación Superior N° 11  
Versión del documento: diciembre de 2026 (esquema de datos v8)  

---

## 1. Principios de diseño

| Principio | Cómo se aplica |
|---|---|
| Identidad institucional (marca blanca) | Cada institución tiene nombre, logo, color principal y color secundario propios. Se aplican al acceso, encabezados, botones, indicadores, gráficos de una serie y reportes PDF. Se llega por el enlace `…/?i=identificador`. La identidad la configura la Administración general. |
| Paleta base de SIA | Azul marino profundo `#142033`, azul acero `#2E5772`, verde azulado `#3F7C70`, verde oliva `#70812B` y fondo claro `#EEF0EC`. |
| Sobriedad | Superficies planas, bordes finos, esquinas redondeadas y un solo color de acento por pantalla. Rojo, ámbar y verde se reservan para estados y siempre van con texto. |
| Tipografía | Plus Jakarta Sans (400 a 800), con Inter y la fuente del sistema como respaldo. |
| Contraste | El texto sobre el color institucional se elige solo (blanco o marino). En modo oscuro el acento se aclara hasta 4,5:1. |
| Modo claro y oscuro | Claro por defecto; interruptor «Modo oscuro» en la barra lateral y en el acceso. Gráficos, tablas, avisos y el QR de la clase se ajustan a los dos modos. |
| Todo en español | Los textos propios de Streamlit y del navegador («No results», «Upload», «Select all», «10MB per file», etiquetas de accesibilidad de fechas y contraseñas, meses y días) se traducen al español (`views/idioma.py`). La página se marca como `lang="es"`. |
| Cero scroll horizontal | Las tablas pasan a tarjetas en pantallas angostas, los indicadores se ordenan de a dos y las columnas se apilan. Verificado en 375 px (celular) y en escritorio de 1366×650 a 1920×950. |
| Gráficos según el dato | Se elige el tipo de gráfico que mejor muestra cada relación (ver sección 2.1). |
| Lenguaje cotidiano | Mensajes que explican qué pasó y qué hacer, sin tecnicismos. |

## 2. Elementos comunes a todas las vistas

- **Encabezado:** logo de la institución, nombre, título del panel y bajada.
- **Barra lateral:** marca de la institución, nombre, rol y DNI de la persona, selector de perfil (si tiene varios roles o instituciones), interruptor de modo oscuro, cambio de contraseña, cerrar sesión y aviso de expiración (30 minutos sin actividad; recargar la página no cierra la sesión). En el panel docente, además, la carrera y la materia activa arriba de todo.
- **Indicadores:** grilla de tarjetas con anillo de progreso (de a dos en celulares).
- **Validaciones de formularios:** nombre y apellido obligatorios, solo letras y con mayúsculas correctas (respetando partículas como «de», «del», «la»); DNI de 8 o 9 números (se limpian puntos y espacios); correo con formato válido si se completa; fechas «Desde» anteriores o iguales a «Hasta»; motivos obligatorios; sin envíos duplicados.
- **Exportaciones:** botones de Excel (y CSV donde corresponde) y «Enviar a Google Drive». Si Drive todavía no está activado, el botón aparece deshabilitado y debajo un aviso a todo el ancho explica por qué y qué hace falta para activarlo.
- **Aviso global:** si la Administración general publica un aviso, aparece arriba de cada panel.
- **Pie de página:** logo y la leyenda «Desarrollado por Tech & Innovation Team · Tec. Sup. Ciencia de Datos» (una sola vez, al pie).
- **Elementos ocultos:** menú nativo de Streamlit, botones de GitHub, Share y Deploy, insignia «Hosted with Streamlit», «Manage app» y las ayudas en inglés de los formularios.

### 2.1 Tipos de gráficos

Todos usan Plotly con la tipografía de la app, la paleta institucional, etiquetas y tooltips en español y contraste verificado en claro y oscuro.

| Tipo | Para qué se usa | Dónde |
|---|---|---|
| Dona | Proporciones de un total, con el dato principal en el centro | Condición de todas las cursadas (Rectoría) |
| Línea de evolución | Tendencias en el tiempo, con la línea de regularidad | Rectoría (por día, semana, mes o año), docente (semanal), alumno (asistencia acumulada) |
| Curva clase a clase | Porcentaje de presentes en cada clase, en orden cronológico | Docente («Clases anteriores») y Preceptoría (historial de clases de un docente) |
| Recorrido acumulado | Asistencia acumulada con cada clase pintada según su estado | Preceptoría (historial de alumno y de docente) |
| Áreas apiladas | Cuántas clases fueron presente, tarde, justificado o ausente cada semana | Alumno («Mi historial»), docente y Preceptoría |
| Histograma | Cómo se reparten los porcentajes de asistencia en franjas de 10 puntos, coloreadas por condición | Rectoría y docente |
| Dispersión | Relación entre dos datos, un punto por persona | Docente: asistencia y faltas de cada alumno, por nivel de riesgo. Rectoría: asistencia de los alumnos de cada docente frente a su propia asistencia o sus clases dictadas, con una línea de tendencia punteada |
| Comparativa | Dos períodos por grupo, unidos por un tramo verde si subió y rojo si bajó | Rectoría (carreras frente al período anterior) y docente (materias: últimas 4 semanas frente a las 4 anteriores) |
| Barras | Magnitudes y composiciones por grupo | Condición por carrera (barras 100 %), día de la semana, ranking de riesgo, peso de cada factor de la IA |
| Mapa de calor | Presente o ausente de cada alumno en cada clase | Docente |

## 3. Pantalla de acceso

| Elemento | Detalle |
|---|---|
| Tarjeta dividida | Izquierda: panel con el color de la institución, logo, «Tu asistencia, al día» y tres beneficios; ocupa siempre todo el alto de la tarjeta, también con el aviso de cierre de sesión. Derecha: el formulario. En celulares el panel queda arriba y se resume. |
| Proporción y centrado | En escritorio la pantalla entra completa sin scroll desde 650 px de alto; la tarjeta queda centrada en la ventana y crece con ella hasta 700 px, con el formulario centrado adentro. Si el contenido es más alto que la pantalla no se recorta: se desplaza. En celular arranca arriba. |
| Institución | Si se entró por `?i=identificador` o el navegador la recuerda, ya viene elegida; si hay varias, aparece un selector. Toda la pantalla se recolorea con su identidad. |
| Iniciar sesión | Usuario (DNI o correo) y contraseña, «Recordarme en este dispositivo» y bloqueo temporal tras 5 intentos fallidos. Si la persona tiene varios perfiles, elige con cuál entrar. |
| Sin registro público | No hay pestaña «Crear cuenta». El personal recibe una invitación (QR o enlace de un solo uso) y los estudiantes crean su acceso desde el QR de una clase o de una materia. Debajo del formulario se explica que el acceso o la clave los da Preceptoría. |
| Invitaciones | Al abrir un QR o enlace de invitación vigente, la persona entra directo a «Creá tu contraseña»; el cambio es obligatorio antes de ver el panel. |
| QR pendiente | Si la persona llegó escaneando el QR de una clase, una tarjeta le indica que ingrese; al terminar, el presente o la inscripción se registran solos. Si es su primera vez, puede crear su acceso de estudiante desde ahí. |

## 4. Panel del Estudiante

Arriba de las pestañas: alerta de riesgo (banner rojo bajo el umbral, ámbar con faltas seguidas) e indicadores de asistencia general, presentes, ausencias y materias.

| Pestaña | Contenido |
|---|---|
| Dar presente | Materias con clase en curso, escáner en vivo del QR proyectado, alternativa con foto y PIN de 6 dígitos. |
| Unirme a una materia | Código `SIA-XXXXXX` o escáner del QR de inscripción; lista de mis materias con horario y descarga del programa en PDF. |
| Mi historial | Tarjetas por materia sin anillos: condición con su color, porcentaje, clases asistidas y una barra con las marcas de regularidad (continua) y promoción (punteada), más cuánto falta para el siguiente umbral; avisos, historial con un ícono por clase, **evolución de la asistencia acumulada** (línea) y **mis clases semana a semana** (áreas apiladas por estado). El detalle clase por clase muestra fecha, materia, estado, **cómo se registró** («QR de clase», «QR credencial», «PIN», «Manual», «Preceptoría», «Justificativo») y hora; se descarga en CSV o Excel con esos mismos nombres. |
| Justificativos | Formulario con período (Desde ≤ Hasta), motivo obligatorio y comprobante opcional (PDF o imagen, máx. 10 MB). No permite enviar dos justificativos el mismo día. Lista de los presentados y su estado. |
| Mi credencial | Tarjeta con QR firmado que el docente escanea para dar el presente; descarga en PNG. Abierto con la cámara del celular, el QR lleva a la app y valida la credencial. |

## 5. Panel del Docente

Barra lateral: «Trabajando en» con la **carrera** y la **materia activa**. Arriba a la derecha del encabezado, la **alerta de riesgo** (ícono rojo con la cantidad de alumnos en riesgo; al tocarlo muestra el detalle).

| Pestaña | Contenido |
|---|---|
| Materias | Alta y edición (nombre, curso, comisión, turno, días, horario cada 10 minutos, umbrales, descripción y programa PDF), código y QR de inscripción, indicadores, alumnos inscriptos con su resultado final y baja de alumnos. |
| Clase en vivo | Sin clase abierta: tema opcional, «Iniciar clase de hoy» o «Reabrir»; **curva de presencia clase a clase** y, debajo, el listado de clases anteriores con descarga del PDF de cualquier clase cerrada. Con clase en curso: QR y PIN que cambian juntos cada 10 segundos con una cuenta regresiva 10…1 y una barra debajo (sin parpadeo), presentes en tiempo real y registro manual. Al cerrar la clase no se genera el PDF: se descarga cuando se lo pide. Si la clase se reabre, los presentes posteriores se registran como tarde. |
| Lector QR | Dos modos: Cámara (credencial del alumno) y Manual (DNI o contenido de la credencial; sirve con lectores USB). |
| Historial y estadísticas | Exportación de la planilla de asistencia por día, por mes o del ciclo lectivo completo (Excel y Google Drive). «Elegir materia» o «Todas las materias»; indicadores de promoción, regularidad y libres; historial por alumno; alerta de riesgo con IA o reglas; gráficos: evolución semanal, estados por semana, histograma, dispersión asistencia/faltas por riesgo, comparativa de las últimas 4 semanas (con varias materias), día de la semana, mapa de calor y ranking; exportación a Excel y Drive. |
| Justificativos | Formulario para presentar su propio justificativo (con las mismas validaciones que el del alumno) y la bandeja de justificativos de sus alumnos, con «Ver» (ojito) cuando hay comprobante. |

**Reporte PDF de la clase:** encabezado institucional; materia, curso, comisión, fecha, tema y docente; resumen de presentes, tardes, justificados y ausentes; listado alfabético con estado, hora y forma de registro; espacio para firmas.

## 6. Panel de Preceptoría

| Pestaña | Contenido |
|---|---|
| Registro | **Docentes:** un solo buscador por DNI o apellido; alta de docentes con rol fijo; ficha con estado de acceso y última actividad, invitación o restablecimiento de acceso (QR o enlace), baja, registro de la asistencia del docente y sus carreras, materias y alumnos. **Vincular alumno a materia:** con motivo u observación obligatorio. Preceptoría no corrige la asistencia de los alumnos (solo cambia por justificativos aprobados). |
| Justificativos | **Pendientes de decisión** con filtros Estudiante o docente, Estado y Archivo adjunto; «Ver» (ojito) si hay comprobante o el aviso «No adjuntó archivo»; aprobación o rechazo en lote y «Resueltos recientemente». **Consultar justificativos** (todos, con filtros). **Justificación manual** con comprobante opcional. |
| Clases de hoy | Estado de las clases del día y descarga de su PDF. |
| Historial de asistencia | Búsqueda de alumno o docente. Alumno: tabla por materia con condición; **recorrido acumulado** de la materia elegida (cada clase pintada según su estado) y **estados semana a semana** de todas sus materias; tabla con fecha, tema, estado y cómo se registró. Docente: **trayectoria de su asistencia** y registros por semana; por materia, **curva de presencia clase a clase** y la tabla de clases. |

## 7. Panel de Rectoría / Dirección

| Pestaña | Contenido |
|---|---|
| Resumen institucional | Período Diario, Semanal, Mensual o Anual con fecha de referencia; filtros por carrera y docente; indicadores de asistencia de alumnos y docente, clases, carreras, libres y promoción. **Carreras:** dona de condición de todas las cursadas, comparativa con el período anterior, histograma y condición por carrera, más la tabla. **Docencia:** dispersión con línea de tendencia y tabla. Evolución en el tiempo, detalle por materia y reporte institucional en Excel o Google Drive. |
| Carreras y materias | Alta y edición de carreras; dentro de cada carrera, sus materias (alta y edición) y la designación de Preceptoría de la carrera. |
| Personal | Personal con su rol; alta de Preceptoría y asignación de roles; quitar roles. |
| Políticas académicas | Umbrales de regularidad y promoción y tolerancia de llegada tarde. La identidad visual la configura la Administración general. |

## 8. Administración general

| Pestaña | Contenido |
|---|---|
| Instituciones | Listado con enlace de acceso; alta de institución; por institución: Identidad (nombre, colores y logo), Configuración académica y Estado (suspender o reactivar). |
| Usuarios y roles | Búsqueda por DNI, roles en todas las instituciones, asignar o quitar roles, restablecer acceso y cerrar sesiones. |
| Sistema | Funciones habilitadas (registro de estudiantes desde la clase, autoinscripción, IA, justificativos), aviso global y estado de la base. |

## 9. Comportamiento en celulares

- Las columnas se apilan, los indicadores pasan a dos por fila y las tablas se muestran como tarjetas (la fila de títulos de los justificativos se oculta).
- Los gráficos ocupan todo el ancho, con títulos cortos y leyenda debajo.
- La barra lateral se abre con el botón «>>». Con la barra oculta, el botón tiene su lugar reservado (al costado en escritorio, en una franja superior semitransparente en celular), así no tapa títulos ni controles.
- La app se puede instalar en la pantalla de inicio (Android: «Instalar app»; iPhone: Safari, Compartir, «Agregar a inicio»).
