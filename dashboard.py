# =============================================================================
# Proyecto  : Inflacion_Mexico - UABC - Grupo 952
# Integrantes: Soberanis Arteaga Jesús Antonio, Misael Alejandro Felix Camacho,
#              Leonel Antonio Mendoza Gonzalez
#
# ARCHIVO: dashboards.py
# DESCRIPCIÓN: Aplicación web en Streamlit con 3 dashboards que leen las
#              vistas de MySQL y comparan los últimos tres sexenios:
#   1) ¿En qué sexenio subieron más los precios?   -> vw_inflacion_sexenio
#   2) ¿El salario mínimo le ganó a la inflación?  -> vw_salario_real
#   3) ¿Cómo nos pega el dólar?                    -> vw_dolar_vs_inflacion
#   En la barra lateral se elige el dashboard y el rango de años.
#
# CÓMO CORRERLO: streamlit run dashboards.py
# =============================================================================

import mysql.connector
import pandas as pd
import streamlit as st

from config import DB_CONFIG

st.set_page_config(page_title="Economía por sexenio · UABC Grupo 952", layout="wide")

MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
META_BANXICO = 3.0


# =============================================================================
# Funciones de apoyo
# =============================================================================
@st.cache_data(ttl=600, show_spinner=False)
def consultar(sql, parametros=()):
    """Ejecuta un SELECT en MySQL y regresa un DataFrame.
    'fecha' se convierte a fecha y las demás columnas a número (menos 'sexenio')."""
    conexion = mysql.connector.connect(**DB_CONFIG)
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(sql, parametros)
        filas = cursor.fetchall()
        cursor.close()
    finally:
        conexion.close()

    tabla = pd.DataFrame(filas)
    if tabla.empty:
        return tabla
    for columna in tabla.columns:
        if columna == "fecha":
            tabla[columna] = pd.to_datetime(tabla[columna])
        elif columna != "sexenio":
            tabla[columna] = pd.to_numeric(tabla[columna], errors="coerce")
    return tabla


def mensaje_error(error):
    """Traduce los errores más comunes de MySQL a un mensaje entendible."""
    numero = getattr(error, "errno", None)
    if numero == 1045:
        return "MySQL rechazó el usuario o la contraseña. Revise MYSQL_USUARIO y MYSQL_CONTRASENA en config.py."
    if numero == 1049:
        return ("La base economia_sexenios_mx no existe. Corra creacion_bd.py e inyeccion.py, "
                "o importe economia_sexenios_mx.sql.")
    if numero in (1146, 1356):
        return f"Faltan tablas o vistas. Vuelva a correr creacion_bd.py e inyeccion.py. Detalle: {error}"
    if numero in (2002, 2003, 2005, 2006, 2013):
        return "No se pudo conectar a MySQL. Verifique que el servidor esté encendido."
    return f"Error al consultar la base de datos: {error}"


def mes_anio(fecha):
    """Convierte una fecha en texto tipo 'oct 2026'."""
    return f"{MESES[fecha.month - 1]} {fecha.year}"


def etiquetas_sexenio(datos):
    """Regresa {sexenio: 'años sexenio'}, por ejemplo '2012-2018 Peña Nieto'.
    Empezar con el año hace que las gráficas salgan en orden cronológico."""
    etiquetas = {}
    for sexenio, grupo in datos.groupby("sexenio"):
        inicio, fin = grupo["fecha"].min().year, grupo["fecha"].max().year
        anios = f"{inicio}-{fin}" if inicio != fin else f"{inicio}"
        etiquetas[sexenio] = f"{anios} {sexenio}"
    return etiquetas


