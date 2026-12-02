# =============================================================================
# Proyecto  : Inflacion_Mexico - UABC - Grupo 952
# Integrantes: Soberanis Arteaga Jesús Antonio, Misael Alejandro Felix Camacho,
#              Leonel Antonio Mendoza Gonzalez
#
# ARCHIVO: limpieza.py
# DESCRIPCIÓN: Limpia y estandariza los datos crudos con pandas:
#   - Quita valores "N/E" (no existe) y convierte textos a números.
#   - Convierte todas las fechas al primer día de su mes.
#   - El tipo de cambio es diario: se resume con el PROMEDIO de cada mes.
#   - Calcula la variación mensual y anual (en %) de cada serie:
#       variación anual del INPC (SP1)       = inflación general anual
#       variación anual del salario (SL11298) = aumento anual del salario
#       variación anual del dólar (SF43718)   = cuánto se encareció el dólar
#   Se descarga desde diciembre de 2011 solo para poder calcular las
#   variaciones anuales; el análisis empieza en diciembre de 2012.
#   Genera datos/limpios/mediciones_limpias.csv
#
# CÓMO CORRERLO: python limpieza.py
# =============================================================================

import pandas as pd

from config import (
    CARPETA_CRUDOS,
    CARPETA_LIMPIOS,
    FECHA_INICIO_ANALISIS,
    INDICADORES_BANXICO,
    crear_carpetas,
)

ARCHIVO_BANXICO_CRUDO = CARPETA_CRUDOS / "banxico_crudo.csv"
ARCHIVO_MEDICIONES = CARPETA_LIMPIOS / "mediciones_limpias.csv"


def calcular_variaciones(tabla):
    """Agrega a cada serie su variación mensual y anual en porcentaje.

    Para cada mes se busca el valor de 1 y 12 meses antes de la misma serie.
    Si ese mes no existe, la variación queda vacía."""
    tabla = tabla.sort_values(["clave_serie", "fecha"]).copy()

    for meses, nombre in ((1, "variacion_mensual"), (12, "variacion_anual")):
        anterior = tabla[["clave_serie", "fecha", "valor"]].copy()
        anterior["fecha"] = anterior["fecha"] + pd.DateOffset(months=meses)
        anterior = anterior.rename(columns={"valor": "valor_anterior"})
        tabla = tabla.merge(anterior, on=["clave_serie", "fecha"], how="left")
        tabla[nombre] = ((tabla["valor"] / tabla["valor_anterior"] - 1) * 100).round(4)
        tabla = tabla.drop(columns=["valor_anterior"])

    return tabla


def limpiar_banxico():
    """Limpia las series de Banxico. Regresa el DataFrame final o None."""
    if not ARCHIVO_BANXICO_CRUDO.exists():
        print(f"  No existe {ARCHIVO_BANXICO_CRUDO}. Corra primero: python extraccion.py")
        return None

    tabla = pd.read_csv(ARCHIVO_BANXICO_CRUDO, dtype=str)
    total_crudo = len(tabla)

    # Limpieza: textos a números; "N/E" y vacíos se vuelven nulos y se quitan
    tabla["id_serie"] = tabla["id_serie"].str.strip().str.upper()
    tabla["dato"] = tabla["dato"].str.strip().str.replace(",", "", regex=False)
    tabla["valor"] = pd.to_numeric(tabla["dato"], errors="coerce")
    tabla["fecha_dia"] = pd.to_datetime(tabla["fecha"], format="%d/%m/%Y", errors="coerce")
    sin_valor = tabla["valor"].isna().sum()
    tabla = tabla.dropna(subset=["valor", "fecha_dia"])
    tabla = tabla[tabla["id_serie"].isin(INDICADORES_BANXICO.keys())]
    tabla = tabla.drop_duplicates(subset=["id_serie", "fecha_dia"], keep="last")

    # Estandarizar al primer día del mes y dejar un solo dato por mes
    # (el tipo de cambio es diario: queda el promedio del mes)
    tabla["fecha"] = tabla["fecha_dia"].dt.to_period("M").dt.to_timestamp()
    mensual = tabla.groupby(["id_serie", "fecha"], as_index=False)["valor"].mean()
    mensual = mensual.rename(columns={"id_serie": "clave_serie"})
    mensual["valor"] = mensual["valor"].round(4)

    mensual = calcular_variaciones(mensual)
    mensual = mensual[mensual["fecha"] >= pd.Timestamp(FECHA_INICIO_ANALISIS)]

    resultado = mensual[["fecha", "clave_serie", "valor", "variacion_mensual", "variacion_anual"]].copy()
    resultado["fecha"] = resultado["fecha"].dt.strftime("%Y-%m-%d")
    resultado = resultado.sort_values(["clave_serie", "fecha"]).reset_index(drop=True)
    resultado.to_csv(ARCHIVO_MEDICIONES, index=False, encoding="utf-8")

    print(f"  Registros crudos: {total_crudo} | sin valor (N/E): {sin_valor} "
          f"| registros mensuales limpios: {len(resultado)}")
    print(resultado.groupby("clave_serie").agg(registros=("fecha", "size"),
                                                desde=("fecha", "min"),
                                                hasta=("fecha", "max")).to_string())
    print(f"  Archivo guardado: {ARCHIVO_MEDICIONES}")
    return resultado


if __name__ == "__main__":
    crear_carpetas()
    print("=" * 64)
    print(" PASO 2 - LIMPIEZA Y TRANSFORMACIÓN")
    print("=" * 64)
    if limpiar_banxico() is not None:
        print("\n  Siguiente paso: python creacion_bd.py")