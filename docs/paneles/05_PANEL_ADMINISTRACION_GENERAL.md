# Guía del Panel de Administración General — SIA

**Rol: Administración general** · Esquema de datos v8 · Diciembre de 2026

Cada ficha responde tres preguntas: **¿Por qué está?**, **¿Qué es lo que hace?** y **¿Para qué sirve para la Administración general?**

---

## 1. El panel en general

**¿Por qué está?** SIA es una plataforma multi-institución. Alguien tiene que operar la plataforma en sí: dar de alta instituciones, cuidar su identidad y gestionar roles por encima de cada institución. Ese rol no es una cuenta de prueba: se define con los DNIs de `SIA_SUPERADMINS`.

**¿Qué es lo que hace?** Organiza el trabajo en tres pestañas: Instituciones, Usuarios y roles, y Sistema. El primer ingreso usa la clave inicial configurada y obliga a cambiarla.

**¿Para qué sirve para la Administración general?** Para incorporar nuevas instituciones y mantener la plataforma segura y configurada.

## 2. Pestaña «Instituciones»

**¿Por qué está?** Cada institución cliente necesita su espacio, su enlace de acceso y su identidad (marca blanca).

**¿Qué es lo que hace?**

- Lista las instituciones con su enlace de acceso (`…/?i=identificador`).
- Permite dar de alta una institución nueva.
- Por institución, tres secciones: **Identidad** (nombre, colores principal y secundario, logo), **Configuración académica** (umbrales y tolerancia) y **Estado** (suspender o reactivar; al suspenderla nadie puede ingresar y las sesiones abiertas se cierran).

**¿Para qué sirve para la Administración general?** Para poner en marcha una institución en minutos con su propia imagen y suspenderla si es necesario sin perder sus datos.

## 3. Pestaña «Usuarios y roles»

**¿Por qué está?** Una persona tiene una sola cuenta (DNI) y puede tener roles en varias instituciones; alguien debe poder verlos y corregirlos de forma global.

**¿Qué es lo que hace?**

- Búsqueda por DNI.
- Muestra los roles de la persona en todas las instituciones.
- Muestra cuántas sesiones abiertas tiene.
- Permite asignar o quitar roles, restablecer el acceso (clave temporal de cambio obligatorio, que además cierra sus sesiones) y cerrar todas sus sesiones.

**¿Para qué sirve para la Administración general?** Para resolver problemas de acceso, corregir asignaciones y responder ante un uso indebido cerrando sesiones.

## 4. Pestaña «Sistema»

**¿Por qué está?** Algunas funciones se habilitan o deshabilitan según la etapa de cada institución, y a veces hay que comunicar algo a todos.

**¿Qué es lo que hace?**

- Activa o desactiva funciones: registro de estudiantes desde la clase, autoinscripción a materias, inteligencia artificial y justificativos.
- Publica un **aviso global** que aparece arriba de cada panel.
- Muestra el estado de la base de datos (cantidad de registros principales y sesiones abiertas).

**¿Para qué sirve para la Administración general?** Para adaptar la plataforma a cada momento (por ejemplo, desactivar la IA mientras no haya historial suficiente) y comunicar mantenimientos o novedades.