def cambio_por_sexenio(datos, columna):
    """Cambio en % de una columna entre el primer y el último mes de cada sexenio.
    Regresa {sexenio: cambio} en orden cronológico."""
    cambios = {}
    grupos = sorted(datos.groupby("sexenio"), key=lambda par: par[1]["fecha"].min())
    for sexenio, grupo in grupos:
        grupo = grupo.dropna(subset=[columna]).sort_values("fecha")
        if len(grupo) > 1:
            cambios[sexenio] = round((grupo[columna].iloc[-1] / grupo[columna].iloc[0] - 1) * 100, 2)
    return cambios


def grafica_por_sexenio(cambios, etiquetas, nombre):
    """Dibuja una gráfica de barras con un valor por sexenio."""
    if cambios:
        serie = pd.Series({etiquetas[sexenio]: valor for sexenio, valor in cambios.items()}, name=nombre)
        st.bar_chart(serie)
    else:
        st.info("Se necesitan al menos dos meses de un sexenio para comparar.")


# =============================================================================
# Dashboard 1 - ¿En qué sexenio subieron más los precios?
# =============================================================================
def dashboard_precios(anio_ini, anio_fin):
    st.header("¿En qué sexenio subieron más los precios?")
    st.write("Inflación general anual (cuánto subieron los precios contra el mismo mes del año anterior).")

    try:
        datos = consultar("""
            SELECT fecha, anio, sexenio, inpc_general, inflacion_anual
            FROM vw_inflacion_sexenio
            WHERE anio BETWEEN %s AND %s
            ORDER BY fecha
        """, (anio_ini, anio_fin))
    except mysql.connector.Error as error:
        st.error(mensaje_error(error))
        return

    if not datos.empty:
        datos = datos.dropna(subset=["inflacion_anual"])
    if datos.empty:
        st.warning("No hay datos de inflación para los años seleccionados.")
        return

    etiquetas = etiquetas_sexenio(datos)
    datos["etiqueta"] = datos["sexenio"].map(etiquetas)

    # Resumen por sexenio (en orden cronológico)
    resumen = datos.groupby("sexenio").agg(
        inicio=("fecha", "min"),
        meses=("inflacion_anual", "size"),
        inflacion_promedio=("inflacion_anual", "mean"),
        inflacion_maxima=("inflacion_anual", "max"),
    ).sort_values("inicio").drop(columns=["inicio"]).round(2)
    resumen["subida_de_precios"] = pd.Series(cambio_por_sexenio(datos, "inpc_general"))

    # ---- Indicadores clave ----
    ultimo = datos.iloc[-1]
    columnas = st.columns(1 + min(len(resumen), 3))
    columnas[0].metric(f"Inflación actual ({mes_anio(ultimo['fecha'])})", f"{ultimo['inflacion_anual']:.2f}%")
    for columna, (sexenio, fila) in zip(columnas[1:], resumen.iterrows()):
        columna.metric(f"Promedio anual con {sexenio}", f"{fila['inflacion_promedio']:.2f}%")

    # ---- Gráfica 1: inflación mes a mes, un color por sexenio ----
    st.subheader("Inflación anual mes a mes, por sexenio (%)")
    grafica = datos.pivot_table(index="fecha", columns="etiqueta", values="inflacion_anual")
    grafica["Meta Banxico (3%)"] = META_BANXICO
    st.line_chart(grafica)

    # ---- Gráfica 2: promedio por sexenio ----
    st.subheader("Inflación anual promedio en cada sexenio (%)")
    grafica_por_sexenio(resumen["inflacion_promedio"].to_dict(), etiquetas, "Inflación promedio (%)")

    # ---- Explicación ----
    pico = datos.loc[datos["inflacion_anual"].idxmax()]
    meses_fuera = int((datos["inflacion_anual"] > 4).sum())
    st.subheader("¿Qué significa?")
    texto = (
        f"- Banxico busca una inflación de **3%** (con margen de 2% a 4%). En el periodo elegido "
        f"hubo **{meses_fuera} de {len(datos)} meses** por arriba de 4%.\n"
        f"- El punto más alto fue **{pico['inflacion_anual']:.2f}%** en **{mes_anio(pico['fecha'])}** "
        f"(sexenio de {pico['sexenio']}).\n"
    )
    peor = resumen["inflacion_promedio"].idxmax()
    mejor = resumen["inflacion_promedio"].idxmin()
    if peor != mejor:
        texto += (f"- El sexenio con la inflación promedio más alta fue el de **{peor}** "
                  f"({resumen.loc[peor, 'inflacion_promedio']:.2f}%) y el más bajo el de **{mejor}** "
                  f"({resumen.loc[mejor, 'inflacion_promedio']:.2f}%).\n")
    texto += "- El sexenio actual todavía está en curso, así que su promedio puede cambiar."
    st.markdown(texto)

    with st.expander("Ver resumen por sexenio"):
        st.dataframe(resumen.rename(columns={
            "meses": "Meses",
            "inflacion_promedio": "Inflación promedio (%)",
            "inflacion_maxima": "Inflación máxima (%)",
            "subida_de_precios": "Subida de precios en el periodo (%)",
        }))
    st.caption("Fuente: Banxico, SIE (serie SP1, INPC general) vía vista vw_inflacion_sexenio.")


