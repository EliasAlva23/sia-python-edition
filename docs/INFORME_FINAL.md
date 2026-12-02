# Informe Final — Evaluación y Cierre del Proyecto SIA

**SIA · Sistema de Asistencia Inteligente — plataforma multi-institución**

Equipo: Tech & Innovation Team · Tecnicatura Superior en Ciencia de Datos

Institución inicial: Instituto de Educación Superior N° 11 · Versión del documento: diciembre de 2026 · Estado del código: commit `7b16bdd`, esquema de datos v8

---

## 1. Introducción

Este informe presenta el cierre del proyecto **SIA (Sistema de Asistencia Inteligente)**, una aplicación web desarrollada por el equipo de estudiantes de la Tecnicatura Superior en Ciencia de Datos para registrar, consultar y analizar la asistencia de una institución de educación superior.

SIA reemplaza la planilla en papel por un circuito digital completo. El docente abre la clase y proyecta un código QR firmado que cambia cada 10 segundos. El estudiante da el presente desde su celular (QR, PIN o credencial). Preceptoría resuelve los justificativos y Rectoría ve la situación institucional por período, carrera y docente. Sobre esos datos, el sistema calcula la condición de cada alumno (Promociona, Regular o Libre) y emite alertas tempranas de riesgo de pérdida de la regularidad, combinando reglas transparentes con un modelo de aprendizaje automático.

El documento recorre el ciclo completo del proyecto: contexto y problema, relevamiento, requisitos, análisis y diseño, base de datos, desarrollo, pruebas, implementación, resultados, problemas encontrados y soluciones, conclusiones y mejoras futuras. La descripción técnica refleja el estado real del repositorio `sia-python-edition` al cierre.

## 2. Descripción de la organización

### 2.1 Contexto

El proyecto se desarrolla en el ámbito de la educación superior no universitaria. La institución inicial es el **Instituto de Educación Superior N° 11**, que dicta carreras organizadas en materias, cursos y comisiones, con cursadas cuatrimestrales o anuales. En este nivel la asistencia tiene consecuencias académicas directas: define si el estudiante **promociona** la materia, la **regulariza** (y rinde examen final) o queda **libre**.

Desde el diseño, SIA se pensó como **plataforma multi-institución (SaaS de marca blanca)**: cada institución tiene su enlace de acceso (`…/?i=identificador`), su nombre, logo y colores, y sus propias políticas académicas. Las personas tienen una única cuenta (identificada por DNI) y pueden tener roles distintos en distintas instituciones.

### 2.2 Roles institucionales

| Rol | Responsabilidad en la institución | Panel en SIA |
|---|---|---|
| Estudiante | Cursa materias y debe cumplir el porcentaje de asistencia exigido | Panel del Estudiante |
| Docente | Dicta las clases, toma asistencia y sigue el desempeño de su curso | Panel del Docente |
| Preceptoría | Gestiona el legajo operativo: altas de docentes, vínculos de alumnos con materias, justificativos y asistencia del personal docente | Panel de Preceptoría |
| Rectoría / Dirección | Conduce la institución: carreras, materias, personal y políticas académicas; analiza la situación global | Panel de Rectoría |
| Administración general | Opera la plataforma: alta de instituciones, identidad visual, roles y funciones habilitadas | Administración general |

## 3. Problema detectado

La toma de asistencia en la institución se realizaba con planillas en papel por materia. Ese circuito presentaba los siguientes problemas:

- **Lentitud y errores de carga:** pasar lista consume minutos de cada clase y la transcripción posterior introduce errores.
- **Información tardía:** el porcentaje de asistencia se conoce recién al cerrar la cursada, cuando el alumno ya no puede recuperar la regularidad.
- **Falta de visibilidad para el estudiante:** el alumno no sabe cuántas faltas lleva ni cuántas le quedan antes de quedar libre.
- **Justificativos dispersos:** certificados en papel, sin un registro de quién los aprobó ni cuándo, y con riesgo de presentaciones duplicadas.
- **Sin vista institucional:** Rectoría no dispone de indicadores consolidados por carrera, docente o período, ni de una comparación con períodos anteriores.
- **Riesgo de fraude:** firmar por un compañero o registrar presentes desde fuera del aula es difícil de detectar.

## 4. Diagnóstico

El análisis del problema permitió identificar sus causas de fondo:

| Causa | Consecuencia | Respuesta de SIA |
|---|---|---|
| El dato de asistencia nace en papel y no es procesable | No hay indicadores ni alertas | Registro digital en el momento, en una base de datos única |
| El registro depende de una sola persona (el docente) | Lentitud y errores | Autoregistro del alumno con QR/PIN validado criptográficamente, más alternativas manuales controladas |
| No hay reglas explícitas de cálculo compartidas | Cada actor calcula distinto | Umbrales de regularidad y promoción configurables por institución y por materia, aplicados igual en todos los paneles |
| Los justificativos no tienen circuito | Duplicados y falta de trazabilidad | Flujo con estados (pendiente, aprobado, rechazado), comprobante adjunto y control de duplicados |
| La información no llega a quien decide | Decisiones tardías | Paneles por rol con gráficos pensados para usuarios no técnicos y alertas tempranas |

