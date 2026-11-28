# VentureOne Analytics — versión 0.2

Rama: feature/ventureone-v0.2-powerbi (se crea desde ventureone y no modifica el original de solhecoo).

## Qué estaba hecho
- Exploración y limpieza inicial en src/ficha/explorar.py mediante Pandas.

## Qué incorpora esta versión
- Motor propio en equipo/pipeline_v02.py, que genera las 11 fichas JSON exigidas.
- Reglas de mercado desde config/parametros.yaml: estado, zona, tolerancia de área, precios/m², confianza, duplicados y trazabilidad.
- Cálculos de entorno con estaciones, equipamientos, coordenadas y tratamiento POT cuando esté disponible.
- Seis tablas CSV iniciales ya subidas a powerbi/datos/ para empezar el dashboard.
- Plantilla visual en powerbi/prototipo_visual.html y guía de Power BI en powerbi/README.md.

## Datos comprobados
117 anuncios originales; 84 únicos; 63 válidos; 11 inmuebles de prueba; 85 asociaciones de comparables (no equivalen a 85 anuncios únicos).
Los tres casos de referencia INM-04, INM-06 e INM-09 coinciden en medianas, cantidad de comparables, estación más cercana y equipamientos al contrastar los CSV/GeoJSON.

## Qué falta
1. Ejecutar el motor Python en Windows y validar sus fichas con validacion/validar.py.
2. Importar las tablas en Power BI Desktop y construir las tres páginas.
3. Guardar el archivo nativo .pbix o .pbip desde Power BI Desktop.
4. Verificar los casos de deduplicación ambigua y gestionar la capa POT faltante.
5. Revisión del equipo y cumplimiento de condiciones de publicación.

## Comandos
~~~powershell
git fetch origin
git switch --track origin/feature/ventureone-v0.2-powerbi
python -m pip install -r requirements_equipo.txt
python equipo/pipeline_v02.py
python validacion/validar.py salidas/fichas
python -m unittest equipo.test_pipeline_v02
~~~

Si ya tienes esa rama en local, usa git switch feature/ventureone-v0.2-powerbi. Se conserva README.md original del reto sin cambios para trazabilidad.


## Novedad: visor funcional para el pitch

Se incorporó equipo/app_demo.py (biblioteca estándar de Python, sin Flask ni Streamlit).
Lee las 11 fichas reales producidas por el motor, presenta medianas, comparables,
equipamientos, información faltante y permite descargar el JSON por inmueble.
Es un prototipo de consulta local: no recibe ni guarda archivos de clientes,
no publica datos en internet y solo funciona en 127.0.0.1.

~~~powershell
python -m pip install -r requirements_equipo.txt
python equipo/pipeline_v02.py
python equipo/app_demo.py
~~~

Abrir http://127.0.0.1:8765 en el navegador y probar INM-04.
La demo se detiene con Ctrl+C. Para seleccionar otro puerto:
python equipo/app_demo.py --port 8766

## Pruebas automáticas

El archivo equipo/test_integracion_v02.py comprueba el número de fichas,
el esquema y la trazabilidad básica, la coincidencia con los tres resultados manuales,
las seis tablas CSV y que el visor escape texto no confiable.

~~~powershell
python -m unittest discover -s equipo -p "test_*.py" -v
~~~

El workflow .github/workflows/validar-ventureone.yml intenta ejecutar estas comprobaciones
en GitHub Actions al subir cambios a la rama v0.2 y puede generar un artefacto descargable.
La existencia del workflow no significa que ya haya pasado: revisa la pestaña Actions.