# =============================================================================
# Dashboard 2 - ¿El salario mínimo le ganó a la inflación?
# =============================================================================
def dashboard_salario(anio_ini, anio_fin):
    st.header("¿El salario mínimo le ganó a la inflación?")
    st.write("Salario mínimo general: lo que se paga (nominal) contra lo que de verdad "
             "alcanza a comprar (real, descontando la inflación).")

    try:
        datos = consultar("""
            SELECT fecha, anio, sexenio, salario_minimo_diario, salario_minimo_mensual,
                   aumento_salario_anual, inpc_general, inflacion_anual, salario_real_diario
            FROM vw_salario_real
            WHERE anio BETWEEN %s AND %s
            ORDER BY fecha
        """, (anio_ini, anio_fin))
    except mysql.connector.Error as error:
        st.error(mensaje_error(error))
        return

    if not datos.empty:
        datos = datos.dropna(subset=["salario_minimo_diario", "salario_real_diario"])
    if datos.empty:
        st.warning("No hay datos del salario mínimo para los años seleccionados.")
        return

    ultimo = datos.iloc[-1]
    primero = datos.iloc[0]
    cambio_nominal = (ultimo["salario_minimo_diario"] / primero["salario_minimo_diario"] - 1) * 100
    cambio_precios = (ultimo["inpc_general"] / primero["inpc_general"] - 1) * 100
    cambio_real = (ultimo["salario_real_diario"] / primero["salario_real_diario"] - 1) * 100

    # ---- Indicadores clave ----
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(f"Salario mínimo diario ({mes_anio(ultimo['fecha'])})",
                f"${ultimo['salario_minimo_diario']:,.2f}")
    col2.metric("Salario mínimo mensual", f"${ultimo['salario_minimo_mensual']:,.2f}")
    if pd.notna(ultimo["aumento_salario_anual"]) and pd.notna(ultimo["inflacion_anual"]):
        col3.metric("Aumento anual del salario", f"{ultimo['aumento_salario_anual']:.2f}%",
                    f"{ultimo['aumento_salario_anual'] - ultimo['inflacion_anual']:+.2f} pp vs inflación")
    col4.metric(f"Poder de compra desde {mes_anio(primero['fecha'])}", f"{cambio_real:+.1f}%")

    # ---- Gráfica 1: nominal vs real ----
    st.subheader("Salario mínimo diario: nominal vs real (pesos)")
    grafica = datos.set_index("fecha")[["salario_minimo_diario", "salario_real_diario"]]
    grafica.columns = ["Nominal (lo que se paga)", "Real (pesos de julio 2018)"]
    st.line_chart(grafica)

    # ---- Gráfica 2: cambio del poder de compra en cada sexenio ----
    st.subheader("¿Cuánto cambió el poder de compra del salario mínimo en cada sexenio? (%)")
    por_sexenio = cambio_por_sexenio(datos, "salario_real_diario")
    grafica_por_sexenio(por_sexenio, etiquetas_sexenio(datos), "Cambio del salario real (%)")

    # ---- Explicación ----
    st.subheader("¿Qué significa?")
    texto = (
        f"- El **salario nominal** es la cantidad de pesos que se paga. El **salario real** "
        f"descuenta la inflación: dice cuánto alcanza a comprar, en pesos de julio de 2018.\n"
        f"- Entre {mes_anio(primero['fecha'])} y {mes_anio(ultimo['fecha'])} el salario mínimo "
        f"subió **{cambio_nominal:.1f}%** y los precios (INPC) subieron **{cambio_precios:.1f}%**. "
        f"El poder de compra cambió **{cambio_real:+.1f}%**.\n"
    )
    for sexenio, cambio in por_sexenio.items():
        texto += f"- En el sexenio de **{sexenio}** el poder de compra del salario mínimo cambió **{cambio:+.1f}%**.\n"
    st.markdown(texto)

    with st.expander("Ver datos"):
        st.dataframe(datos, hide_index=True)
    st.caption("Fuente: Banxico, SIE (series SL11298 y SP1) vía vista vw_salario_real. "
               "Salario mensual = salario diario × 30.4 días. Salario real = salario / INPC × 100.")