Se concluyó que la solución debía ser una aplicación web accesible desde cualquier celular o computadora, sin instalación obligatoria, con una base de datos centralizada y con capacidades analíticas propias de la Ciencia de Datos.

## 5. Relevamiento

El relevamiento se centró en el circuito real de la asistencia y en las necesidades de cada rol:

- **Procesos relevados:** apertura de la clase y toma de lista, cálculo del porcentaje y la condición, presentación y resolución de justificativos, registro de la asistencia docente, consolidación de información para Rectoría.
- **Documentos de entrada:** planillas de asistencia por materia, certificados que respaldan los justificativos, programas de las materias, normativa de regularidad y promoción.
- **Actores:** estudiantes, docentes, Preceptoría, Rectoría y, para la plataforma, la Administración general.
- **Restricciones del contexto:** conectividad variable en el aula, celulares de gama diversa, personal con distinto nivel de familiaridad tecnológica, presupuesto nulo de infraestructura (por eso el despliegue en Streamlit Community Cloud) y necesidad de que todo esté en español.
- **Validación iterativa:** el producto se revisó en sucesivas rondas de prueba en vivo, en navegador real, en celular y en computadora, en modo claro y oscuro. Cada ronda produjo ajustes concretos que se documentan en los apartados 14 y 15.

## 6. Requisitos

### 6.1 Requisitos funcionales (resumen)

| ID | Requisito |
|---|---|
| RF-01 | Acceso sin registro público: el personal se da de alta por invitación de un solo uso (QR o enlace, 72 h); los estudiantes crean su acceso desde el QR de una clase o de una materia. |
| RF-02 | Inicio de sesión con DNI o correo, bloqueo temporal tras 5 intentos fallidos, sesión persistente al recargar y expiración por 30 minutos de inactividad. |
| RF-03 | Multi-institución con marca blanca y cambio de perfil sin volver a ingresar. |
| RF-04 | Gestión de carreras y materias (curso, comisión, turno, días, horario, umbrales, programa PDF) y código/QR de inscripción. |
| RF-05 | Clase del día con QR y PIN sincronizados que cambian cada 10 segundos, cuenta regresiva visible y presentes en tiempo real. |
| RF-06 | Registro por QR de clase, QR de credencial, PIN, carga manual, Preceptoría o justificativo; un único registro por alumno y clase. |
| RF-07 | Tardanza automática después del inicio más la tolerancia, y para los presentes posteriores a una reapertura de la clase. |
| RF-08 | Justificativos de alumnos y docentes con comprobante opcional, vista previa, aprobación o rechazo en lote y control anti-duplicados. |
| RF-09 | Historiales, indicadores, gráficos y alertas de riesgo por rol. |
| RF-10 | Exportaciones a Excel (y CSV), PDF de la clase a pedido y envío a Google Drive. |
| RF-11 | Credencial del alumno con QR firmado, descargable como imagen. |

### 6.2 Requisitos no funcionales

| Tipo | Requisito |
|---|---|
| Rendimiento | La apertura de la clase y el registro de un presente se resuelven en segundos; el QR se renueva sin recargar la página. |
| Disponibilidad | Funciona en Streamlit Community Cloud sin servidores adicionales; el esquema se verifica y migra en cada ejecución. |
| Mantenibilidad | Arquitectura en capas (`views`, `models`, `core`, `utils`), programación orientada a objetos y pruebas automáticas. |
| Portabilidad | Navegadores modernos de escritorio y celular; instalable como aplicación web progresiva (PWA). |

### 6.3 Seguridad

- Contraseñas con PBKDF2-HMAC-SHA256 (200 000 iteraciones y sal por usuario); política de al menos 8 caracteres con letras y números.
- QR de clase, credenciales, inscripciones e invitaciones firmados con HMAC-SHA256 y la clave `SIA_SECRET`.
- Sesiones e invitaciones: en la base se guarda solo el hash del token.
- Separación estricta por institución: cada consulta se filtra por la institución activa.

### 6.4 Responsividad

Cero scroll horizontal en 375 px (celular) y en escritorio. Las tablas se convierten en tarjetas en pantallas angostas, los indicadores se ordenan de a dos y las columnas se apilan. La pantalla de acceso entra completa y centrada sin scroll en escritorio desde 650 px de alto.

### 6.5 Modo claro y oscuro

