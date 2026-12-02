# Guía del Panel del Docente — SIA

**Rol: Docente** · Esquema de datos v8 · Diciembre de 2026

Cada ficha responde tres preguntas: **¿Por qué está?**, **¿Qué es lo que hace?** y **¿Para qué sirve para el docente?**

---

## 1. El panel en general

**¿Por qué está?** El docente es quien abre la clase y valida el dato en el aula; también es quien primero puede intervenir cuando un alumno empieza a faltar.

**¿Qué es lo que hace?**

- En la barra lateral, «Trabajando en» muestra la **carrera** y la **materia activa**, que se usan en todas las pestañas.
- Arriba a la derecha, la **alerta de riesgo**: un ícono rojo con la cantidad de alumnos en riesgo; al tocarlo muestra el detalle.
- Organiza el trabajo en cinco pestañas: Materias, Clase en vivo, Lector QR, Historial y estadísticas, y Justificativos.

**¿Para qué sirve para el docente?** Para tomar asistencia en segundos, seguir el estado de cada curso y actuar a tiempo con los alumnos en riesgo.

## 2. Pestaña «Materias»

**¿Por qué está?** Todo el registro depende de que la materia exista con sus datos de cursada y sus umbrales.

**¿Qué es lo que hace?**

- Alta y edición de materias: nombre, curso, comisión, turno, días, horario (cada 10 minutos), umbrales de regularidad y promoción, descripción y programa PDF (hasta 8 MB, verificado).
- Muestra el código `SIA-XXXXXX` y el QR de inscripción para que los alumnos se sumen solos.
- Muestra indicadores de la materia y la lista de alumnos inscriptos, con su resultado final (aprobado, reprobado, abandono) y la opción de darlos de baja.

**¿Para qué sirve para el docente?** Para tener cada materia configurada a su medida, inscribir al curso sin listas en papel y cargar el resultado final que mejora las predicciones de la IA.

## 3. Pestaña «Clase en vivo»

**¿Por qué está?** Es donde ocurre la toma de asistencia.

**¿Qué es lo que hace?**

- **Sin clase abierta:** tema opcional y botón «Iniciar clase de hoy», o «Reabrir» si ya se cerró. Debajo, la **curva de presencia clase a clase** (porcentaje de inscriptos presentes en cada clase, con la línea de regularidad) y el listado de clases anteriores, con descarga del PDF de cualquier clase cerrada.
- **Con clase en curso:** QR y PIN que cambian juntos cada 10 segundos, con cuenta regresiva 10…1 y una barra, sin parpadeo; presentes en tiempo real y registro manual por DNI.
- Al reabrir la clase, los presentes posteriores se registran como «tarde».
- Al cerrar la clase no se genera el PDF: se descarga cuando se lo pide.

**¿Para qué sirve para el docente?** Para registrar a todo el curso mientras proyecta el QR, resolver casos puntuales a mano y tener el comprobante formal de cada clase.

## 4. Pestaña «Lector QR»

**¿Por qué está?** Algunos alumnos no pueden escanear (sin datos, sin cámara); el docente necesita poder registrarlos él.

**¿Qué es lo que hace?**

- Modo **Cámara:** escanea la credencial del alumno con la cámara de la computadora o del celular.
- Modo **Manual:** acepta el DNI o el contenido de la credencial; funciona con lectores USB de códigos.
- Registra el presente en la clase abierta e informa si ya estaba registrado.

**¿Para qué sirve para el docente?** Para que ningún alumno quede sin presente por problemas técnicos.

## 5. Pestaña «Historial y estadísticas»

**¿Por qué está?** Es el espacio de análisis de la cursada: convierte los registros en decisiones pedagógicas.

**¿Qué es lo que hace?**

- **Exportación** de la planilla de asistencia por día, por mes o del ciclo lectivo completo (Excel y Google Drive).
- Selector «Elegir materia» o «Todas las materias».
- Indicadores de promoción, regularidad y libres, e historial por alumno.
- **Alerta de riesgo** calculada con IA (Random Forest) o con reglas, con nivel y motivos por alumno, y peso de cada factor cuando se usa la IA.
- Gráficos: evolución semanal, estados por semana (áreas apiladas), histograma del reparto de la asistencia, dispersión «Asistencia y faltas por alumno» coloreada por nivel de riesgo, comparativa de las últimas 4 semanas (con varias materias), asistencia por día de la semana, mapa de calor alumno × clase y ranking de riesgo.

**¿Para qué sirve para el docente?** Para saber a quién contactar, qué clases tuvieron baja asistencia, cómo se distribuye el curso y entregar la planilla oficial sin trabajo extra.

## 6. Pestaña «Justificativos»

**¿Por qué está?** El docente también puede necesitar justificar sus ausencias, y puede resolver las de sus propios alumnos.

**¿Qué es lo que hace?**

- Formulario para presentar su propio justificativo, con las mismas validaciones que el del alumno (período, motivo, comprobante opcional, sin duplicados el mismo día).
- Bandeja de justificativos de sus alumnos, con «Ver» para abrir el comprobante y aprobación o rechazo.
- Un docente no puede resolver su propio justificativo.

**¿Para qué sirve para el docente?** Para tramitar sus ausencias y mantener al día la situación de sus alumnos sin papeles.