# =============================================================================
# Dashboard 3 - ¿Cómo nos pega el dólar?
# =============================================================================
def dashboard_dolar(anio_ini, anio_fin):
    st.header("¿Cómo nos pega el dólar?")
    st.write("Tipo de cambio FIX (pesos por dólar, promedio de cada mes) contra la inflación.")

    try:
        datos = consultar("""
            SELECT fecha, anio, sexenio, tipo_cambio, variacion_dolar_anual, inflacion_anual
            FROM vw_dolar_vs_inflacion
            WHERE anio BETWEEN %s AND %s
            ORDER BY fecha
        """, (anio_ini, anio_fin))
    except mysql.connector.Error as error:
        st.error(mensaje_error(error))
        return

    if not datos.empty:
        datos = datos.dropna(subset=["tipo_cambio"])
    if datos.empty:
        st.warning("No hay datos del tipo de cambio para los años seleccionados.")
        return

    etiquetas = etiquetas_sexenio(datos)
    datos["etiqueta"] = datos["sexenio"].map(etiquetas)
    ultimo = datos.iloc[-1]
    maximo = datos.loc[datos["tipo_cambio"].idxmax()]
    ambos = datos.dropna(subset=["variacion_dolar_anual", "inflacion_anual"])
    correlacion = ambos["variacion_dolar_anual"].corr(ambos["inflacion_anual"]) if len(ambos) > 2 else None

    # ---- Indicadores clave ----
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(f"Dólar promedio ({mes_anio(ultimo['fecha'])})", f"${ultimo['tipo_cambio']:.2f}")
    col2.metric(f"Dólar más caro ({mes_anio(maximo['fecha'])})", f"${maximo['tipo_cambio']:.2f}")
    if pd.notna(ultimo["variacion_dolar_anual"]):
        col3.metric("Cambio del dólar en un año", f"{ultimo['variacion_dolar_anual']:+.2f}%")
    if correlacion is not None and pd.notna(correlacion):
        col4.metric("Relación dólar-inflación (r)", f"{correlacion:.2f}")

    # ---- Gráfica 1: tipo de cambio por sexenio ----
    st.subheader("Pesos por dólar, mes a mes, por sexenio")
    st.line_chart(datos.pivot_table(index="fecha", columns="etiqueta", values="tipo_cambio"))

    # ---- Gráfica 2: cambio anual del dólar vs inflación ----
    st.subheader("Cambio anual del dólar vs inflación anual (%)")
    comparacion = ambos.set_index("fecha")[["variacion_dolar_anual", "inflacion_anual"]]
    comparacion.columns = ["Cambio anual del dólar", "Inflación anual"]
    st.line_chart(comparacion)

    # ---- Gráfica 3: cuánto se movió el dólar en cada sexenio ----
    st.subheader("¿Cuánto cambió el precio del dólar en cada sexenio? (%)")
    por_sexenio = cambio_por_sexenio(datos, "tipo_cambio")
    grafica_por_sexenio(por_sexenio, etiquetas, "Cambio del dólar (%)")

    # ---- Explicación ----
    if correlacion is None or pd.isna(correlacion):
        correlacion = None
        fuerza = "no se puede calcular"
    elif abs(correlacion) < 0.3:
        fuerza = "débil"
    elif abs(correlacion) < 0.6:
        fuerza = "moderada"
    else:
        fuerza = "fuerte"
    st.subheader("¿Qué significa para tu bolsillo?")
    texto = (
        f"- Cuando el dólar sube, todo lo importado (electrónicos, refacciones, gasolina, granos) "
        f"se encarece, y eso puede empujar la inflación.\n"
        f"- El dólar más caro del periodo fue **${maximo['tipo_cambio']:.2f}** en "
        f"**{mes_anio(maximo['fecha'])}**.\n"
    )
    for sexenio, cambio in por_sexenio.items():
        verbo = "subió" if cambio > 0 else "bajó"
        texto += f"- En el sexenio de **{sexenio}** el dólar {verbo} **{abs(cambio):.1f}%**.\n"
    if correlacion is not None:
        texto += (f"- La relación entre el cambio anual del dólar y la inflación es **{fuerza}** "
                  f"(r = {correlacion:.2f}). Es una relación descriptiva, no prueba que una cause la otra.")
    st.markdown(texto)

    with st.expander("Ver datos"):
        st.dataframe(datos.drop(columns=["etiqueta"]), hide_index=True)
    st.caption("Fuente: Banxico, SIE (series SF43718 y SP1) vía vista vw_dolar_vs_inflacion. "
               "El tipo de cambio diario se resume con el promedio de cada mes.")


