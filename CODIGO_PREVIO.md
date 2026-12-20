# Código previo

Callin.io acepta código hecho antes del hackatón si se declara. Twilio pide explicar qué es nuevo desde el 1 de diciembre de 2026, y Nebius qué se mejoró desde el 18 de diciembre de 2026. Esta es la declaración.

## Base, escrita el 20 de diciembre de 2026

Todo lo que hay en el repositorio en su primera versión:

- Agente de conversación por reglas, en texto (`mostrador/agente.py`).
- Freno de seguridad y límites del pedido (`mostrador/seguridad.py`).
- Catálogo, pedidos apartados y avisos en memoria (`mostrador/tienda.py`).
- Simulador de llamadas en texto, guiones de ejemplo y pruebas.

No incluye voz, teléfono, modelo de lenguaje ni conexión con ningún servicio.

### Ajustes del 20 de diciembre de 2026, tras una revisión

- Números dichos con palabras a dígitos antes del freno.
- Límites del pedido repetidos dentro de la tienda.
- Regla nueva: pedidos o compras anteriores van a una persona.
- Validación de lo que devuelve el intérprete antes de actuar.

### Ajustes del 20 de diciembre de 2026, tras una segunda revisión

- Modismos de fiado, pago y regateo, e inyección en inglés, en el freno.
- Sinónimos coloquiales en el catálogo de ejemplo.
- Pedidos con fracciones («medio kilo»): el agente pregunta en vez de adivinar.
- Pruebas adversariales y pruebas automáticas en GitHub Actions.

## Lo que se construye dentro de cada hackatón, no antes

- **Callin.io (8 al 10 de enero):** el adaptador con Callin.io. Las llaves y créditos se dan en el arranque, y lo que se juzga es el trabajo de las 48 horas.
- **Twilio (hasta el 25 de enero):** el servidor de Conversation Relay. Necesita la cuenta y el código de acceso.
- **DeveloperWeek (25 de enero al 11 de febrero):** el panel del dueño, guardar pedidos y avisos en una base de datos, el estado de cada apartado (recogido, cancelado, vencido) y qué datos personales se guardan. Sus reglas no dicen si aceptan código previo.
- **Nebius (hasta el 11 de marzo):** el intérprete y el detector de fraude con un modelo abierto en Token Factory, con salida en JSON estricto que pasa por la misma validación. Pide una mejora grande y explicada después del 18 de diciembre.

## Hecho durante cada hackatón

Cada entrega agrega aquí una sección con su fecha y lo que se construyó en su periodo.
