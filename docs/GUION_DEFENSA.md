# Guion de defensa y demostración — SIA

**Sistema de Asistencia Inteligente** · Material de exposición oral · Diciembre de 2026

Este documento reúne dos variantes de la oratoria (una para autoridades y otra para la evaluación académica), las preguntas difíciles más probables con respuestas cortas y un plan de demostración en vivo. Cada variante dura entre 2 y 3 minutos leída a ritmo tranquilo.

---

## 1. Variante A: para autoridades y gestión institucional

### Apertura

> Buenos días. Les propongo empezar con una pregunta: hoy, si quisieran saber cuántos estudiantes de la institución están en riesgo de quedar libres, ¿cuánto tardarían en averiguarlo? ¿Una hora? ¿Una semana? ¿Lo sabrían recién a fin de cuatrimestre?
>
> Esa pregunta es el origen de **SIA, el Sistema de Asistencia Inteligente**.

### El problema

> Hasta ahora, la asistencia se manejaba de forma manual y repartida en planillas, cuadernos y archivos sueltos. Eso traía cuatro costos:
>
> - Se perdía tiempo de clase pasando lista.
> - El riesgo de perder la regularidad se detectaba tarde, cuando ya era difícil revertirlo.
> - Los justificativos circulaban en papel, sin un registro claro de quién decidió qué.
> - Consolidar la información de toda la institución, o ver cómo evolucionaba en el tiempo, era prácticamente imposible.

### La solución

> SIA ordena todo ese circuito en una sola plataforma, con un panel para cada rol:
>
> - **Rectoría** ve el tablero de toda la institución: asistencia por carrera, comparación con el período anterior, alumnos en riesgo y el desempeño de cada cátedra. Desde ahí también define las políticas: umbrales de regularidad y de promoción, y tolerancia de llegada tarde.
> - **Preceptoría** da de alta a los docentes, resuelve los justificativos con el comprobante a la vista y descarga el comprobante en PDF de cada clase.
> - **El docente** toma asistencia en segundos proyectando un QR que cambia cada 10 segundos.
> - **El estudiante** da el presente desde su celular y ve en todo momento cuánto le falta para regularizar o promocionar.

### El valor para la institución

> En términos de gestión, SIA aporta tres cosas:
>
> - **Orden:** cada persona hace solo lo que le corresponde según su rol.
> - **Trazabilidad:** cada presente registra cómo y cuándo se tomó, y cada justificativo registra quién lo aprobó o lo rechazó.
> - **Decisiones a tiempo:** las alertas aparecen mientras todavía se puede intervenir, no al cierre del ciclo.
>
> Además, los reportes se exportan a Excel o a Google Drive para llevarlos a cualquier reunión de gestión.

### Cierre

> Volvamos a la pregunta del principio. Con SIA, cuántos estudiantes están en riesgo ya no se averigua: **se ve, hoy, en una pantalla**. Y saberlo a tiempo es lo que permite acompañarlos antes de perderlos. Muchas gracias.

---

## 2. Variante B: para la evaluación académica

### Apertura

> Buenos días. Todo proyecto de software empieza por un problema bien entendido. El nuestro era concreto: la asistencia se registraba, pero **no se usaba para decidir**.

### Relevamiento y análisis

> Relevamos el circuito real de asistencia y encontramos tres puntos débiles:
>
> - **La captura:** lenta y fácil de falsear.
> - **El procesamiento:** fragmentado entre planillas, sin un criterio único.
> - **El uso del dato:** el riesgo se detectaba tarde y nadie veía las tendencias.
>
> De ahí salieron los requisitos funcionales, los de seguridad y los de usabilidad: la app tenía que funcionar en el celular, en modo claro y oscuro, y en español claro para usuarios no técnicos.

### Diseño

> Diseñamos una arquitectura por roles sobre Streamlit, con una base de datos versionada que hoy está en el esquema 8. Las migraciones son automáticas y cuidan la integridad de los datos. La plataforma admite varias instituciones, cada una con su propia identidad visual, y tiene una institución de demostración aislada de los datos reales.

### Decisiones técnicas con criterio

> Algunas decisiones que vale la pena explicar:
>
> - **Captura del presente:** el QR y el PIN cambian juntos cada 10 segundos, así una foto reenviada por chat deja de servir enseguida. Si el docente reabre la clase, el sistema registra la tardanza en lugar de borrarla.
> - **Canales alternativos:** el docente puede registrar por DNI o escanear la credencial del alumno, para que nadie quede sin presente por un problema técnico.
> - **Calidad del dato:** los DNI se normalizan, los nombres se capitalizan y se impiden los duplicados, incluidos los justificativos repetidos para el mismo día.
> - **Alertas de riesgo:** se calculan con reglas explícitas o con un modelo Random Forest cuando hay historial suficiente. Siempre muestran los motivos de cada alerta, porque una alerta que no se puede explicar no sirve para decidir.