# =============================================================================
# Aplicación principal
# =============================================================================
DASHBOARDS = {
    " ¿En qué sexenio subieron más los precios?": dashboard_precios,
    " ¿El salario mínimo le ganó a la inflación?": dashboard_salario,
    " ¿Cómo nos pega el dólar?": dashboard_dolar,
}

st.sidebar.title("Economía por sexenio")
st.sidebar.caption("Peña Nieto · López Obrador · Sheinbaum")
seleccion = st.sidebar.radio("Elige un dashboard", list(DASHBOARDS.keys()))

# Rango de años disponible en la base de datos
try:
    rango = consultar("SELECT MIN(anio) AS minimo, MAX(anio) AS maximo FROM cat_periodos")
except mysql.connector.Error as error:
    st.title("Economía de México por sexenio")
    st.error(mensaje_error(error))
    st.stop()

if rango.empty or rango["minimo"].isna().iloc[0]:
    st.title("Economía de México por sexenio")
    st.warning("La base de datos está vacía. Corra creacion_bd.py e inyeccion.py.")
    st.stop()

anio_min = int(rango["minimo"].iloc[0])
anio_max = int(rango["maximo"].iloc[0])
if anio_min < anio_max:
    anio_ini, anio_fin = st.sidebar.slider("Rango de años", anio_min, anio_max, (anio_min, anio_max))
else:
    anio_ini, anio_fin = anio_min, anio_max

if st.sidebar.button("Actualizar datos"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.divider()


st.title("Economía de México por sexenio: precios, salario y dólar")
DASHBOARDS[seleccion](anio_ini, anio_fin)
st.divider()
st.caption("Datos: Banco de México, API del Sistema de Información Económica (SIE). "
           )