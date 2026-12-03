"""
Paso 3 - Limpieza del CSV de Uber (abril 2014) y carga a MySQL.

Qué hace:
  1. Lee uber-raw-data-apr14.csv.
  2. Quita nulos, coordenadas fuera de NYC (atípicos) y duplicados.
  3. Saca la franja_horaria (0-23) de la fecha.
  4. Carga todo a la tabla `dataset_limpio` por lotes de 10,000 filas.

Uso:
  source venv/bin/activate
  python scripts/cargar_datos.py
(Los datos de MySQL se leen del archivo .env; si falta la contraseña, se pide en la terminal.)
"""

import os
import getpass
from pathlib import Path

import pandas as pd
import mysql.connector
from dotenv import load_dotenv

# Raíz del proyecto (la carpeta de arriba de scripts/), para que el script
# funcione sin importar desde dónde se ejecute
RAIZ = Path(__file__).resolve().parent.parent

load_dotenv(RAIZ / ".env")  # lee las variables del archivo .env (contraseña de MySQL, etc.)

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
ARCHIVO_CSV = RAIZ / "data" / "uber-raw-data-apr14.csv"
TAMANO_LOTE = 10_000

# Caja geográfica de NYC: lo que caiga fuera se trata como atípico
LAT_MIN, LAT_MAX = 40.5, 41.0
LON_MIN, LON_MAX = -74.3, -73.7

DB_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD") or getpass.getpass("Contraseña de MySQL: "),
    "database": os.environ.get("MYSQL_DATABASE", "segmentacion_logistica"),
    "charset": "utf8mb4",
}


# ---------------------------------------------------------------------------
# 1. Limpieza con pandas
# ---------------------------------------------------------------------------
def limpiar_datos(ruta):
    df = pd.read_csv(ruta)
    print(f"Filas originales: {len(df):,}")

    # Base es solo un identificador de la empresa base: no aporta al modelo
    df = df.drop(columns=["Base"])

    # Nulos
    df = df.dropna(subset=["Date/Time", "Lat", "Lon"])
    print(f"Tras quitar nulos: {len(df):,}")

    # Fecha con formato explícito (4/1/2014 0:11:00); errors='coerce' convierte
    # fechas mal escritas en NaT para poder descartarlas
    df["fecha_hora"] = pd.to_datetime(df["Date/Time"], format="%m/%d/%Y %H:%M:%S", errors="coerce")
    df = df.dropna(subset=["fecha_hora"])

    # Atípicos: puntos fuera del área de NYC
    dentro_nyc = df["Lat"].between(LAT_MIN, LAT_MAX) & df["Lon"].between(LON_MIN, LON_MAX)
    df = df[dentro_nyc]
    print(f"Tras quitar coordenadas fuera de NYC: {len(df):,}")

    # Duplicados exactos (misma fecha/hora y mismas coordenadas)
    df = df.drop_duplicates(subset=["fecha_hora", "Lat", "Lon"])
    print(f"Tras quitar duplicados: {len(df):,}")

    # Variable derivada: hora del día (0-23)
    df["franja_horaria"] = df["fecha_hora"].dt.hour

    df = df.rename(columns={"Lat": "latitud", "Lon": "longitud"})
    df["latitud"] = df["latitud"].round(6)
    df["longitud"] = df["longitud"].round(6)

    return df[["fecha_hora", "latitud", "longitud", "franja_horaria"]]


# ---------------------------------------------------------------------------
# 2. Carga a MySQL
# ---------------------------------------------------------------------------
def quitar_columna_base(cursor):
    """Si dataset_limpio todavía tiene la columna `base`, la elimina."""
    cursor.execute(
        """
        SELECT COUNT(*) FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'dataset_limpio' AND COLUMN_NAME = 'base'
        """,
        (DB_CONFIG["database"],),
    )
    if cursor.fetchone()[0]:
        cursor.execute("ALTER TABLE dataset_limpio DROP COLUMN base")
        print("Columna `base` eliminada de dataset_limpio.")


def cargar_a_mysql(df):
    conexion = mysql.connector.connect(**DB_CONFIG)
    cursor = conexion.cursor()
    try:
        quitar_columna_base(cursor)

        # Vaciamos la tabla para que correr el script dos veces no duplique datos
        cursor.execute("TRUNCATE TABLE dataset_limpio")

        sql = """
            INSERT INTO dataset_limpio (fecha_hora, latitud, longitud, franja_horaria)
            VALUES (%s, %s, %s, %s)
        """

        # Convertimos a tipos nativos de Python (mysql-connector no entiende numpy)
        filas = [
            (f.strftime("%Y-%m-%d %H:%M:%S"), float(lat), float(lon), int(h))
            for f, lat, lon, h in df.itertuples(index=False, name=None)
        ]

        total = len(filas)
        for inicio in range(0, total, TAMANO_LOTE):
            lote = filas[inicio:inicio + TAMANO_LOTE]
            cursor.executemany(sql, lote)
            conexion.commit()
            print(f"  Insertadas {min(inicio + TAMANO_LOTE, total):,} / {total:,}")

        cursor.execute("SELECT COUNT(*) FROM dataset_limpio")
        print(f"Filas en dataset_limpio: {cursor.fetchone()[0]:,}")
    except mysql.connector.Error as err:
        conexion.rollback()
        print(f"Error de MySQL: {err}")
        raise
    finally:
        cursor.close()
        conexion.close()


if __name__ == "__main__":
    datos = limpiar_datos(ARCHIVO_CSV)
    cargar_a_mysql(datos)
    print("Listo: datos limpios cargados.")
