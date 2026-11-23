import pandas as pd

# Cargar los archivos del reto
anuncios = pd.read_csv("data/anuncios_muestra.csv")
inmuebles = pd.read_csv("data/inmuebles_prueba.csv")

# Ver qué información tenemos
print("=== RESUMEN DEL RETO ===")
print("Anuncios:", len(anuncios))
print("Inmuebles a analizar:", len(inmuebles))

print("\n=== COLUMNAS DISPONIBLES ===")
print(anuncios.columns.tolist())

print("\n=== ANUNCIOS POR ZONA ===")
print(anuncios["zona"].value_counts())

print("\n=== DATOS FALTANTES ===")
print(anuncios.isna().sum())

print("\n=== PRIMEROS 5 ANUNCIOS ===")
print(anuncios.head().to_string(index=False))


#Ya completamos la exploración inicial de los datos. Ahora vamos a desarrollar el primer prototipo funcional.
# Etapa	Trabajo
# Exploración	Leer los 117 anuncios y los 11 inmuebles
 #Limpieza	Eliminar duplicados y detectar datos incorrectos
#VentureOne Analytics
#Crear una herramienta que analice inmuebles y genere automáticamente informes de mercado y ubicación.#

""""

Nombre propuesto: VentureOne analytics
Versión: MVP 1.0

 Crear una herramienta que analice 
inmuebles y genere automáticamente 
informes de mercado y ubicación.
gggdgd
gggggs

"""



# PASO 2: LIMPIEZA DE DUPLICADOS
limpios = anuncios.copy()

# Buscar identificadores repetidos
duplicados_id = (
    limpios["id_anuncio"].notna()
    & limpios["id_anuncio"].duplicated()
)

limpios = limpios.loc[~duplicados_id].copy()

# Buscar anuncios con igual zona, área y precio
duplicados_datos = limpios.duplicated(
    subset=["zona", "area_m2", "precio"]
)

limpios = limpios.loc[~duplicados_datos].copy()

print("\n=== RESULTADO DE LIMPIEZA ===")
print("Anuncios originales:", len(anuncios))
print("Duplicados eliminados:", len(anuncios) - len(limpios))
print("Anuncios restantes:", len(limpios))

print("\n=== ANUNCIOS LIMPIOS POR ZONA ===")
print(limpios["zona"].value_counts())

