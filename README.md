# Dark Stores con K-Means: Logística y Transporte Urbano

Proyecto del Parcial 2 (Aprendizaje No Supervisado). A partir de coordenadas históricas de pedidos de Uber en Nueva York (abril de 2014), K-Means calcula las ubicaciones óptimas para centros de acopio (Dark Stores). Una app en Flask asigna cada pedido nuevo al centro más cercano, calcula la distancia en kilómetros y guarda la consulta en MySQL.

![Mapa de zonas de reparto y Dark Stores](graficas/mapa_clusters.png)

## Resultados

- **554,755** pedidos limpios en MySQL (de 564,516 filas originales).
- **K = 6**, justificado con el método del codo y el coeficiente de silueta (0.486).
- Distancia media de un pedido a su Dark Store: **1.79 km** (en línea recta).

| Zona | Perfil | Latitud | Longitud |
|---|---|---|---|
| 0 | Brooklyn Residencial | 40.684005 | -73.967711 |
| 1 | Midtown Corporativo | 40.764252 | -73.974838 |
| 2 | Aeropuerto JFK | 40.651683 | -73.787785 |
| 3 | Queens Norte / LaGuardia | 40.792650 | -73.885233 |
| 4 | Newark (Nueva Jersey) | 40.702817 | -74.183295 |
| 5 | Bajo Manhattan / Downtown | 40.729512 | -73.996841 |

## Decisiones del modelo

- El modelo usa solo **latitud y longitud**, escaladas con StandardScaler. La franja horaria se guarda y se muestra, pero no entra al modelo: con ella los centroides salían encimados.
- Se entrena con una muestra de 10,000 pedidos (`random_state=42`).
- La distancia que ve el usuario es **haversine** en km, no la distancia euclidiana escalada con la que K-Means asigna el clúster.

## Estructura

```
proyecto_logistica/
├── app/               Flask: app.py, templates/index.html, static/vendor/ (Bootstrap y Leaflet)
├── data/              CSV crudo uber-raw-data-apr14.csv (no se sube al repositorio)
├── graficas/          codo_silueta.png, metricas_k.csv, mapa_clusters.png
├── modelos/           scaler.joblib y modelo_kmeans.joblib
├── scripts/           un script por paso del proyecto
├── sql/               esquema.sql: crea la base y las dos tablas
├── requirements.txt   librerías con su versión exacta
└── .env.example       plantilla de credenciales (el .env real no se sube)
```

## Instalación

```bash
# 1. Entorno virtual y librerías
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Credenciales de MySQL
cp .env.example .env          # y escribir tu contraseña en .env

# 3. Base de datos y usuario del proyecto
#    (en Ubuntu/Mint, root usa auth_socket y Python no puede entrar con él)
sudo mysql < sql/esquema.sql
sudo mysql -e "CREATE USER 'logistica'@'localhost' IDENTIFIED BY 'TuContraseña';
GRANT ALL PRIVILEGES ON segmentacion_logistica.* TO 'logistica'@'localhost';
FLUSH PRIVILEGES;"
# Poner MYSQL_USER=logistica y esa contraseña en .env

# 4. Dataset
# Descargar uber-raw-data-apr14.csv del repositorio uber-tlc-foil-response
# de FiveThirtyEight y guardarlo en data/
```

## Ejecución

Los scripts se corren en este orden; cada uno genera lo que usa el siguiente.

| Paso | Comando | Genera |
|---|---|---|
| Limpiar y cargar | `python scripts/cargar_datos.py` | Tabla `dataset_limpio` |
| Justificar K | `python scripts/justificar_k.py` | `graficas/codo_silueta.png`, `graficas/metricas_k.csv` |
| Entrenar | `python scripts/entrenador.py` | `modelos/scaler.joblib`, `modelos/modelo_kmeans.joblib` |
| Mapa de zonas | `python scripts/mapa_clusters.py` | `graficas/mapa_clusters.png` |
| Aplicación web | `python app/app.py` | Web en http://127.0.0.1:5000 |

La app no necesita internet para sus estilos ni scripts (Bootstrap y Leaflet están en `app/static/vendor/`); solo los mosaicos del mapa se descargan de OpenStreetMap. Tarda unos 7 segundos en arrancar porque calcula las estadísticas de cada zona con todos los pedidos.

Para abrirla desde otro dispositivo de la red (con el modo depuración apagado):

```bash
FLASK_HOST=0.0.0.0 python app/app.py
```

## Antes de la presentación

El historial no tiene botón de borrar, para que sea un registro de solo agregar. Para empezar con la tabla vacía:

```bash
mysql -u logistica -p segmentacion_logistica -e "TRUNCATE TABLE historial_segmentacion;"
```

## Equipo 6

Gerardo Leon · Yael Gonzalez · Gerson Perez · Miguel Sanchez
