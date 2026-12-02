# PRD — Documento de Requisitos del Producto (Ciencia de Datos e IA)

**SIA · Sistema de Asistencia Inteligente — plataforma multi-institución**

Tech & Innovation Team · Tecnicatura Superior en Ciencia de Datos · Institución inicial: IES N° 11

Versión: diciembre de 2026 · Esquema de datos v8 · Estado: piloto en Streamlit Community Cloud

---

## 1. Resumen del producto

SIA es una plataforma de marca blanca para instituciones de educación superior que convierte la asistencia a clase en un **activo de datos**. Captura cada presente en el momento, por canales validados criptográficamente; lo normaliza y lo guarda con trazabilidad completa; calcula indicadores y condiciones académicas con reglas explícitas, y los presenta a cada rol con visualizaciones pensadas para personas no técnicas. Sobre ese mismo dato, un modelo de aprendizaje automático estima el riesgo de que un alumno pierda la regularidad, con un análisis por reglas transparente como respaldo.

## 2. Objetivos del producto

| Objetivo | Métrica de éxito |
|---|---|
| Dato de asistencia completo y confiable desde el origen | 100 % de los registros con estado, método, autor y marca de tiempo; cero duplicados por alumno y clase |
| Toma de asistencia rápida | Curso completo registrado mientras el QR está proyectado (menos de 2 minutos) |
| Detección temprana del riesgo | Alumnos alertados con al menos 3 clases de margen para recuperar la regularidad |
| Decisiones informadas por rol | Cada panel analítico responde sus preguntas clave con indicadores y gráficos adecuados al dato |
| Transparencia | Toda alerta muestra sus motivos en lenguaje claro y el modo de cálculo (IA o reglas) |

## 3. Usuarios, roles y casos de uso analíticos

| Rol | Pregunta analítica principal | Caso de uso analítico |
|---|---|---|
| Estudiante | ¿Cómo estoy en cada materia y cuánto me falta? | Tarjetas por materia con barra y umbrales; evolución acumulada; estados semana a semana; avisos de faltas seguidas |
| Docente | ¿Quién de mi curso está en riesgo y cómo viene la cursada? | Alerta de riesgo con IA o reglas; curva clase a clase; histograma; dispersión asistencia/faltas por nivel de riesgo; comparativa de 4 semanas; mapa de calor; ranking |
| Preceptoría | ¿Cuál es la trayectoria de este alumno o docente? | Recorrido acumulado coloreado por estado; áreas apiladas semanales; curva clase a clase de las materias de un docente |
| Rectoría | ¿Cómo está la institución por carrera, docente y período, y hacia dónde va? | Dona de condiciones; comparativa con el período anterior; histograma; condición por carrera; dispersión docente con línea guía; evolución temporal |
| Administración general | ¿Qué funciones analíticas habilito y para quién? | Activación de la IA y de funciones por institución |

## 4. Pipeline de datos

El flujo del dato sigue cinco etapas:

1. **Captura:** el registro nace en el aula por uno de seis métodos (sección 4.1).
2. **Validación:** firma HMAC, ventana de tiempo, pertenencia del alumno a la materia, clase abierta y reglas de formato.
3. **Normalización y persistencia:** limpieza de identificadores y nombres, estado derivado (presente o tarde) y guardado en SQLite con restricciones de unicidad.
4. **Transformación:** `Materia.registros_df()` construye la tabla analítica alumno × clase con pandas, donde las clases dictadas sin registro se interpretan como **ausentes**.
5. **Consumo:** indicadores, condiciones, gráficos, alertas, modelo de IA y exportaciones.

### 4.1 Captura multi-canal

| Método (valor en la base) | Nombre en la interfaz | Quién lo origina | Control |
|---|---|---|---|
| `qr_clase` | QR de clase | Estudiante | Firma HMAC-SHA256, ventana de 10 s (más 2 de gracia) |
| `pin` | PIN | Estudiante | Mismo instante que el QR; 6 dígitos |
| `qr_credencial` | QR credencial | Docente (escanea al alumno) | Credencial firmada; clase abierta del docente |
| `manual` | Manual | Docente | DNI validado; alumno inscripto |
| `preceptoria` | Preceptoría | Preceptoría | Vinculación con motivo obligatorio |
| `justificativo` | Justificativo | Aprobación de Preceptoría o docente | Solo convierte ausencias; no pisa presentes |

