"""
Paso 8 - Tablero web de logística: asigna cada pedido nuevo a su Dark Store.

Uso:
  python app/app.py      ->  http://127.0.0.1:5000

Para abrirla desde otro dispositivo de la red (con el modo depuración apagado):
  FLASK_HOST=0.0.0.0 python app/app.py
"""

import os
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import mysql.connector
from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, url_for

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

app = Flask(__name__)

# CARGAR EL ESCALADOR Y EL MODELO CUANDO SE INICIA EL SERVIDOR
escalador = joblib.load(RAIZ / "modelos" / "scaler.joblib")
modelo = joblib.load(RAIZ / "modelos" / "modelo_kmeans.joblib")
# Centroides en GPS (se desescalan una sola vez)
CENTROIDES = escalador.inverse_transform(modelo.cluster_centers_)

# RANGOS REALES PERMITIDOS (misma zona de NYC que se usó al limpiar los datos)
RANGOS = {
    "latitud": (40.5, 41.0),
    "longitud": (-74.3, -73.7),
    "franja_horaria": (0, 23),
}
ETIQUETAS = {"latitud": "Latitud", "longitud": "Longitud", "franja_horaria": "Franja horaria"}

# PERFIL Y RECOMENDACIÓN DE CADA DARK STORE (paso 7, sacados del análisis de cada zona)
PERFILES = {
    0: ("Brooklyn Residencial",
        "Reforzar el turno nocturno (20–22 h) y los fines de semana; surtir productos de hogar y cena."),
    1: ("Midtown Corporativo",
        "Máxima capacidad de lunes a viernes de 16 a 18 h; reparto a pie o en bici; reducir personal en fin de semana."),
    2: ("Aeropuerto JFK",
        "Punto de entrega exprés en terminales con flota pequeña en horario de tarde."),
    3: ("Queens Norte / LaGuardia",
        "Usar motos o vehículos y agrupar rutas; evaluar un mini-centro extra si crece la demanda."),
    4: ("Newark (Nueva Jersey)",
        "No conviene un almacén grande: punto de acopio pequeño o alianza con un tercero, con pedidos agrupados."),
    5: ("Bajo Manhattan / Downtown",
        "Centro principal: operación extendida con refuerzo de 17 a 18 h y en la noche; reparto a pie o en bici."),
}

# Mismo color por zona que en graficas/mapa_clusters.png
COLORES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]

# Pedidos de ejemplo para llenar el formulario con un clic
EJEMPLOS = [
    {"nombre": "Times Square", "latitud": 40.758, "longitud": -73.9855, "franja": 17},
    {"nombre": "Wall Street", "latitud": 40.706, "longitud": -74.009, "franja": 9},
    {"nombre": "Park Slope", "latitud": 40.671, "longitud": -73.9814, "franja": 21},
    {"nombre": "LaGuardia", "latitud": 40.7769, "longitud": -73.874, "franja": 19},
    {"nombre": "JFK", "latitud": 40.6413, "longitud": -73.7781, "franja": 14},
    {"nombre": "Newark", "latitud": 40.6895, "longitud": -74.1745, "franja": 9},
]


def conectar():
    return mysql.connector.connect(
        host=os.environ["MYSQL_HOST"],
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ["MYSQL_DATABASE"],
    )


def distancia_haversine_km(lat1, lon1, lat2, lon2):
    """Distancia en línea recta sobre la superficie de la Tierra entre dos puntos GPS.
    Sirve con números sueltos y también con arreglos de numpy."""
    radio_tierra_km = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return 2 * radio_tierra_km * np.arcsin(np.sqrt(a))


def cargar_datos_mapa():
    """Lee los pedidos históricos y regresa (puntos del mapa, estadísticas por zona).
    Puntos: la misma muestra de 10,000 del entrenamiento. Estadísticas: con todos los pedidos."""
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("SELECT latitud, longitud, franja_horaria FROM dataset_limpio ORDER BY id")
    df = pd.DataFrame(cursor.fetchall(), columns=["latitud", "longitud", "franja"])
    cursor.close()
    conexion.close()
    df[["latitud", "longitud"]] = df[["latitud", "longitud"]].astype(float)

    # Muestra para dibujar el mapa
    muestra = df[["latitud", "longitud"]].sample(n=10_000, random_state=42)
    clusters_muestra = modelo.predict(escalador.transform(muestra))
    puntos = [[round(lat, 5), round(lon, 5), int(c)]
              for (lat, lon), c in zip(muestra.itertuples(index=False), clusters_muestra)]

    # Estadísticas de cada zona con TODOS los pedidos
    df["cluster"] = modelo.predict(escalador.transform(df[["latitud", "longitud"]]))
    df["km"] = distancia_haversine_km(df["latitud"].values, df["longitud"].values,
                                      CENTROIDES[df["cluster"].values, 0], CENTROIDES[df["cluster"].values, 1])
    estadisticas = {
        int(k): {"pedidos": len(g), "porcentaje": round(len(g) / len(df) * 100, 1),
                 "dist_media": round(float(g["km"].mean()), 2), "hora_pico": int(g["franja"].mode().iloc[0])}
        for k, g in df.groupby("cluster")
    }
    return puntos, estadisticas


# DATOS DEL MAPA (se preparan una sola vez al iniciar el servidor)
try:
    PUNTOS_MAPA, ESTADISTICAS = cargar_datos_mapa()
