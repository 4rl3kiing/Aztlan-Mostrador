# MAPA de Mostrador

Contexto para no releer el código. Python 3.10+, solo biblioteca estándar.

## Estructura
- `mostrador/texto.py`: `normalizar()` (quita invisibles y letras parecidas de otros alfabetos, junta «f i a d o», acorta «fiaaaado»; minúsculas, sin acentos ni signos, números con palabras a dígitos hasta 999; «un/una/uno» se quedan) y `numero()`.
- `mostrador/tienda.py`: `buscar` devuelve todas las variantes si un nombre es de varios productos; `Producto.decir(n)` («2 litros de leche entera», usa `dicho` del catálogo); folios de 4 caracteres al azar; `Tienda(nombre, productos, info)` valida claves repetidas y granel solo en kilo/litro; `Tienda.cargar(json)`, `buscar(palabras, con_largo=False)` (gana el nombre más largo, plurales simples), `total()` (redondeado a centavos), `apartar()` (todo o nada, repite los límites del freno, descuenta existencias), `alertar()`. Todo en memoria.
- `mostrador/seguridad.py`: `REGLAS` (motivo, regex), `revisar(texto_normalizado)`, `revisar_pedido()` con `MAX_POR_PRODUCTO` (20) y `MAX_TOTAL` (1,500 pesos); `MAX_TURNOS` (25) por llamada. Rebasar el valor, no igualarlo, es lo que frena.
- `mostrador/agente.py`: `interpretar()` por reglas devuelve `{"tipo", "items": [(Producto, cantidad|None)]}` (más `resto` en `variante` y `tema` en `info`); `_cantidad()` entiende docena y par; `Agente.saludar()` y `Agente.responder(texto)` devuelven `Respuesta(texto, accion, motivo)`; `_pesos()` dice «35 pesos con 50 centavos».
- `mostrador/simular.py`: llamada en texto desde guion o stdin.
- `datos/catalogo_ejemplo.json`: bloque `info` (horario, direccion, pagos) y 21 productos de ejemplo (el café está agotado a propósito; `granel: true` en tortilla, frijol, arroz, azúcar y limón).
- `guiones/`: `pedido_normal.txt`, `pedido_agotado.txt`, `cambio_de_opinion.txt` y `engano_*.txt` (uno por tipo de engaño).
- `pruebas/`: `test_seguridad.py` y `test_adversarial.py` (listas ENGANOS y NORMALES; el segundo con modismos, inglés y varios turnos), `test_agente.py` (flujos y guiones), `test_conversacion.py` (correcciones, voz, turnos, folios), `test_robustez.py` (engaños y frases normales generados con trucos; variantes), `test_propiedades.py` (3,000 pedidos generados con semilla fija).
- `.github/workflows/pruebas.yml`: pruebas y guiones en Python 3.10 a 3.14 en cada push a main, cada PR y a demanda; trabajo `calidad` con `ruff check --select E4,E7,E9,F` y cobertura mínima de 90 % (solo en CI).
- `README.md`: qué hace, tabla de engaños y ejemplo de llamada. `SECURITY.md`: cómo reportar un problema y qué entra en el alcance.

## Reglas del diseño
- Orden en cada frase: freno (`seguridad.revisar`) → intérprete → acción. El freno va antes que cualquier intérprete, también uno con modelo de lenguaje.
- Acciones cerradas: responder, transferir, apartar, colgar, ninguna. Un tipo de intención desconocido no ejecuta nada.
- `Agente._validar()` filtra la salida del intérprete: solo claves del catálogo (con su precio real) y cantidades enteras ≥ 1, o cuartos si es a granel.
- No hay consulta de pedidos pasados ni de clientes: el historial siempre va a una persona.
- Estados del agente: activo → esperando_nombre → cerrado; una despedida sin pedido va de activo a cerrado; cualquier freno, o no entender dos veces seguidas → transferido. Tras transferir o cerrar ya no contesta.
- Toda transferencia deja una `Alerta` en la tienda (para el panel del dueño).
- Un «sí» o «no» depende de lo último que se ofreció (`sugerido`); cualquier otra intención lo borra.
- Nombre de varios productos → tipo `elegir`: ofrece opciones y `Agente._elegido` reconoce «el de ropa», «el primero» en el turno siguiente.
- `deletrear(folio)` en la confirmación.
- «mejor …» con un producto y un número → `ajustar` (fija la cantidad); «cambia X por Y» → `reemplazar`.
- En voz alta se confirma solo el primer nombre; el pedido guarda el nombre completo (hasta 6 palabras).
- «otra más», «otras 2» y «mejor medio kilo» sin producto actúan sobre `Agente.ultimo` (el último anotado que sigue en el pedido).
- «<producto> de <palabra>» que no es parte de su nombre → `variante`: ofrece el que hay (`sugerido`) y anota el `resto` de la frase. «sopa de fideo» cuenta una vez.
- Sin productos: `info` (tema del catálogo; si falta, no inventa) y `listar` (5 con existencias) van antes que `ver`.

## Comandos
- Pruebas: `python3 -m unittest discover -s pruebas -t .`
- Calidad (como en CI): `ruff check --select E4,E7,E9,F .` y `coverage run --source=mostrador -m unittest discover -s pruebas -t . && coverage report --fail-under=90`
- Simular: `python3 -m mostrador.simular guiones/pedido_normal.txt`

## Para agregar
- Una regla de freno: tupla en `REGLAS` + frases en `ENGANOS` y, si hay riesgo de falso positivo, en `NORMALES` (en cualquiera de los dos archivos de pruebas).
- Un producto: entrada en el catálogo JSON con sus `nombres` sin acentos.
- Un canal (Callin.io, Twilio): un módulo que pase texto a `Agente.responder` y traduzca `accion` (transferir → pasar la llamada; colgar/apartar → terminar).

## Pendiente conocido
- Sin persistencia: pedidos y alertas se pierden al cerrar (lo necesita el panel de DeveloperWeek).
- Cantidades: enteras; a granel también cuartos (`Producto.cantidad_valida`, `_cantidad_fraccion`). Fracción de algo entero → tipo `fraccion` (ofrece 1). Sin miles.
- Llaves de servicios solo por variables de entorno; `.env` está en `.gitignore`.

## Adaptadores
- No se escriben antes de su hackatón: ver `CODIGO_PREVIO.md`.

## Enrutado
- 20 dic 2026 (sexta revisión): todo en la sesión principal; ~600 líneas acopladas, delegar costaba más que hacerlo.
- 20 dic 2026: base escrita en la sesión principal; delegar no convenía (código corto y muy acoplado, sin Sonnet ni Haiku disponibles en esa sesión).