Modo claro por defecto e interruptor «Modo oscuro». Paneles, controles, tablas, avisos, gráficos y el QR de la clase se adaptan a ambos modos, con contraste mínimo de 4,5:1 en el texto.

### 6.6 Idioma español

Interfaz 100 % en español, incluidos los textos propios de Streamlit y del navegador (selectores de archivos, fechas, etiquetas de accesibilidad), mediante un traductor que se ejecuta dentro del iframe de la app.

### 6.7 Usabilidad para usuarios no técnicos

Mensajes que explican qué pasó y qué hacer, sin tecnicismos; gráficos con títulos claros, leyendas y textos de ayuda; colores de estado siempre acompañados de texto; validaciones que indican cómo corregir el dato.

## 7. Análisis

### 7.1 Casos de uso principales

| Actor | Caso de uso |
|---|---|
| Estudiante | Dar presente (QR, PIN), unirse a una materia, consultar su situación e historial, presentar justificativos, mostrar su credencial |
| Docente | Gestionar materias, abrir/cerrar/reabrir la clase, proyectar QR y PIN, escanear credenciales, registrar manualmente, analizar el riesgo, exportar planillas, presentar sus justificativos y resolver los de sus alumnos |
| Preceptoría | Dar de alta e invitar docentes, vincular alumnos a materias, resolver justificativos, justificar manualmente, registrar asistencia docente, consultar clases del día e historiales |
| Rectoría | Analizar el resumen institucional por período, gestionar carreras, materias, Preceptoría por carrera, personal y políticas académicas, exportar el reporte institucional |
| Administración general | Dar de alta instituciones y su identidad, gestionar usuarios y roles, habilitar funciones y publicar avisos |

### 7.2 Reglas de negocio

- **Porcentaje de asistencia** = (presentes + tardes + justificados) / clases dictadas × 100.
- **Condición:** Promociona si el porcentaje es mayor o igual al umbral de promoción; Regular si alcanza el umbral de regularidad; Libre en otro caso. Los umbrales los define Rectoría por defecto y pueden ajustarse por materia.
- **Tardanza:** un presente registrado después del horario de inicio más la tolerancia, o después de reabrir la clase, se guarda como «tarde» (cuenta como asistencia).
- **Justificativo aprobado:** marca como «justificado» las ausencias del período sin pisar los presentes existentes.
- **Unicidad:** un alumno tiene como máximo un registro por clase; una materia, una clase por fecha.

### 7.3 Modelo conceptual

Las entidades centrales son Institución, Carrera, Persona (con sus Membresías/roles), Materia, Inscripción, Clase, Asistencia, Asistencia docente y Justificativo. La Persona se modela con herencia: una clase abstracta `Persona` y las especializaciones `Estudiante`, `Docente`, `Preceptor`, `Directivo` y `Administrador`.

## 8. Diseño

### 8.1 Arquitectura

SIA es una aplicación **Streamlit** organizada en cuatro capas:

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| Presentación | `views/` | Paneles por rol, gráficos, escáner QR, traductor, PWA y estilos |
| Dominio | `models/` | Clases de negocio: personas, cuentas, instituciones, materias, asistencia, justificativos, demo y predictor de IA |
| Infraestructura | `core/` | Base de datos y migraciones, sesiones, seguridad, validaciones, fechas, reportes y Google Drive |
| Utilidades | `utils/` | Generación y lectura de códigos QR y credenciales |

Una acción típica fluye así: la vista recibe la interacción, invoca un método del modelo, el modelo valida y persiste mediante `core/database.py`, y la vista se vuelve a dibujar con el resultado.

### 8.2 Interfaz

- **Identidad por institución:** los colores, el logo y el nombre se aplican al acceso, encabezados, botones, indicadores y reportes. Paleta base de SIA: marino `#142033`, acero `#2E5772`, verde azulado `#3F7C70`, oliva `#70812B` y fondo `#EEF0EC`.
- **Pantalla de acceso:** tarjeta dividida. A la izquierda, un panel visual con la identidad de la institución que ocupa todo el alto de la tarjeta (también cuando se muestra el aviso de cierre de sesión). A la derecha, el formulario centrado.
- **Barra lateral:** datos de la persona, cambio de perfil, modo oscuro, cambio de contraseña y cierre de sesión. Cuando se oculta, el botón «>>» tiene un lugar reservado (al costado en escritorio, franja superior en celular) para que no tape títulos ni controles.
- **Indicadores:** grilla de tarjetas de resumen en la cabecera de cada panel.

### 8.3 Tarjetas por materia

En «Mi historial» del estudiante, cada materia se presenta en una tarjeta con:

