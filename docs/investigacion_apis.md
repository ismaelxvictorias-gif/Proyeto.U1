# Investigación de APIs

## Referencias oficiales

- Flask: <https://flask.palletsprojects.com/>.
- Requests, POST JSON y respuestas HTTP:
  <https://requests.readthedocs.io/en/latest/user/quickstart/>.
- Webhooks instantáneos y personalizados de Make:
  <https://help.make.com/webhooks>.

## Leaflet

- Biblioteca de mapas en el navegador: Leaflet 1.9.4.
- Se carga desde el CDN de unpkg con la versión fijada en las plantillas.
- Documentación oficial: <https://leafletjs.com/reference.html>.
- Uso en el proyecto: selección por clic, marcador movible, controles de zoom,
  marcadores de incidencias y ventanas emergentes.

## OpenStreetMap

- Teselas raster configurables con `MAP_TILE_URL`; la URL predeterminada es
  `https://tile.openstreetmap.org/{z}/{x}/{y}.png`.
- La atribución visible de Leaflet identifica a los colaboradores de
  OpenStreetMap y enlaza su aviso de derechos de autor.
- Política oficial de teselas: <https://operations.osmfoundation.org/policies/tiles/>.
- El navegador conserva el comportamiento de caché HTTP predeterminado; la
  aplicación no precarga ni descarga teselas en lote, y no oculta la atribución.
- Los servidores públicos de teselas son de mejor esfuerzo y no ofrecen SLA.
  Para tráfico de producción elevado se debe evaluar un proveedor de teselas
  adecuado o alojar el servicio propio.
- En el mapa hay un enlace a <https://www.openstreetmap.org/fixthemap> para
  reportar errores cartográficos.

La integración no envía coordenadas a la base de datos hasta que el usuario
elige una ubicación y registra el formulario. La geolocalización del navegador
solo se solicita cuando la persona pulsa «Usar mi ubicación».

## Make y webhooks HTTP

La aplicación usa `requests` para enviar eventos JSON a dos webhooks de Make,
configurados mediante `MAKE_CRITICAL_WEBHOOK_URL` y
`MAKE_RESOLVED_WEBHOOK_URL`. La integración tiene un tiempo máximo de espera
corto; una respuesta HTTP de error, un fallo de conexión o un timeout se
registran sin incluir la URL secreta en los logs.

Make documenta que los webhooks personalizados generan una URL que recibe datos
por HTTPS y puede iniciar un escenario de forma inmediata. La aplicación envía
un POST JSON con `requests.post(..., json=..., timeout=...)` y comprueba la
respuesta HTTP con `raise_for_status()`.

### Criterio de criticidad

No existe una prioridad en la base de datos. Para no asumir que una categoría
es siempre crítica, `MAKE_CRITICAL_CATEGORIES` define una lista de categorías
separadas por comas. La comparación no distingue mayúsculas ni minúsculas. Si
la categoría no está en la lista, no se envía el evento crítico.

### Eventos y datos

Ambos eventos tienen este envoltorio:

```json
{
  "evento": "incidencia_critica_creada",
  "fecha_evento": "2026-12-15T12:00:00+00:00",
  "datos": {
    "id": 12,
    "titulo": "Fuga junto al parque",
    "categoria": "Fugas de agua",
    "estado": "Pendiente"
  }
}
```

`incidencia_critica_creada` incluye los datos del reporte y coordenadas para
que el escenario pueda avisar al personal responsable. `incidencia_resuelta`
se envía solo al cambiar desde otro estado a `Resuelto`; incluye el nombre y el
correo del ciudadano, el identificador, título, estado y fecha de actualización
para que el escenario pueda enviarle una notificación.

### Configuración y comprobación

1. En Make, crea un escenario y añade **Webhooks > Custom webhook**.
2. Copia la URL del webhook a la variable correspondiente en `.env`.
3. Configura `MAKE_CRITICAL_CATEGORIES` con las categorías que tu organización
   considere críticas; por ejemplo, `Fugas de agua,Alumbrado público`.
4. Activa el escenario de Make y registra un reporte de una categoría elegida,
   o cambia un reporte a `Resuelto` desde el panel de administración.
5. Confirma la recepción en el historial de ejecuciones de Make.

Configura un webhook separado para cada evento si quieres procesarlos en
escenarios independientes. No compartas ni subas `.env` a GitHub. Si Make no
está configurado, la aplicación continúa funcionando; si está configurado pero
falla la entrega, el reporte/estado se conserva y la interfaz muestra un aviso
para reintentar o revisar la configuración. Las URL deben ser HTTPS y solo
deben darse a conocer a personas autorizadas.