Conservar el método de cada registro permite auditar el canal, medir la adopción de cada uno y detectar patrones anómalos (por ejemplo, una proporción inusual de cargas manuales).

### 4.2 Normalización

| Dato | Regla |
|---|---|
| DNI | Se quitan puntos, espacios y guiones («40.111.222» → «40111222»); solo números; 8 o 9 dígitos para cuentas nuevas (para ingresar se aceptan también DNI de 7 dígitos) |
| Nombres y apellidos | Obligatorios, solo letras; capitalización correcta con partículas en minúscula salvo al inicio («maría DE LOS ángeles» → «María de los Ángeles»); se respetan apóstrofos y guiones |
| Correo | Opcional; formato validado; se guarda en minúsculas |
| Fechas | Zona horaria institucional (`SIA_TZ`); «Desde» anterior o igual a «Hasta» en los períodos |
| Estados | Valores cerrados con restricción `CHECK`: `presente`, `tarde`, `justificado`; el ausente se infiere |
| Métodos | Valores cerrados con restricción `CHECK`; nombres en español solo en la presentación (`METODOS_REGISTRO`) |

### 4.3 Prevención de duplicados

- `UNIQUE (clase_id, estudiante_id)` en `asistencias`: el marcado es idempotente y una lectura repetida informa «ya tenía presente».
- Una clase por materia y fecha.
- Una persona por DNI en toda la plataforma: el alta de alguien existente solo le asigna el rol.
- Justificativos: no se admiten dos presentaciones de la misma persona el mismo día.
- Formularios con protección contra doble envío.

### 4.4 Trazabilidad y tardanzas

Cada registro guarda **quién** lo hizo (`registrado_por`), **cuándo** (`registrado_en`), **cómo** (`metodo`) y **con qué resultado** (`estado`). Las tardanzas se derivan con reglas explícitas: presente posterior al inicio más la tolerancia institucional, o posterior a la reapertura de la clase (`clases.reabierta`). Los justificativos conservan quién los resolvió y cuándo.

### 4.5 Calidad de datos

| Dimensión | Cómo se garantiza |
|---|---|
| Completitud | Campos obligatorios en pantalla y en el modelo; ausencias inferidas de las clases dictadas |
| Validez | Restricciones `CHECK`, validaciones de formato y firmas criptográficas |
| Unicidad | Restricciones `UNIQUE` e idempotencia |
| Consistencia | Una sola definición de porcentaje y condición, usada en todos los paneles y reportes |
| Oportunidad | El dato está disponible en el instante en que se registra |
| Trazabilidad | Autor, momento y método de cada registro |

## 5. Indicadores y reglas analíticas

### 5.1 Porcentaje de asistencia

`porcentaje = (presentes + tardes + justificados) / clases dictadas × 100`

Se calcula por alumno y materia, y se agrega por materia, docente, carrera, institución y período (diario, semanal, mensual o anual).

### 5.2 Condiciones

| Condición | Regla | Color |
|---|---|---|
| Promociona | porcentaje ≥ umbral de promoción | Verde |
| Regular | umbral de regularidad ≤ porcentaje < umbral de promoción | Azul |
| Libre | porcentaje < umbral de regularidad | Rojo |

Los umbrales los define Rectoría por defecto (por ejemplo, 75 % y 80 %) y pueden ajustarse por materia. Para quien está por debajo, el sistema calcula las **clases consecutivas que necesita** para volver a superar el umbral.

### 5.3 Alertas tempranas de riesgo de regularidad

Variables por alumno y materia, derivadas de su secuencia de asistencia (1 = asistió, 0 = faltó):