- franja superior y etiqueta de color según la condición (Promociona, Regular o Libre);
- porcentaje de asistencia y cantidad de clases asistidas sobre dictadas;
- una **barra horizontal** con dos marcas: regularidad (línea continua) y promoción (línea punteada);
- un pie que explica cuánto falta para el siguiente umbral («Te faltan 3 puntos para regularizar») o confirma la promoción.

Este formato reemplazó a los anillos circulares porque permite comparar de un vistazo el porcentaje con los dos umbrales.

### 8.4 Gráficos dinámicos

Todos los gráficos se generan con Plotly mediante un estilo único (`views/graficos.py`), con tipografía de la app, paleta institucional, textos en español y contraste verificado en ambos modos. Se elige el tipo según la pregunta que responde cada dato:

| Gráfico | Pregunta que responde | Dónde |
|---|---|---|
| Dona | ¿Cómo se reparte el total? | Condición de las cursadas (Rectoría) |
| Línea de evolución | ¿Cómo cambia en el tiempo? | Rectoría, docente, alumno |
| Curva clase a clase | ¿Cómo fue la presencia en cada clase? | Docente y Preceptoría |
| Recorrido acumulado | ¿Cómo evolucionó la asistencia de una persona? | Preceptoría |
| Áreas apiladas semanales | ¿Cuántas clases fueron presente, tarde, justificado o ausente cada semana? | Alumno, docente, Preceptoría |
| Histograma | ¿Cómo se distribuyen los porcentajes? | Rectoría y docente |
| Dispersión con línea guía | ¿Hay relación entre dos variables? | Docente y Rectoría |
| Comparativa de períodos | ¿Mejoró o empeoró respecto del período anterior? | Rectoría y docente |
| Barras y mapa de calor | Magnitudes, rankings y detalle alumno × clase | Docente, Rectoría |

### 8.5 Flujos principales

1. **Dar presente:** el docente abre la clase → se proyectan QR y PIN (cambian cada 10 s) → el alumno escanea con la app o con la cámara del celular → la firma y la ventana de tiempo se validan → se registra «presente» o «tarde».
2. **Credencial:** el docente escanea la credencial del alumno con la cámara o la ingresa a mano (también con lector USB) → se registra el presente en la clase abierta.
3. **Justificativo:** el alumno o docente lo presenta con período, motivo y comprobante opcional → Preceptoría (o el docente, para sus alumnos) lo revisa con vista previa → aprueba o rechaza → las ausencias del período pasan a «justificado».
4. **Alta de personal:** Preceptoría da de alta un docente → se genera una invitación de un solo uso (QR o enlace) → el docente crea su contraseña al primer ingreso.

## 9. Base de datos

### 9.1 Esquema v8

SIA usa **SQLite** mediante `sqlite3`. Las tablas principales son:

| Tabla | Contenido |
|---|---|
| `instituciones` | Identificador del enlace, nombre, logo, colores, umbrales, tolerancia de tardanza y estado |
| `carreras`, `docente_carreras`, `preceptor_carreras` | Carreras, carreras de cada docente y Preceptoría designada por carrera |
| `usuarios`, `membresias` | Personas (DNI, nombre, apellido, correo, hash y sal) y sus roles por institución |
| `sesiones`, `invitaciones`, `intentos_login` | Hash de tokens de sesión e invitación, vencimientos y bloqueo por intentos |
| `materias`, `materia_programas` | Datos de cursada, umbrales, código, docente y carrera; programa PDF |
| `inscripciones` | Alumno y materia, fecha, resultado final y observación del vínculo |
| `clases` | Una por materia y fecha: tema, abierta/cerrada y si fue reabierta |
| `asistencias` | Una por alumno y clase: estado, método, quién y cuándo registró |
| `asistencia_docente` | Asistencia del personal docente por fecha |
| `justificativos` | Persona, materia o todas, período, motivo, comprobante y estado |
| `clase_reportes` | PDF de la clase generado a pedido |
| `config` | Versión del esquema, clave HMAC y opciones del sistema |

La versión 8 agregó `clases.reabierta` (para registrar tardanzas tras reabrir) e `inscripciones.observacion` (motivo obligatorio cuando Preceptoría vincula un alumno).

### 9.2 Migraciones

`init_db()` crea las tablas e índices faltantes y agrega columnas nuevas sin perder datos (migraciones idempotentes). `asegurar_esquema()` se llama **en cada ejecución**: hace una consulta liviana y, solo si falta algo, toma un bloqueo y migra. No se usa `st.cache_resource` para esto porque en Streamlit Cloud el proceso sobrevive a las actualizaciones del repositorio y una migración cacheada podría no volver a ejecutarse.

### 9.3 Integridad

- Restricciones `UNIQUE` (por ejemplo, `asistencias(clase_id, estudiante_id)`) que hacen idempotente el marcado de presentes.
- Claves foráneas entre materias, clases, inscripciones y asistencias.
- Validaciones duplicadas en la pantalla y en el modelo (por ejemplo, DNI y nombres se validan también en `models/cuentas.py`).
- Las bajas de docentes quitan el acceso pero conservan el historial.

