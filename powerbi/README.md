# VentureOne Analytics v0.2 — guía para Power BI

Esta es la parte visual del Reto 13 de Estud-IA / Venture One. El dashboard **no sustituye** las 11 fichas JSON requeridas. El motor independiente del equipo está en equipo/pipeline_v02.py.

## Estado y limitaciones

- 6 tablas CSV listas en powerbi/datos/: fichas (11 inmuebles), comparables (85 asociaciones inmueble/anuncio), contexto_mercado (33), equipamientos (66), calidad_zonas (3) y anuncios_validos (63).
- Los 85 comparables **no** son 85 inmuebles únicos: un anuncio puede comparar con más de una ficha.
- El archivo powerbi/tema_ventureone.json define colores del informe.
- Aún **no existe un .pbix o .pbip acabado**: hay que abrir Power BI Desktop en Windows y construir las páginas.
- POT pendiente: falta data/geo/pot_tratamientos.geojson. Las coordenadas de 7 inmuebles son aproximadas. Las ofertas no son ventas cerradas y faltan fechas de publicación.
- No se permite scraping ni usar datos personales; no ofrecemos recomendaciones de inversión.

## 1. Actualizar el proyecto y generar fichas

Abre PowerShell en la raíz del fork:

~~~powershell
git fetch origin
git switch --track origin/feature/ventureone-v0.2-powerbi
python -m pip install -r requirements_equipo.txt
python equipo/pipeline_v02.py
python validacion/validar.py salidas/fichas
python -m unittest equipo.test_pipeline_v02
~~~

Si ya tienes la rama en local, cambia con git switch feature/ventureone-v0.2-powerbi.

Se crean 11 archivos JSON en salidas/fichas/ y 6 CSV en salidas/powerbi/. La carpeta salidas/ está ignorada por Git. Para empezar a diseñar sin correr Python, puedes usar las **copias iniciales** ya publicadas en powerbi/datos/.

## 2. Importar CSV en Power BI Desktop

1. Abrir Power BI Desktop → Inicio → Obtener datos → Texto/CSV.
2. Importar los 6 CSV de salidas/powerbi/ o powerbi/datos/.
3. En Transformar datos, comprobar:
   - fichas: id_inmueble, zona, barrio, estado, confianza, norma_estado = texto; latitud, longitud, coef_variacion = decimal; precio_m2_*, comparables_n, distancia_estacion_m = número.
   - comparables: area_m2, precio y precio_m2 = número.
   - equipamientos: cantidad = entero.
4. Si latitud, longitud o coef_variacion se interpretan mal por el punto decimal, Cambiar tipo → Usar configuración regional → Inglés (Estados Unidos).
5. Cerrar y aplicar. Usa los nombres: fichas, comparables, contexto_mercado, equipamientos, calidad_zonas y anuncios_validos.

## 3. Relaciones (vista Modelo)

| Tabla del lado 1 | Tabla del lado muchos | Campo |
|---|---|---|
| fichas | comparables | id_inmueble |
| fichas | contexto_mercado | id_inmueble |
| fichas | equipamientos | id_inmueble |
| calidad_zonas | fichas | zona |
| calidad_zonas | anuncios_validos | zona |

Usa filtro cruzado en dirección única. No relaciones directamente comparables con anuncios_validos para evitar duplicaciones de los totales.

## 4. Medidas DAX

En Modelado → Nueva medida, crea estas medidas de una en una:

~~~dax
Inmuebles analizados = DISTINCTCOUNT(fichas[id_inmueble])
~~~

~~~dax
Anuncios validos = COUNTROWS(anuncios_validos)
~~~

~~~dax
Anuncios originales = SUM(calidad_zonas[anuncios_en_zona])
~~~

~~~dax
Duplicados eliminados = SUM(calidad_zonas[duplicados_eliminados])
~~~

~~~dax
Comparables del inmueble = COUNTROWS(comparables)
~~~

