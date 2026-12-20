# Seguridad

Mostrador está hecho para que el agente no pueda cobrar, cambiar precios, dar fiado ni revelar datos de otros clientes. Si encuentras una frase o una serie de frases que se salta el freno (`mostrador/seguridad.py`) o los límites del pedido, nos interesa saberlo.

## Cómo reportarlo

- Si GitHub muestra el botón **Report a vulnerability** en la pestaña Security de este repositorio, úsalo: el reporte queda privado.
- Si no, abre un issue que solo diga que encontraste un problema de seguridad, sin la frase que lo provoca, y te contactamos.

Ayuda mucho incluir la frase exacta (o el guion), lo que respondió el agente y lo que esperabas.

## Alcance

- El freno, la validación de lo que devuelve el intérprete y los límites de `Tienda.apartar`.
- Fuera de alcance por ahora: el catálogo de ejemplo y los datos inventados.

Las llaves de servicios (Callin.io, Twilio, Nebius) nunca van en el repositorio; van en variables de entorno.
