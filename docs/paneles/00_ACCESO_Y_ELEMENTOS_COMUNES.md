# Guía de Acceso y Elementos Comunes — SIA

**Todos los roles** · Esquema de datos v8 · Diciembre de 2026

Esta guía cubre lo que comparten todos los paneles: la pantalla de acceso, la barra lateral, los indicadores, las exportaciones y las ayudas de la interfaz. Cada ficha responde tres preguntas: **¿Por qué está?**, **¿Qué es lo que hace?** y **¿Para qué sirve?**

---

## 1. Pantalla de acceso

**¿Por qué está?** Es la puerta única a la plataforma. Como SIA no tiene registro público, todas las personas (personal y estudiantes) entran por acá con una cuenta que les dio la institución o que crearon desde un QR oficial.

**¿Qué es lo que hace?**

- Muestra una tarjeta dividida: a la izquierda, la identidad de la institución (logo, nombre y «Tu asistencia, al día»); a la derecha, el formulario.
- Pide usuario (DNI sin puntos o correo) y contraseña, con la opción «Recordarme en este dispositivo».
- Si se entró por el enlace `?i=identificador` la institución ya viene elegida; si hay varias, aparece un selector.
- Bloquea temporalmente el acceso tras 5 intentos fallidos.
- Al cerrar sesión o al expirar, muestra el aviso correspondiente sin desarmar la tarjeta.
- Si la persona llegó desde el QR de una clase, le indica que ingrese y registra el presente al terminar.

**¿Para qué sirve?** Para que cada persona llegue a su panel en segundos, con la identidad de su institución y sin pasos innecesarios, y para proteger la cuenta frente a intentos de acceso indebidos.

## 2. Invitaciones y creación de contraseña

**¿Por qué está?** El personal no se registra solo: Preceptoría, Rectoría o la Administración general lo dan de alta. La invitación es el puente seguro entre ese alta y el primer ingreso.

**¿Qué es lo que hace?** Al abrir un QR o enlace de invitación vigente (vence a las 72 horas y sirve una sola vez), la persona entra directo a «Creá tu contraseña». El cambio es obligatorio antes de ver el panel; también ocurre al ingresar con una clave temporal.

**¿Para qué sirve?** Para que la contraseña la conozca solo su dueño y para que el alta del personal sea rápida y sin datos sensibles circulando.

## 3. Barra lateral

**¿Por qué está?** Concentra lo que no depende de la pestaña: quién soy, en qué institución y con qué rol, y las acciones de la cuenta.

**¿Qué es lo que hace?**

- Muestra la marca de la institución, el nombre, el rol y el DNI de la persona.
- Permite cambiar de perfil (si la persona tiene varios roles o instituciones) sin volver a ingresar.
- Incluye el interruptor «Modo oscuro», el cambio de contraseña y «Cerrar sesión».
- Informa que la sesión se cierra tras 30 minutos sin actividad y que recargar la página no la cierra.
- Se oculta con el botón de colapsar y se vuelve a abrir con «>>»; con la barra oculta, el botón tiene su propio espacio y no tapa títulos ni controles.

**¿Para qué sirve?** Para que cada rol tenga siempre a mano su contexto y las acciones de su cuenta, en computadora o celular.

## 4. Encabezado e indicadores

**¿Por qué está?** Antes de entrar en detalle, cada rol necesita ver en un vistazo su situación general.

**¿Qué es lo que hace?** Muestra el logo y el título del panel, y debajo una grilla de tarjetas con los números clave del rol (por ejemplo, asistencia general, presentes, ausencias y materias para el estudiante). En celulares las tarjetas se ordenan de a dos.

**¿Para qué sirve?** Para detectar enseguida si algo requiere atención sin abrir ninguna pestaña.

## 5. Exportaciones y Google Drive

**¿Por qué está?** La información tiene que poder salir de la plataforma para archivarla, imprimirla o analizarla.

**¿Qué es lo que hace?** Ofrece botones de descarga en Excel (y CSV donde corresponde) con columnas en español, y «Enviar a Google Drive». Si Drive todavía no está activado, el botón aparece deshabilitado y un aviso a todo el ancho explica qué falta y que mientras tanto se puede descargar el Excel.

**¿Para qué sirve?** Para presentar planillas, guardar respaldos y hacer análisis propios sin copiar datos a mano.

## 6. Idioma, modo oscuro y celulares

**¿Por qué está?** La plataforma la usan personas con distintos dispositivos y familiaridad tecnológica; todo debe ser claro y cómodo.

**¿Qué es lo que hace?**

- Traduce al español incluso los textos propios de Streamlit y del navegador (subida de archivos, fechas, ayudas).
- Adapta colores, tablas, gráficos y el QR a modo claro u oscuro.
- En celulares apila columnas, convierte las tablas en tarjetas y evita el scroll horizontal.
- Se puede instalar en la pantalla de inicio como una aplicación.

**¿Para qué sirve?** Para que cualquier persona use SIA sin barreras de idioma, de vista o de dispositivo.
