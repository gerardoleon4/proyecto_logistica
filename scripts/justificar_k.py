"""
Paso 4 - Justificación del número de clústeres K.

Qué hace:
  1. Lee los pedidos limpios desde MySQL (tabla dataset_limpio).
  2. Toma una muestra de 10,000 pedidos (random_state=42) para que sea rápido.
  3. Escala latitud y longitud con StandardScaler.
  4. Entrena K-Means con K = 2..10 y calcula la inercia y el coeficiente de silueta.
  5. Guarda la gráfica en graficas/codo_silueta.png y la tabla en graficas/metricas_k.csv.

Uso:
  python scripts/justificar_k.py
"""

import os
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")  # genera la imagen sin abrir ventana
import matplotlib.pyplot as plt
import mysql.connector
from dotenv import load_dotenv
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

TAMANO_MUESTRA = 10_000
SEMILLA = 42
RANGO_K = range(2, 11)
K_ELEGIDO = 6
CARPETA_GRAFICAS = RAIZ / "graficas"


def leer_datos():
    conexion = mysql.connector.connect(
        host=os.environ["MYSQL_HOST"],
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ["MYSQL_DATABASE"],
    )
    cursor = conexion.cursor()
    # ORDER BY id para que la muestra salga igual cada vez que se corre
    cursor.execute("SELECT latitud, longitud FROM dataset_limpio ORDER BY id")
    df = pd.DataFrame(cursor.fetchall(), columns=["latitud", "longitud"]).astype(float)
    cursor.close()
    conexion.close()
    print(f"Pedidos leídos de MySQL: {len(df):,}")
    return df


def calcular_metricas(X_escalado):
    filas = []
    for k in RANGO_K:
        modelo = KMeans(n_clusters=k, n_init=10, random_state=SEMILLA)
        etiquetas = modelo.fit_predict(X_escalado)
        silueta = silhouette_score(X_escalado, etiquetas)
        filas.append({"k": k, "inercia": modelo.inertia_, "silueta": silueta})
        print(f"  K={k:2d}  inercia={modelo.inertia_:10.1f}  silueta={silueta:.3f}")
    return pd.DataFrame(filas)


def graficar(metricas):
    azul, naranja = "#257de0", "#f47230"
    tinta, tinta_sec, rejilla = "#191919", "#666666", "#e7e7e7"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    paneles = [
        (ax1, "inercia", "Método del codo", "Inercia (suma de distancias²)"),
        (ax2, "silueta", "Coeficiente de silueta", "Silueta promedio"),
    ]
    elegido = metricas[metricas["k"] == K_ELEGIDO].iloc[0]

    for ax, col, titulo, etiqueta_y in paneles:
        ax.plot(metricas["k"], metricas[col], color=azul, linewidth=2,
                marker="o", markersize=8, markeredgecolor="white", markeredgewidth=2)
        # K elegido resaltado
        ax.plot(K_ELEGIDO, elegido[col], marker="o", markersize=12, color=naranja,
                markeredgecolor="white", markeredgewidth=2, zorder=3)
        texto = f"K={K_ELEGIDO}\n{elegido[col]:.3f}" if col == "silueta" else f"K={K_ELEGIDO}"
        ax.annotate(texto, (K_ELEGIDO, elegido[col]), xytext=(10, 10),
                    textcoords="offset points", color=tinta, fontsize=10)

        ax.set_title(titulo, color=tinta, fontsize=13, loc="left")
        ax.set_xlabel("Número de clústeres (K)", color=tinta_sec)
        ax.set_ylabel(etiqueta_y, color=tinta_sec)
        ax.set_xticks(list(RANGO_K))
        ax.grid(axis="y", color=rejilla, linewidth=1)
        ax.set_axisbelow(True)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
        for lado in ("left", "bottom"):
            ax.spines[lado].set_color(rejilla)
        ax.tick_params(colors=tinta_sec)

    fig.suptitle(f"Justificación de K (muestra de {TAMANO_MUESTRA:,} pedidos, lat/lon escaladas)",
                 color=tinta, fontsize=14, x=0.01, ha="left")
    fig.tight_layout()
    ruta = CARPETA_GRAFICAS / "codo_silueta.png"
    fig.savefig(ruta, dpi=150, facecolor="white")
    print(f"Gráfica guardada en {ruta.relative_to(RAIZ)}")


if __name__ == "__main__":
    datos = leer_datos()
    muestra = datos.sample(n=TAMANO_MUESTRA, random_state=SEMILLA)

    # K-Means usa distancia euclidiana: se escala para que lat y lon pesen igual
    X_escalado = StandardScaler().fit_transform(muestra[["latitud", "longitud"]])

    print("Probando K de 2 a 10...")
    metricas = calcular_metricas(X_escalado)

    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    metricas.to_csv(CARPETA_GRAFICAS / "metricas_k.csv", index=False)
    graficar(metricas)