### 9.4 Aislamiento del entorno demo

La institución «Instituto Demo SIA» (enlace `?i=demo`) contiene personal, 14 alumnos, materias, historial y justificativos de prueba. Se recrea sola y queda completamente separada de las instituciones reales; se desactiva con `SIA_DEMO = "0"`.

### 9.5 Persistencia en producción

En Streamlit Community Cloud el disco del contenedor es efímero: la base sobrevive a recargas y sesiones, pero se pierde al reiniciar o redesplegar. Es adecuado para demostraciones y pilotos. Para producción se recomienda un contenedor con volumen durable (`SIA_DB_PATH`) más copias continuas, y a mediano plazo una base PostgreSQL gestionada (ver apartado 17).

## 10. Desarrollo

### 10.1 Módulos

| Módulo | Función |
|---|---|
| `app.py` | Arranque seguro, captura de enlaces QR (`?asistencia=`, `?inscribir=`, `?invitacion=`, `?credencial=`), sesión y ruteo por rol |
| `models/asistencia.py` | `RegistroAsistencia`: QR y PIN de 10 s, tardanzas, marcado idempotente |
| `models/predictor_ia.py` | `PredictorRiesgoIA`: Random Forest y análisis por reglas |
| `models/justificativo.py` | Alta, aprobación en lote y justificación manual |
| `core/validaciones.py` | Nombres, DNI, correo, fechas, contraseñas y materias |
| `core/reportes.py` | PDF de la clase y planillas Excel |
| `views/graficos.py` | Gráficos Plotly con estilo único |
| `views/idioma.py` | Traducción de la interfaz al español |
| `views/escaner.py` | Escáner QR en vivo con la cámara |

### 10.2 Traductor en iframe

En Streamlit Cloud la aplicación corre dentro de un iframe de otro origen, por lo que no es posible modificar la página contenedora. El traductor (`views/idioma.py`) es un script que se ejecuta en el documento de la propia app: marca `lang="es"` y reemplaza textos, `placeholder`, `aria-label` y `title` conocidos mediante un diccionario y patrones (por ejemplo «Limit 10MB per file» → «Máx. 10 MB por archivo», «Help for X» → «Ayuda sobre X», nombres de meses y días). Un observador de cambios lo vuelve a aplicar a todo lo que Streamlit dibuja después.

### 10.3 QR y PIN sincronizados cada 10 segundos

El QR de la clase (`SIA:C:<clase>:<ventana>:<firma>`) y el PIN de 6 dígitos se derivan de la misma ventana de tiempo de 10 segundos (`VENTANA_SEGUNDOS`), por lo que cambian juntos. Se aceptan las 2 ventanas anteriores (`VENTANAS_GRACIA`) para quien escanea justo en el cambio. Para evitar el parpadeo, un fragmento de Streamlit envía al navegador los códigos de las ventanas siguientes y un script los muestra según la hora del servidor, con una **cuenta regresiva 10…1** y una barra de progreso.

### 10.4 Reapertura con tardanza

Una clase cerrada puede reabrirse el mismo día. La columna `clases.reabierta` registra el hecho y todos los presentes posteriores se guardan como «tarde», igual que los registrados después del horario de inicio más la tolerancia.

### 10.5 Exportaciones a Excel y Google Drive

Las planillas se generan con openpyxl, con nombres de columnas y métodos de registro en español («QR de clase», «QR credencial», «PIN», «Manual», «Preceptoría», «Justificativo»). El docente exporta la planilla por día, por mes o del ciclo lectivo; Rectoría, el reporte institucional. El envío a Google Drive usa la API v3 con el permiso mínimo `drive.file`, mediante una cuenta de servicio o una cuenta de Google autorizada. Mientras no está configurado, el botón aparece deshabilitado y un aviso a todo el ancho explica qué falta.

### 10.6 Justificativos

Formulario con período («Desde» anterior o igual a «Hasta»), motivo obligatorio y comprobante opcional (PDF o imagen, hasta 10 MB). Preceptoría y el docente ven el comprobante con el botón «Ver» (vista previa) o el aviso «No adjuntó archivo», filtran por persona, estado y adjunto, y aprueban o rechazan en lote. El **control anti-duplicados** impide presentar dos justificativos el mismo día; un docente no puede resolver su propio justificativo.

### 10.7 Credencial del alumno

Cada estudiante tiene una tarjeta con su nombre, DNI y un QR firmado. Se descarga como imagen PNG (con tipografía DejaVu para las tildes) y, abierta con la cámara del celular, lleva a la app y valida la credencial. El docente la escanea para registrar el presente.

### 10.8 Inteligencia artificial

