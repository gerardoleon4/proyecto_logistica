"""
Paso 5 - Entrenamiento del modelo final (K-Means con K=6) y exportacion con joblib.

Genera:
  modelos/scaler.joblib         -> StandardScaler ajustado con latitud y longitud
  modelos/modelo_kmeans.joblib  -> K-Means entrenado con K=6

Uso:
  python scripts/entrenador.py
"""

import os
from pathlib import Path

import pandas as pd
import joblib
import mysql.connector
from dotenv import load_dotenv
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

CARACTERISTICAS = ["latitud", "longitud"]
K = 6                    # justificado en el paso 4 (codo + silueta)
TAMANO_MUESTRA = 10_000
SEMILLA = 42
CARPETA_MODELOS = RAIZ / "modelos"

# LEER LOS PEDIDOS LIMPIOS DESDE MYSQL
conexion = mysql.connector.connect(
    host=os.environ["MYSQL_HOST"],
    user=os.environ["MYSQL_USER"],
    password=os.environ["MYSQL_PASSWORD"],
    database=os.environ["MYSQL_DATABASE"],
)
cursor = conexion.cursor()
cursor.execute("SELECT latitud, longitud FROM dataset_limpio ORDER BY id")
df_pedidos = pd.DataFrame(cursor.fetchall(), columns=CARACTERISTICAS).astype(float)
cursor.close()
conexion.close()
print(f"PEDIDOS EN LA BASE DE DATOS: {len(df_pedidos):,}")

# MISMA MUESTRA QUE EN EL PASO 4 (mismo tamaño y misma semilla)
X = df_pedidos.sample(n=TAMANO_MUESTRA, random_state=SEMILLA)
print(f"PEDIDOS PARA ENTRENAR (muestra): {len(X):,}")

# ESCALAR: K-Means usa distancia euclidiana, asi lat y lon pesan igual
escalador = StandardScaler()
X_escalado = escalador.fit_transform(X)

print(f"ENTRENANDO EL MODELO FINAL (K-Means, K={K})")
modelo = KMeans(n_clusters=K, n_init=10, random_state=SEMILLA)
modelo.fit(X_escalado)

# DESESCALAR LOS CENTROIDES: el modelo los guarda en unidades escaladas,
# inverse_transform los regresa a latitud/longitud reales (GPS)
centroides = pd.DataFrame(escalador.inverse_transform(modelo.cluster_centers_), columns=CARACTERISTICAS)
centroides.index.name = "cluster"
centroides["pedidos_en_muestra"] = pd.Series(modelo.labels_).value_counts().sort_index()

print("\nUBICACIONES OPTIMAS DE LAS DARK STORES (centroides en GPS):")
print(centroides.round(6).to_string())

# GUARDAR EL ESCALADOR Y EL MODELO PARA USARLOS DESDE FLASK
CARPETA_MODELOS.mkdir(exist_ok=True)
joblib.dump(escalador, CARPETA_MODELOS / "scaler.joblib", compress=3)
joblib.dump(modelo, CARPETA_MODELOS / "modelo_kmeans.joblib", compress=3)
print("\nEscalador guardado en modelos/scaler.joblib")
print("Modelo guardado en modelos/modelo_kmeans.joblib")