| Variable | Definición |
|---|---|
| `pct_asistencia` | Porcentaje de asistencia |
| `max_consecutivas` | Máximo de faltas seguidas |
| `ausencias_recientes` | Faltas en las últimas 4 clases |
| `tendencia` | Diferencia (en puntos) entre la segunda y la primera mitad de la cursada |
| `racha_actual` | Faltas seguidas al día de hoy |
| `n_clases` | Clases dictadas |

Niveles:

| Nivel | Regla |
|---|---|
| ALTO | Debajo del umbral, o 3 o más faltas consecutivas, o probabilidad estimada ≥ 60 % |
| MEDIO | Probabilidad ≥ 35 %, o menos de 10 puntos por encima del umbral, o 2 faltas seguidas actuales |
| BAJO | Ninguna de las anteriores |

Cada alerta lista sus motivos («Asistencia 68 % < 75 %», «Viene faltando 2 clases seguidas», «Tendencia de asistencia en caída»). El estudiante ve un banner (rojo bajo el umbral, ámbar con faltas seguidas); el docente, un aviso rojo con la cantidad de alumnos en riesgo.

### 5.4 Indicadores temporales y comparativos

| Indicador | Construcción |
|---|---|
| Evolución temporal | Porcentaje por día, semana, mes o año, con la línea de regularidad como referencia |
| Áreas apiladas semanales | Conteo por estado (presente, tarde, justificado, ausente) por semana; por mes si el período supera 150 días |
| Curva clase a clase | Presentes / inscriptos de cada clase, en orden cronológico |
| Recorrido acumulado | Porcentaje acumulado clase a clase, con cada punto coloreado por su estado |
| Comparativa de períodos | Valor actual frente al período anterior por carrera (Rectoría) o últimas 4 semanas frente a las 4 anteriores por materia (docente) |
| Histograma de distribución | Porcentajes de los alumnos en franjas de 10 puntos, coloreadas por condición |
| Dispersión con línea guía | Un punto por persona; recta de tendencia por mínimos cuadrados para leer la relación entre dos variables (por ejemplo, asistencia del docente frente a la de sus alumnos) |

## 6. Visualización y soporte a la decisión

Principios aplicados para usuarios no técnicos:

- **Un gráfico por pregunta:** se elige la forma según el dato (proporción → dona; evolución → línea; distribución → histograma; relación → dispersión; cambio → comparativa).
- **Referencias visibles:** líneas de regularidad, marcas de umbral en las barras y línea guía de tendencia.
- **Color con significado estable:** presente verde, tarde ámbar, justificado azul, ausente rojo; condiciones Promociona verde, Regular azul, Libre rojo; siempre acompañados de texto.
- **Lenguaje cotidiano:** títulos que dicen qué se ve, textos de ayuda bajo cada gráfico, tooltips con el dato exacto en español («Semana del 03/11: 12 clases»).
- **Accesibilidad:** contraste verificado en claro y oscuro, gráficos a todo el ancho en celulares y tablas que pasan a tarjetas.
- **Del indicador a la acción:** cada alerta indica qué hacer («Necesitás asistir a las próximas 3 clases seguidas»); cada tabla se exporta a Excel o Google Drive para seguimiento.

## 7. Modelo predictivo

| Aspecto | Implementación actual |
|---|---|
| Algoritmo | Random Forest (scikit-learn): 300 árboles, profundidad máxima 6, `class_weight="balanced"` |
| Variables | Las seis de la sección 5.3 |
| Dataset | Instantáneas parciales del historial de cada alumno (a partir de la 3.ª clase), etiquetadas con el resultado final cargado por el docente o, si no existe, con el desenlace de la asistencia |
| Validación | `StratifiedGroupKFold` agrupado por alumno, métrica AUC-ROC (evita que un mismo alumno esté en entrenamiento y prueba) |
| Respaldo | Con menos de 30 muestras, una sola clase o la IA desactivada: función logística con pesos explícitos sobre las mismas variables (análisis por reglas) |
| Explicabilidad | Importancia de cada variable (gráfico de barras) y motivos por alumno |

## 8. Privacidad, seguridad y gobernanza del dato