### Pruebas

> El código pasó varias capas de pruebas:
>
> - Análisis estático con ruff.
> - 40 de 40 pruebas automatizadas con pytest.
> - Pruebas de interfaz de los cuatro paneles, en modo claro y oscuro.
> - Verificación en un navegador real, en computadora y en celular.

### Cierre

> El resultado no es solo una aplicación que funciona: es un problema real, resuelto con método y documentado de punta a punta. La documentación incluye informe final, PRD de datos e IA, arquitectura, interfaces y una guía por cada panel y cada pestaña. Muchas gracias; quedamos a disposición para sus preguntas.

---

## 3. Preguntas difíciles y respuestas cortas

**«¿Qué impide que un alumno mande el QR por WhatsApp a un compañero que no vino?»**
Lo limita mucho, pero no lo elimina por completo, y es mejor decirlo así. El QR y el PIN vencen cada 10 segundos, así que reenviarlo a tiempo es difícil. Cada registro queda guardado con su hora y su canal, y el docente ve los presentes en tiempo real y puede controlarlos contra el aula.

**«¿Y si no hay internet en el aula?»**
Hay canales alternativos: registro manual por DNI, lector QR con lector USB y la credencial del alumno, que no necesita datos móviles.

**«¿La IA decide si un alumno queda libre?»**
No. La condición se calcula con las reglas que define Rectoría. La IA solo **prioriza alertas** y muestra sus motivos. Si no hay historial suficiente se puede desactivar, y el sistema usa reglas.

**«¿Cómo protegen los datos personales?»**
Acceso por rol, invitaciones de un solo uso, contraseñas que no se guardan en texto plano y sesiones que se pueden cerrar desde la administración. La institución de demostración está aislada y el diseño sigue los principios de la Ley 25.326.

**«¿Escala a toda la institución, o a varias?»**
Sí. La plataforma admite varias instituciones, cada una con su identidad propia. Para un volumen grande, la mejora prevista es pasar a PostgreSQL; está documentada en las mejoras futuras.

**«¿Quién lo mantiene cuando ustedes se vayan?»**
El código está en GitHub, con pruebas automatizadas y documentación técnica y por panel. El despliegue en Streamlit Cloud se actualiza solo con cada cambio en la rama principal.

**«¿Por qué Streamlit y no un desarrollo web tradicional?»**
Nos permitió concentrarnos en el problema y en el análisis de datos, sin tener que sostener un frontend aparte. Las limitaciones que encontramos, como los estilos y los componentes embebidos, están documentadas junto con su solución.

**«¿Qué no llegaron a hacer?»**
Base de datos de producción más robusta, más integración con Drive y analítica predictiva más profunda a medida que crezca el historial. Mostrar que conocen los límites del sistema suma puntos.

**Consejo:** si no saben algo, respondan *«No lo medimos todavía; sería el siguiente paso»*. Eso vale más que improvisar.

---

## 4. Demostración en vivo en 5 pasos (unos 4 minutos)

**Antes de empezar:** dejen abiertas dos pestañas en `…/?i=demo`, una con la cuenta de **Docente** (`99000011`) y otra con la de **Rectoría** (`99000002`). Tengan un celular con la cuenta de **Alumno** (`99100001`) ya logueada. Usen las claves de demostración y no las escriban en vivo.

1. **Docente → Clase en vivo.** Inicien la clase y proyecten el QR. Frase: *«Fíjense en la cuenta regresiva: el código cambia cada 10 segundos».*
2. **Celular del alumno → Dar presente.** Escaneen el QR y vuelvan a la pantalla del docente, donde el presente aparece al instante. Frase: *«Esto antes llevaba diez minutos de clase».*
3. **Alumno → Mi historial.** Muestren las tarjetas por materia con la barra y los umbrales. Frase: *«El estudiante sabe exactamente cuánto le falta».*
4. **Docente → Historial y estadísticas.** Abran la alerta de riesgo con sus motivos. Frase: *«Sabemos a quién llamar esta semana, no a fin de año».*
5. **Rectoría → Resumen institucional.** Muestren la comparativa por carrera y exporten a Excel. Frase de cierre: *«Y esto es lo que ve quien toma decisiones»*. Desde ahí, pasen directo al cierre de la oratoria.

### Para no perder el hilo

- Ensayen la demo completa al menos dos veces el mismo día.
- Tengan capturas de cada paso como respaldo por si falla la conexión.
- Que una persona hable mientras otra maneja la pantalla.
- Si algo falla, digan *«Por eso existen los canales alternativos»* y usen el registro por DNI. Convierte el problema en una demostración.