except mysql.connector.Error as error:
    # Sin MySQL la app arranca igual: el mapa muestra solo las Dark Stores
    print(f"AVISO: no se pudieron leer los pedidos para el mapa ({error})")
    PUNTOS_MAPA, ESTADISTICAS = [], {}

DARK_STORES = [
    {"cluster": k, "lat": round(float(lat), 6), "lon": round(float(lon), 6),
     "perfil": PERFILES[k][0], "recomendacion": PERFILES[k][1], "color": COLORES[k],
     "stats": ESTADISTICAS.get(k)}
    for k, (lat, lon) in enumerate(CENTROIDES)
]


def validar(formulario):
    """Convierte y revisa los datos del formulario. Regresa (datos, mensaje_de_error, campo_con_error)."""
    datos = {}
    for campo, tipo in (("latitud", float), ("longitud", float), ("franja_horaria", int)):
        texto = formulario.get(campo, "").strip().replace(",", ".")
        try:
            datos[campo] = tipo(texto)
        except ValueError:
            entero = " entero" if tipo is int else ""
            return None, f"{ETIQUETAS[campo]} debe ser un número{entero}.", campo
        minimo, maximo = RANGOS[campo]
        if not minimo <= datos[campo] <= maximo:
            return None, f"{ETIQUETAS[campo]} fuera de rango: debe estar entre {minimo} y {maximo}.", campo
    return datos, None, None


def leer_historial(limite=50):
    """Regresa (filas, se_pudo_leer). Si MySQL no responde, la página sigue funcionando."""
    try:
        conexion = conectar()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("SELECT * FROM historial_segmentacion ORDER BY id DESC LIMIT %s", (limite,))
        filas = cursor.fetchall()
        cursor.close()
        conexion.close()
        return filas, True
    except mysql.connector.Error as error:
        app.logger.warning("No se pudo leer el historial: %s", error)
        return [], False


def pagina(consulta=None, resultado=None, **datos):
    """Muestra index.html con lo que siempre necesita (historial, rangos y mapa)."""
    historial, bd_ok = leer_historial()
    if consulta:
        resultado = next((fila for fila in historial if fila["id"] == consulta), None)
        if resultado:
            resultado["recomendacion"] = PERFILES[resultado["cluster_asignado"]][1]
    datos.setdefault("error", None)
    datos.setdefault("campo_error", None)
    datos.setdefault("error_bd", None if bd_ok else "No se pudo leer el historial: MySQL no responde.")
    datos.setdefault("valores", {})
    return render_template("index.html", historial=historial, resultado=resultado, rangos=RANGOS,
                           puntos=PUNTOS_MAPA, dark_stores=DARK_STORES, ejemplos=EJEMPLOS, **datos)


@app.route("/", methods=["GET", "POST"])
def inicio():
    if request.method == "POST":
        datos, error, campo_error = validar(request.form)
        if error:
            return pagina(error=error, campo_error=campo_error, valores=request.form)

        # PREDECIR: el modelo solo usa latitud y longitud (la franja se guarda pero no entra al modelo)
        pedido = pd.DataFrame([{c: datos[c] for c in escalador.feature_names_in_}])
        cluster = int(modelo.predict(escalador.transform(pedido))[0])
        centro_lat, centro_lon = CENTROIDES[cluster]
        distancia = distancia_haversine_km(datos["latitud"], datos["longitud"], centro_lat, centro_lon)
        perfil, recomendacion = PERFILES[cluster]
        resultado = {
            "id": None,
            "latitud_ingresada": datos["latitud"], "longitud_ingresada": datos["longitud"],
            "franja_horaria": datos["franja_horaria"], "cluster_asignado": cluster,
            "perfil_descriptivo": perfil, "recomendacion": recomendacion,
            "centro_lat": round(float(centro_lat), 6), "centro_lon": round(float(centro_lon), 6),
            "distancia_km": round(distancia, 3),
        }

        # GUARDAR LA CONSULTA EN EL HISTORIAL
        try:
            conexion = conectar()
            cursor = conexion.cursor()
            cursor.execute(
                """INSERT INTO historial_segmentacion
                   (latitud_ingresada, longitud_ingresada, franja_horaria, cluster_asignado,
                    perfil_descriptivo, centro_lat, centro_lon, distancia_km)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (datos["latitud"], datos["longitud"], datos["franja_horaria"], cluster,
                 perfil, resultado["centro_lat"], resultado["centro_lon"], resultado["distancia_km"]),
            )
            conexion.commit()
            nuevo_id = cursor.lastrowid
            cursor.close()
            conexion.close()
        except mysql.connector.Error as error:
            # La asignación sí se calculó: se muestra aunque no se pueda guardar
            app.logger.warning("No se pudo guardar la consulta: %s", error)
            return pagina(resultado=resultado,
                          error_bd="El pedido se asignó, pero no se pudo guardar en el historial: MySQL no responde.")

        # Redirigir evita que al recargar la página se guarde el mismo pedido dos veces
        return redirect(url_for("inicio", consulta=nuevo_id))

    # GET: formulario, resultado de la última consulta (si hay), mapa e historial
    return pagina(consulta=request.args.get("consulta", type=int))


if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    # El depurador de Flask permite ejecutar código: solo se activa cuando la app es local
    app.run(host=host, port=5000, debug=(host == "127.0.0.1"))