- **Minimización:** solo se piden DNI, nombre, apellido y correo opcional; no se solicita teléfono.
- **Marco normativo:** tratamiento alineado con la Ley 25.326 de Protección de los Datos Personales: finalidad académica, acceso restringido por rol y posibilidad de baja.
- **Control de acceso por rol e institución:** cada consulta se filtra por la institución activa y cada panel muestra solo lo que el rol necesita.
- **Seguridad:** contraseñas con PBKDF2-HMAC-SHA256 (200 000 iteraciones y sal); tokens de sesión e invitación guardados solo como hash; QR, credenciales e invitaciones firmados con HMAC-SHA256.
- **Separación de entornos:** la institución de demostración usa datos ficticios y está aislada de las reales.
- **Integraciones con permiso mínimo:** Google Drive con alcance `drive.file`.
- **Responsables del dato:** Rectoría define las políticas académicas, Preceptoría administra vínculos y justificativos, y la Administración general gestiona instituciones y roles.

## 9. Límites de las alertas basadas en reglas y del modelo

- Las reglas detectan **lo que ya ocurrió** (faltas acumuladas); no anticipan causas externas (salud, trabajo, transporte).
- Sin resultados finales cargados, las etiquetas se derivan de la propia asistencia: el modelo aprende las reglas y su AUC resulta optimista.
- Con pocas clases dictadas, la tendencia y los porcentajes son volátiles; por eso la IA exige un mínimo de historial.
- La asistencia es un indicador **parcial** del desempeño académico: la alerta es una señal para conversar, no una sanción ni un pronóstico definitivo.
- Las decisiones sobre la condición del alumno siguen las normas institucionales; el sistema informa, no decide.

## 10. Hoja de ruta de Ciencia de Datos e IA

| Etapa | Objetivo | Entregables |
|---|---|---|
| 1. Datos de calidad (cumplida) | Captura validada, normalizada y trazable | Esquema v8, pipeline y paneles actuales |
| 2. Etiquetas reales | Resultados finales cargados de forma sistemática | Recordatorios al docente al cierre de cursada; reportes de completitud |
| 3. Modelo calibrado | Probabilidades confiables y comparables | Calibración, validación temporal (entrenar en cuatrimestres anteriores), seguimiento de AUC y precisión por institución |
| 4. Variables enriquecidas | Mayor poder predictivo | Día y horario, materia, carrera, carga de cursada, justificativos y tardanzas como variables |
| 5. Explicabilidad individual | Entender cada alerta | Contribución de variables por alumno (por ejemplo, valores SHAP) en lenguaje claro |
| 6. Evaluación de impacto | Medir si las alertas mejoran la regularidad | Registro de intervenciones y comparación antes/después |
| 7. Gobernanza de modelos | Uso responsable | Revisión de sesgos por carrera y turno, documentación del modelo y monitoreo de deriva |

## 11. Requisitos no funcionales relevantes para el dato

| ID | Requisito |
|---|---|
| RNF-01 | Esquema verificado y migrado de forma idempotente en cada ejecución (versión 8) |
| RNF-02 | Interfaz 100 % en español, responsiva y en modo claro y oscuro |
| RNF-03 | Exportaciones con columnas y valores en español, listas para análisis externo |
| RNF-04 | Persistencia durable antes de operar con datos reales (volumen + copias o PostgreSQL) |
| RNF-05 | Pruebas automáticas de los flujos que generan datos (`pytest` 40/40 y AppTest) |

## 12. Pila tecnológica

| Capa | Tecnología |
|---|---|
| Captura e interfaz | Streamlit, componentes v2 (escáner), qrcode, OpenCV, pyzbar, BarcodeDetector/jsQR |
| Almacenamiento | SQLite (`sqlite3`) |
| Transformación | pandas, NumPy |
| Modelado | scikit-learn |
| Visualización | Plotly |
| Reportes e integración | fpdf2, openpyxl, Google Drive API v3 |

## 13. Fuera de alcance (por ahora)

- Integración con el sistema de gestión académica ministerial.
- Notificaciones por correo o mensajería.
- PostgreSQL gestionado y escalado horizontal (planificado).