~~~dax
Mediana m2 seleccionada = SELECTEDVALUE(fichas[precio_m2_mediana])
~~~

~~~dax
Distancia estacion seleccionada = SELECTEDVALUE(fichas[distancia_estacion_m])
~~~

No sumes medianas de distintos inmuebles. La mediana seleccionada necesita un único inmueble en el filtro.

## 5. Propuesta visual de 3 páginas

### Página 1 — Mercado y muestra

- Tarjetas: 11 inmuebles, 117 anuncios originales, 33 duplicados eliminados y 63 anuncios válidos.
- Barras: zona frente a anuncios válidos, usando calidad_zonas.
- Matriz: zona, estado y agregación MEDIANA (no SUMA) de precio_m2 usando anuncios_validos.
- Segmentadores: zona y estado.
- Nota: precios publicados, no precios de cierre.

### Página 2 — Ficha del inmueble

- Filtro único: fichas[id_inmueble].
- Tarjetas: mediana COP/m², comparables_n, confianza, distancia_estacion_m.
- Tabla: comparables[origen], [fuente], [area_m2], [precio], [precio_m2].
- Columnas: contexto_mercado[estado] vs contexto_mercado[mediana]. Usar No resumir o Máximo si una sola ficha está filtrada.
- Barras: equipamientos[categoria] frente a equipamientos[cantidad] en radio 800 m.
- Mapa: fichas[latitud] y fichas[longitud], ficha como categoría; avisar cuando precision_ubicacion = barrio.
- Advertencias: norma_estado, datos_faltantes, precision_ubicacion.

### Página 3 — Calidad y trazabilidad

- Gráfico comparativo: anuncios originales, únicos y válidos por zona (tabla calidad_zonas).
- Tabla: ID de inmueble, confianza, precisión de coordenadas y faltantes.
- Tarjetas: duplicados eliminados y fichas con norma pendiente.
- Fuente y fecha de OpenStreetMap visibles en las fichas JSON.

## 6. Estilo y entrega

Importar el tema powerbi/tema_ventureone.json desde Vista → Temas → Examinar temas. Usar fondo azul oscuro y acentos turquesa. Recomendamos tres pestañas: Mercado, Ficha y Calidad.

Guardar el trabajo **desde Power BI Desktop** como .pbix o como Proyecto de Power BI (.pbip) cuando esté disponible; .pbip resulta útil para Git y colaboración. Este entorno no ejecuta Power BI y por eso no se afirma que se haya generado o probado un .pbix.

El archivo powerbi/prototipo_visual.html es una referencia visual autónoma para el equipo, no un sustituto del informe Power BI.

## Referencias del reto

- README.md (enunciado técnico)
- docs/plantilla_ficha.md (campos obligatorios)
- config/parametros.yaml (reglas y radio de análisis)
- validacion/calculo_manual.md y validacion/esperado.json (casos de control)
- Documentación de Power BI Desktop: https://learn.microsoft.com/es-es/power-bi/developer/projects/projects-overview


## Extra: aplicación local interactiva para el pitch

Además de Power BI, el equipo tiene un **visor web funcional**, no una maqueta:
equipo/app_demo.py lee directamente los JSON generados y muestra información por inmueble.

~~~powershell
python equipo/pipeline_v02.py
python equipo/app_demo.py
~~~

Abre **http://127.0.0.1:8765** en el mismo computador.
Escoge INM-04, observa su mediana, los 9 comparables y el transporte cercano,
y pulsa «Descargar JSON» para demostrar el resultado reproducible.
La aplicación usa el servidor HTTP incluido en Python, escucha solo en
127.0.0.1 y no publica nada en Internet. Termínala con Ctrl+C.

**Antes de exponer, verifica** que el código se ejecuta y que los tests y
validaciones pasan. No afirmes que el visor o el dashboard son un servicio
comercial alojado ni un .pbix terminado.