`PredictorRiesgoIA` entrena un Random Forest (300 árboles, profundidad máxima 6, clases balanceadas) con variables derivadas de la secuencia de asistencia de cada alumno. Si el historial es insuficiente (menos de 30 muestras) o la función está desactivada, usa un análisis por reglas transparente. El detalle analítico se desarrolla en el PRD.

## 11. Pruebas

| Control | Herramienta | Resultado al cierre |
|---|---|---|
| Estilo y errores comunes | `ruff check --select E,F,W,B,I` | Sin observaciones |
| Sintaxis de todos los módulos | `python -m compileall` | Compila sin errores |
| Pruebas automáticas | `pytest` | **40 de 40 aprobadas** |
| Paneles completos | `streamlit.testing.v1.AppTest` | Estudiante, Docente, Preceptoría y Rectoría, en modo claro y oscuro, sin excepciones (0 fallas) |
| Validación visual | Navegador real (escritorio y 375 px) | Acceso, QR con cuenta regresiva, gráficos, traducción, tarjetas por materia y barra lateral |

Las 40 pruebas de `pytest` cubren, entre otros: acceso sin registro público, clave temporal con cambio obligatorio, invitaciones de un solo uso, vencidas o reemplazadas, hash de tokens en la base, alta de estudiantes desde la clase, QR y PIN que comparten ventana, rotación cada 10 segundos y tardanza tras reapertura, justificativos sin duplicados y con adjunto, aprobación en lote aislada por institución, exportación diaria, Preceptoría por carrera, migración de bases anteriores y validaciones de nombre, DNI, correo y fechas.

## 12. Implementación

### 12.1 Despliegue en Streamlit Community Cloud

1. El código se versiona en GitHub; la rama `main` es la publicada.
2. La app se crea en Streamlit Community Cloud apuntando a `app.py`.
3. Cada `push` a `main` se despliega automáticamente y la base se migra sola en la primera ejecución.

### 12.2 Configuración de Secrets

Se cargan en el panel de la app (ver Anexo B). Como mínimo: `SIA_SECRET` (firma de QR, credenciales e invitaciones) y `SIA_SUPERADMINS` (DNIs de la Administración general) con su clave inicial.

### 12.3 Paquetes del sistema

`packages.txt` instala `libzbar0` (lectura de QR en el servidor con pyzbar) y `fonts-dejavu-core` (tipografía con tildes y eñes para la credencial y los reportes). `requirements.txt` declara las dependencias de Python: Streamlit, pandas, NumPy, scikit-learn, Plotly, qrcode, Pillow, OpenCV, pyzbar, fpdf2, openpyxl y google-auth, entre otras.

### 12.4 Flujo de trabajo en GitHub

Cada ronda de cambios siguió el mismo circuito: implementación, verificación local (`ruff`, compilación, `pytest`, `AppTest` y navegador), commit con mensaje descriptivo en español, `push` a `main`, despliegue automático y validación en vivo del equipo antes de la siguiente ronda.

## 13. Resultados obtenidos

- Circuito de asistencia completamente digital, con cinco canales de registro y validación criptográfica.
- Toma de asistencia en segundos: el curso completo puede registrarse mientras el QR está proyectado.
- El estudiante conoce en todo momento su porcentaje, su condición y cuánto le falta para regularizar o promocionar.
- Alertas tempranas de riesgo para el alumno y para el docente, con motivos en lenguaje claro.
- Circuito de justificativos trazable, sin duplicados y con vista previa de comprobantes.
- Rectoría dispone de indicadores por período, carrera y docente, con comparación contra el período anterior.
- Interfaz 100 % en español, responsiva, en modo claro y oscuro, e instalable como aplicación.
- Plataforma multi-institución lista para incorporar nuevas instituciones con su propia identidad.
- Calidad verificada: `ruff` limpio, 40/40 pruebas y AppTest sin fallas en todos los paneles.

## 14. Problemas encontrados

| # | Problema | Dónde se detectó |
|---|---|---|
| 1 | El traductor no podía acceder a la página porque en Streamlit Cloud la app corre en un **iframe** de otro origen | Navegador real en Cloud |
| 2 | Una regla CSS que ocultaba los contenedores de `st.html` (usados para estilos y scripts) ocultaba también el **QR en vivo** | Navegador real |
| 3 | Los **contenedores internos de Streamlit** (sin identificador y con márgenes negativos) cortaban la cadena de altura del panel visual del acceso, dejando una franja vacía con el aviso de cierre de sesión | Navegador real |
| 4 | **Contraste en modo oscuro:** puntos de gráficos indistinguibles, textos y acentos con poco contraste | Revisión en vivo en modo oscuro |
| 5 | **Escalado de listas:** tablas largas que generaban scroll horizontal en celulares o se convertían en tarjetas demasiado largas junto a un gráfico | Navegador en 375 px |
| 6 | **Superposición de la barra lateral colapsada:** el botón «>>» quedaba fijo sobre títulos y controles al desplazarse | Navegador, escritorio y celular |
| 7 | Centrar el acceso con `justify-content: center` recortaba la parte superior cuando el contenido era más alto que la pantalla | Celular |
| 8 | Migraciones que no volvían a ejecutarse tras publicar un esquema nuevo, por el caché del proceso en Cloud | Streamlit Cloud |
| 9 | Etiquetas de ejes superpuestas en histogramas y una hora espuria («23:59:59.999») en líneas de un solo punto | Revisión de gráficos |
| 10 | QR que «parpadeaba» al recargarse cada pocos segundos | Navegador real |

