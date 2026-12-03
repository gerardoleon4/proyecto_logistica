"""
Paso 6 - Mapa de dispersión de pedidos coloreado por zona de reparto,
con los 6 centroides marcados como Dark Stores.

Usa el modelo ya entrenado (modelos/*.joblib), no vuelve a entrenar.
Genera: graficas/mapa_clusters.png

Uso:
  python scripts/mapa_clusters.py
"""

import os
import math
from pathlib import Path

import pandas as pd
import joblib
import matplotlib
matplotlib.use("Agg")  # genera la imagen sin abrir ventana
import matplotlib.pyplot as plt
import mysql.connector
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

CARACTERISTICAS = ["latitud", "longitud"]
TAMANO_MUESTRA = 10_000
SEMILLA = 42

# Un color fijo por clúster (paleta revisada para daltonismo)
COLORES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
TINTA, TINTA_SEC, REJILLA = "#191919", "#666666", "#e7e7e7"

# CARGAR EL ESCALADOR Y EL MODELO ENTRENADOS
escalador = joblib.load(RAIZ / "modelos" / "scaler.joblib")
modelo = joblib.load(RAIZ / "modelos" / "modelo_kmeans.joblib")

# LEER LOS PEDIDOS DESDE MYSQL Y TOMAR LA MISMA MUESTRA DEL ENTRENAMIENTO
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
muestra = df_pedidos.sample(n=TAMANO_MUESTRA, random_state=SEMILLA)

# ASIGNAR CADA PEDIDO A SU ZONA CON EL MODELO
muestra["cluster"] = modelo.predict(escalador.transform(muestra[CARACTERISTICAS]))

# CENTROIDES EN GPS (desescalados)
centroides = pd.DataFrame(escalador.inverse_transform(modelo.cluster_centers_), columns=CARACTERISTICAS)

# GRAFICAR: longitud en X, latitud en Y
fig, ax = plt.subplots(figsize=(11, 9))
for k in range(modelo.n_clusters):
    zona = muestra[muestra["cluster"] == k]
    ax.scatter(zona["longitud"], zona["latitud"], s=6, alpha=0.5, color=COLORES[k],
               linewidths=0, label=f"Zona {k} ({len(zona):,} pedidos)")

for k, centro in centroides.iterrows():
    ax.scatter(centro["longitud"], centro["latitud"], s=320, marker="*", color=COLORES[k],
               edgecolors=TINTA, linewidths=1.5, zorder=3)
    ax.annotate(f"Dark Store {k}\n({centro['latitud']:.4f}, {centro['longitud']:.4f})",
                (centro["longitud"], centro["latitud"]), xytext=(12, 8),
                textcoords="offset points", fontsize=9, color=TINTA, zorder=4,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor=REJILLA, alpha=0.9))

# Proporción real: un grado de longitud en NYC mide menos que uno de latitud
ax.set_aspect(1 / math.cos(math.radians(muestra["latitud"].mean())))

ax.set_title("Zonas de reparto y ubicación óptima de las Dark Stores (K-Means, K=6)",
             color=TINTA, fontsize=14, loc="left")
ax.set_xlabel("Longitud", color=TINTA_SEC)
ax.set_ylabel("Latitud", color=TINTA_SEC)
ax.grid(color=REJILLA, linewidth=1)
ax.set_axisbelow(True)
for lado in ax.spines.values():
    lado.set_color(REJILLA)
ax.tick_params(colors=TINTA_SEC)

leyenda = ax.legend(loc="upper left", markerscale=3, frameon=True, fontsize=9,
                    title=f"Muestra de {TAMANO_MUESTRA:,} pedidos  ·  ★ = Dark Store")
leyenda.get_frame().set_edgecolor(REJILLA)
for lh in leyenda.legend_handles:
    lh.set_alpha(1)

fig.tight_layout()
ruta = RAIZ / "graficas" / "mapa_clusters.png"
fig.savefig(ruta, dpi=150, facecolor="white")
print(f"Mapa guardado en {ruta.relative_to(RAIZ)}")
