# MAPA de Mostrador

Contexto para no releer el código. Python 3.10+, solo biblioteca estándar.

## Estructura
- `mostrador/texto.py`: `normalizar()` (minúsculas, sin acentos ni signos) y `numero()` (dígitos y uno a veinte).
- `mostrador/tienda.py`: `Tienda.cargar(json)`, `buscar(palabras)` (gana el nombre más largo, plurales simples), `total()`, `apartar()` (todo o nada, descuenta existencias), `alertar()`. Todo en memoria.
- `mostrador/seguridad.py`: `REGLAS` (motivo, regex), `revisar(texto_normalizado)`, `revisar_pedido()` con `MAX_POR_PRODUCTO` y `MAX_TOTAL`.
- `mostrador/agente.py`: `interpretar()` por reglas devuelve `{"tipo", "items": [(Producto, cantidad|None)]}`; `Agente.saludar()` y `Agente.responder(texto)` devuelven `Respuesta(texto, accion, motivo)`.
- `mostrador/simular.py`: llamada en texto desde guion o stdin.
- `datos/catalogo_ejemplo.json`: 14 productos de ejemplo (el café está agotado a propósito).
- `guiones/`: `pedido_normal.txt` y `engano_*.txt` (uno por tipo de engaño).
- `pruebas/`: `test_seguridad.py` (listas ENGANOS y NORMALES), `test_agente.py` (flujos y guiones).

## Reglas del diseño
- Orden en cada frase: freno (`seguridad.revisar`) → intérprete → acción. El freno va antes que cualquier intérprete, también uno con modelo de lenguaje.
- Acciones cerradas: responder, transferir, apartar, colgar, ninguna. Un tipo de intención desconocido no ejecuta nada.
- Estados del agente: activo → esperando_nombre → cerrado; cualquier freno → transferido. Tras transferir o cerrar ya no contesta.
- Toda transferencia deja una `Alerta` en la tienda (para el panel del dueño).
- Un «sí» o «no» depende de lo último que se ofreció (`sugerido`).

## Comandos
- Pruebas: `python3 -m unittest discover -s pruebas -t .`
- Simular: `python3 -m mostrador.simular guiones/pedido_normal.txt`

## Para agregar
- Una regla de freno: tupla en `REGLAS` + frases en `ENGANOS` y, si hay riesgo de falso positivo, en `NORMALES`.
- Un producto: entrada en el catálogo JSON con sus `nombres` sin acentos.
- Un canal (Callin.io, Twilio): un módulo que pase texto a `Agente.responder` y traduzca `accion` (transferir → pasar la llamada; colgar/apartar → terminar).

## Pendiente conocido
- Sin persistencia: pedidos y alertas se pierden al cerrar (lo necesita el panel de DeveloperWeek).
- Cantidades enteras solamente (no «medio kilo»).
- Llaves de servicios solo por variables de entorno; `.env` está en `.gitignore`.

## Enrutado
- 20 dic 2026: base escrita en la sesión principal; delegar no convenía (código corto y muy acoplado, sin Sonnet ni Haiku disponibles en esa sesión).
