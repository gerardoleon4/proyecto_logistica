# Dark Stores con K-Means: Logística y Transporte Urbano

Proyecto del Parcial 2 (Aprendizaje No Supervisado). A partir de coordenadas históricas de pedidos de Uber en Nueva York (abril de 2014), K-Means calcula las ubicaciones óptimas para centros de acopio (Dark Stores). Una app en Flask asigna cada pedido nuevo al centro más cercano y guarda la consulta en MySQL.

## Estructura

| Carpeta | Contenido |
|---|---|
| `data/` | CSV crudo `uber-raw-data-apr14.csv` (no se sube al repo) |
| `sql/` | `esquema.sql`: crea la base y las dos tablas |
| `scripts/` | Scripts de cada paso: limpieza y carga, justificación de K, entrenamiento, mapa |
| `modelos/` | `scaler.joblib` y `modelo_kmeans.joblib` |
| `graficas/` | Método del codo, silueta y mapa de clústeres |
| `app/` | Aplicación Flask (`templates/` para HTML, `static/` para CSS e imágenes) |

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

```bash
python scripts/cargar_datos.py    # limpia el CSV y lo carga a dataset_limpio
python scripts/justificar_k.py    # método del codo y silueta -> graficas/codo_silueta.png
python scripts/entrenador.py      # entrena K=6 -> modelos/scaler.joblib y modelos/modelo_kmeans.joblib
python scripts/mapa_clusters.py   # mapa de zonas -> graficas/mapa_clusters.png
python app/app.py                 # app web en http://127.0.0.1:5000
```

La app no necesita internet para sus estilos ni scripts (Bootstrap y Leaflet están en `app/static/vendor/`); solo los mosaicos del mapa se descargan de OpenStreetMap.

Para abrirla desde otro dispositivo de la red (con el modo depuración apagado):

```bash
FLASK_HOST=0.0.0.0 python app/app.py
```