## 15. Soluciones aplicadas

| # | Solución |
|---|---|
| 1 | El traductor se ejecuta dentro del documento de la app, con diccionario, patrones y un observador de cambios; marca `lang="es"`. |
| 2 | La regla de ocultamiento excluye explícitamente el contenedor del QR (`:not(:has(.sia-qr-vivo))`). |
| 3 | Toda la cadena entre la columna y el panel visual se convierte en columnas flexibles que se estiran (sin depender de nombres internos) y se anula el margen negativo de los contenedores de markdown. |
| 4 | Tokens de color distintos para claro y oscuro, acento aclarado hasta 4,5:1, contornos en los puntos de los gráficos y colores de estado siempre con texto. |
| 5 | `tabla_html` convierte las tablas en tarjetas en pantallas angostas; los gráficos se apilan sobre las tablas en lugar de compartir fila. |
| 6 | Con la barra oculta se reserva el lugar del botón: margen lateral en escritorio y franja superior semitransparente en celular. |
| 7 | Centrado con márgenes automáticos (`margin-block: auto`), que nunca recorta; en celular el contenido arranca arriba. |
| 8 | `asegurar_esquema()` en cada ejecución, con comprobación liviana y bloqueo solo cuando hace falta migrar. |
| 9 | Etiquetas cortas, márgenes inferiores mayores, rango de fechas y formato de ticks explícitos. |
| 10 | El navegador recibe por adelantado los QR de las ventanas siguientes y reemplaza la imagen sin recargar. |

## 16. Conclusiones

SIA cumplió el objetivo de transformar un proceso administrativo en papel en un **producto de datos**: la asistencia se registra en el momento, con validación criptográfica, y se convierte de inmediato en información útil para cada rol.

Desde la perspectiva de la Ciencia de Datos, el proyecto recorrió el ciclo completo: diseño de la captura para obtener datos limpios desde el origen (normalización de DNI y nombres, unicidad, trazabilidad del método de registro), definición de indicadores con reglas explícitas, visualización orientada a usuarios no técnicos y un primer modelo predictivo con un mecanismo de respaldo transparente.

El trabajo iterativo con validación en navegador real fue determinante: muchos problemas (iframe, contenedores internos de Streamlit, contraste, superposiciones) solo aparecieron en uso real y se resolvieron con soluciones robustas que no dependen de detalles internos frágiles. La base de pruebas automáticas permitió hacer cambios frecuentes sin regresiones.

La principal limitación es la persistencia en Streamlit Community Cloud, adecuada para pilotos pero no para producción; su resolución es el primer paso de la hoja de ruta.

## 17. Mejoras futuras

- **Persistencia externa:** a corto plazo, contenedor con volumen durable y copias continuas (Litestream o respaldo diario); a mediano plazo, migración a **PostgreSQL** gestionado, portando `core/database.py` y las migraciones.
- **Escalabilidad comercial white-label:** instancias múltiples detrás de un balanceador, panel de facturación por institución, dominios propios y personalización ampliada de la identidad.
- **Integración activa de Google Drive:** vincular la cuenta de cada institución, exportaciones programadas y carpetas por carrera y período.
- **Evolución analítica:** acumulación de resultados finales reales para reentrenar el modelo, calibración de probabilidades, nuevas variables (horario, día, materia), explicabilidad por alumno, tableros de seguimiento de alertas y medición del impacto de las intervenciones.
- **Notificaciones:** avisos por correo o mensajería ante alertas de riesgo y resoluciones de justificativos.
- **Integración institucional:** intercambio con sistemas de gestión académica.

## 18. Bibliografía

