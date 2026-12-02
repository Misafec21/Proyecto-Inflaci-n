# =============================================================================
# Proyecto  : Inflacion_Mexico - UABC - Grupo 952
# Integrantes: Soberanis Arteaga Jesús Antonio, Misael Alejandro Felix Camacho,
#              Leonel Antonio Mendoza Gonzalez
#
# ARCHIVO: extraccion.py
# DESCRIPCIÓN: Descarga de la API del SIE de Banxico (librería requests)
#              las 3 series del proyecto y las guarda "en crudo" (sin limpiar):
#                SP1     INPC general (índice mensual)
#                SL11298 Salario mínimo general (pesos por día, mensual)
#                SF43718 Tipo de cambio FIX (pesos por dólar, diario)
#              Antes de descargar, confirma con la API el nombre oficial de
#              cada serie para asegurarse de que el ID es el correcto.
#              -> datos/crudos/banxico_crudo.csv
#
# CÓMO CORRERLO: python extraccion.py
# =============================================================================

import time
from datetime import date

import pandas as pd
import requests

from config import (
    BANXICO_TOKEN,
    BANXICO_URL,
    CARPETA_CRUDOS,
    FECHA_INICIO,
    INDICADORES_BANXICO,
    crear_carpetas,
)

ARCHIVO_BANXICO = CARPETA_CRUDOS / "banxico_crudo.csv"


class ClienteBanxico:
    """Se encarga de hacer las peticiones a la API de Banxico."""

    def __init__(self, token):
        self.encabezados = {
            "Bmx-Token": token,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0",
        }

    def consultar(self, ruta):
        """Hace la petición GET. Reintenta hasta 3 veces; regresa el JSON o None."""
        url = BANXICO_URL + ruta
        for intento in range(1, 4):
            try:
                respuesta = requests.get(url, headers=self.encabezados, timeout=30)
            except requests.exceptions.RequestException as error:
                print(f"    Intento {intento}/3 sin conexión: {error.__class__.__name__}")
                time.sleep(2 * intento)
                continue

            if respuesta.status_code == 200:
                return respuesta.json()
            if respuesta.status_code in (401, 403):
                print("    Banxico rechazó el token. Genere uno nuevo en:")
                print("    https://www.banxico.org.mx/SieAPIRest/service/v1/token")
                return None
            if respuesta.status_code == 404:
                return None

            print(f"    Intento {intento}/3: Banxico respondió código {respuesta.status_code}")
            time.sleep(2 * intento)
        return None

    def titulo_serie(self, id_serie):
        """Regresa el nombre oficial de la serie según Banxico (o None si no existe)."""
        resultado = self.consultar(f"/{id_serie}")
        if resultado is None:
            return None
        series = resultado.get("bmx", {}).get("series", [])
        if not series:
            return None
        return series[0].get("titulo")

    def datos_serie(self, id_serie, fecha_inicio, fecha_fin):
        """Regresa la lista de registros {'fecha': 'dd/mm/aaaa', 'dato': '...'}."""
        resultado = self.consultar(f"/{id_serie}/datos/{fecha_inicio}/{fecha_fin}")
        if resultado is None:
            return []
        series = resultado.get("bmx", {}).get("series", [])
        if not series:
            return []
        return series[0].get("datos", []) or []


def extraer_banxico():
    """Descarga las series de Banxico. Regresa True si se guardó el archivo."""
    print("=" * 64)
    print(" PASO 1 - EXTRACCIÓN: API de Banxico (SIE)")
    print("=" * 64)

    cliente = ClienteBanxico(BANXICO_TOKEN)
    fecha_fin = date.today().isoformat()
    filas = []

    for id_serie, info in INDICADORES_BANXICO.items():
        print(f"\n  {id_serie} - {info['nombre']}")

        titulo = cliente.titulo_serie(id_serie)
        if titulo is None:
            print("    [X] La serie no respondió; se omite.")
            continue
        print(f"    Nombre oficial en Banxico: {titulo}")

        registros = cliente.datos_serie(id_serie, FECHA_INICIO, fecha_fin)
        if not registros:
            print("    [X] No regresó datos; se omite.")
            continue

        for registro in registros:
            filas.append({
                "id_serie": id_serie,
                "titulo_banxico": titulo,
                "fecha": registro.get("fecha", ""),
                "dato": registro.get("dato", ""),
            })
        print(f"    [OK] {len(registros)} registros "
              f"({registros[0].get('fecha')} a {registros[-1].get('fecha')})")
        time.sleep(1)  # pausa para no saturar la API

    if not filas:
        print("\n  No se descargó ninguna serie. Revise su internet y el token.")
        return False

    tabla = pd.DataFrame(filas)
    tabla.to_csv(ARCHIVO_BANXICO, index=False, encoding="utf-8")
    print(f"\n  Total de registros crudos: {len(tabla)}")
    print(f"  Archivo guardado: {ARCHIVO_BANXICO}")
    return True


if __name__ == "__main__":
    crear_carpetas()
    if extraer_banxico():
        print("  Siguiente paso: python limpieza.py")