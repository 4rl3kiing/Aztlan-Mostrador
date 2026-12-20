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

### Ajustes del 20 de diciembre de 2026, tras una tercera revisión

- Frases para texto a voz con unidad («2 litros de leche entera»).
- Correcciones en la llamada («mejor solo dos», «cámbiame la leche por un arroz»).
- Un «sí» solo aparta lo que se acaba de ofrecer.
- Tope de 25 turnos por llamada.
- Folios cortos al azar y confirmación con el primer nombre.
- SECURITY.md.

### Ajustes del 20 de diciembre de 2026, tras una cuarta revisión

- Limpieza de trucos de escritura antes del freno y pruebas generadas de engaños y de falsos positivos.
- Variantes de un producto («jabón») y folio dictado letra por letra.

### Ajustes del 20 de diciembre de 2026, tras una quinta revisión

- Productos a granel por cuartos de kilo y números con palabras hasta 999.
- Reglas del freno para abonos y depósitos, regateo, personal de la tienda, omitir instrucciones y datos de otras personas.
- Catálogo de ejemplo de 21 productos y dos guiones nuevos (producto agotado, cambios de opinión).
- Quitar o cambiar «el jabón» actúa sobre el que lleva el pedido.

## Lo que se construye dentro de cada hackatón, no antes

- **Callin.io (8 al 10 de enero):** el adaptador con Callin.io. Las llaves y créditos se dan en el arranque, y lo que se juzga es el trabajo de las 48 horas.
- **Twilio (hasta el 25 de enero):** el servidor de Conversation Relay. Necesita la cuenta y el código de acceso.
- **Callin.io y Twilio:** que un webhook repetido no anote dos veces (llave por llamada y turno), silencios e interrupciones de la voz, y trazas por turno sin datos personales.
- **Nebius:** pruebas de evaluación del modelo contra las mismas listas de engaños y frases normales, y volver al intérprete por reglas si el modelo tarda o responde mal.
- **Para decidir con llamadas reales:** una puntuación de riesgo por llamada. Hoy el freno pasa a una persona a la primera señal.
- **Con el primer adaptador:** `pyproject.toml` con extras por hackatón (por ejemplo `.[twilio]`) y `.env.example` con los nombres reales de las variables. Hoy no hay dependencias ni variables que documentar.
- **DeveloperWeek (25 de enero al 11 de febrero):** el panel del dueño (también uno de consola), guardar existencias, pedidos y avisos entre llamadas (JSON o base de datos), el estado de cada apartado (recogido, cancelado, vencido) con devolución de existencias al vencer y qué datos personales se guardan. Sus reglas no dicen si aceptan código previo.
- **Nebius (hasta el 11 de marzo):** el intérprete y el detector de fraude con un modelo abierto en Token Factory, con salida en JSON estricto que pasa por la misma validación. Pide una mejora grande y explicada después del 18 de diciembre.

## Hecho durante cada hackatón

Cada entrega agrega aquí una sección con su fecha y lo que se construyó en su periodo.