- Breiman, L. (2001). Random Forests. *Machine Learning*, 45(1), 5–32.
- Krawczyk, H., Bellare, M. y Canetti, R. (1997). *HMAC: Keyed-Hashing for Message Authentication* (RFC 2104). IETF.
- Ley N° 25.326 de Protección de los Datos Personales (2000). República Argentina.
- McKinney, W. (2010). Data Structures for Statistical Computing in Python. *Proceedings of the 9th Python in Science Conference*, 56–61.
- Pedregosa, F. et al. (2011). Scikit-learn: Machine Learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.
- Pressman, R. S. (2010). *Ingeniería del software: un enfoque práctico* (7.ª ed.). McGraw-Hill.
- Sommerville, I. (2011). *Ingeniería de software* (9.ª ed.). Pearson Educación.
- Tufte, E. R. (2001). *The Visual Display of Quantitative Information* (2.ª ed.). Graphics Press.
- Turan, M. S. et al. (2010). *Recommendation for Password-Based Key Derivation* (NIST SP 800-132). NIST.
- W3C (2018). *Web Content Accessibility Guidelines (WCAG) 2.1*.
- Wilke, C. O. (2019). *Fundamentals of Data Visualization*. O'Reilly Media.
- Documentación oficial: Streamlit (docs.streamlit.io), pandas (pandas.pydata.org), Plotly para Python (plotly.com/python), scikit-learn (scikit-learn.org), Python `sqlite3` y `hashlib` (docs.python.org), fpdf2 (py-pdf.github.io/fpdf2), openpyxl (openpyxl.readthedocs.io), qrcode, OpenCV (docs.opencv.org), pyzbar, Google Drive API v3 (developers.google.com/drive) y MDN Web Docs (MediaDevices y BarcodeDetector).

## 19. Anexos

### Anexo A. Roles y accesos de demostración

Enlace: `…/?i=demo` (institución «Instituto Demo SIA»). Contraseña de todas las cuentas de prueba: `Demo2026` (valor por defecto; se cambia con `SIA_DEMO_CLAVE`). Solo da acceso a la institución de demostración, con datos ficticios; la Administración general nunca es una cuenta de prueba.

| Rol | Usuario (DNI) |
|---|---|
| Preceptoría | 99000001 |
| Rectoría | 99000002 |
| Docente | 99000011 |
| Estudiante | 99100001 |

### Anexo B. Variables de entorno (Secrets)

| Clave | Uso |
|---|---|
| `SIA_SECRET` | Clave HMAC de QR, credenciales e invitaciones (obligatoria en producción) |
| `SIA_SUPERADMINS` / `SIA_SUPERADMIN_CLAVE_INICIAL` | DNIs de la Administración general y su clave del primer ingreso |
| `SIA_PUBLIC_URL` | URL pública para que los QR sean enlaces (opcional) |
| `SIA_TZ` / `SIA_SESSION_MINUTES` | Zona horaria y minutos de inactividad (opcionales) |
| `SIA_DB_PATH` | Ruta de la base de datos (volumen durable) |
| `SIA_DEMO` / `SIA_DEMO_CLAVE` | Activar o desactivar la demostración y su clave |
| `SIA_DRIVE_FOLDER_ID` | Carpeta de destino en Google Drive |
| `SIA_DRIVE_SERVICE_ACCOUNT` | JSON de la cuenta de servicio (modo 1) |
| `SIA_DRIVE_CLIENT_ID`, `SIA_DRIVE_CLIENT_SECRET`, `SIA_DRIVE_REFRESH_TOKEN` | Cuenta de Google autorizada (modo 2) |

### Anexo C. Catálogo de flujos

| Flujo | Actores | Resultado |
|---|---|---|
| Alta de docente con invitación | Preceptoría → Docente | Cuenta creada y contraseña propia |
| Alta de estudiante desde la clase | Estudiante | Cuenta creada y presente registrado |
| Inscripción a materia | Estudiante (código o QR) o Preceptoría (con motivo) | Inscripción registrada |
| Clase en vivo | Docente → Estudiantes | Presentes y tardes registrados |
| Reapertura de clase | Docente | Presentes posteriores como tarde |
| Justificativo | Estudiante/Docente → Preceptoría/Docente | Ausencias justificadas o rechazo |
| Exportación | Docente, Rectoría | Excel descargado o enviado a Drive |
| PDF de la clase | Docente, Preceptoría | Comprobante con firmas |

### Anexo D. Evidencias técnicas

- Repositorio: `sia-python-edition`, rama `main`, commit de cierre del código `7b16bdd`.
- `ruff`: «All checks passed!».
- `pytest`: «40 passed».
- AppTest: los cuatro paneles operativos en claro y oscuro, historiales de Preceptoría y docente con todas sus materias: 0 fallas.
- Navegador real: acceso centrado sin scroll en 1366×650, 1366×768 y 1920×950; celular de 375 px sin scroll horizontal; panel visual del acceso a altura completa con el aviso de cierre de sesión; barra lateral oculta sin superposiciones.
- Documentación complementaria en `docs/`: PRD, Arquitectura, Informe de Interfaces y guías por panel en `docs/paneles/`.
