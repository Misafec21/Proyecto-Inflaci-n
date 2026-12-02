# =============================================================================
# Proyecto  : Inflacion_Mexico - UABC - Grupo 952
# Integrantes: Soberanis Arteaga Jesús Antonio, Misael Alejandro Felix Camacho,
#              Leonel Antonio Mendoza Gonzalez
#
# ARCHIVO: inyeccion.py
# DESCRIPCIÓN: Mete los datos limpios (datos/limpios) a MySQL con
#              mysql-connector-python. Requiere haber creado antes la base
#              (creacion_bd.py, o esquema_bd.sql ejecutado en MySQL Workbench).
#   1) Carga los catálogos: fuentes, sexenios, indicadores y periodos
#      (a cada mes se le asigna el sexenio al que pertenece).
#   2) Carga la tabla de hechos: mediciones_economicas.
#      Todo va en una sola transacción: si algo falla se hace ROLLBACK y la
#      base queda como estaba. Usa INSERT ... ON DUPLICATE KEY UPDATE, así
#      que se puede correr varias veces sin duplicar registros.
#   3) Al terminar, exporta economia_sexenios_mx.sql: la estructura más
#      todos los datos como INSERTs, para revisar la base con un solo archivo.
#
# CÓMO CORRERLO: python inyeccion.py
# =============================================================================

from datetime import date, datetime
from decimal import Decimal

import mysql.connector
import pandas as pd

from config import (
    ARCHIVO_ESQUEMA,
    ARCHIVO_SQL_COMPLETO,
    CARPETA_LIMPIOS,
    DB_CONFIG,
    FUENTES,
    INDICADORES_BANXICO,
    MYSQL_BASE_DATOS,
    SEXENIOS,
)

ARCHIVO_MEDICIONES = CARPETA_LIMPIOS / "mediciones_limpias.csv"

# Orden de las tablas: primero catálogos, luego hechos (por las llaves foráneas)
TABLAS = ["cat_fuentes", "cat_sexenios", "cat_periodos", "cat_indicadores",
          "mediciones_economicas"]
FILAS_POR_INSERT = 100


def valor_o_nulo(valor):
    """Convierte NaN de pandas en None para que MySQL lo guarde como NULL."""
    if valor is None or pd.isna(valor):
        return None
    return float(valor)


class CargadorMySQL:
    """Maneja la conexión a MySQL y la carga de cada tabla."""

    def __init__(self, configuracion):
        self.conexion = mysql.connector.connect(**configuracion)
        self.cursor = self.conexion.cursor()

    def faltan_tablas(self):
        """Regresa la lista de tablas que no existen en la base."""
        self.cursor.execute("SHOW TABLES")
        existentes = {fila[0] for fila in self.cursor.fetchall()}
        return [tabla for tabla in TABLAS if tabla not in existentes]

    def mapa(self, consulta):
        """Regresa un diccionario {clave: id} a partir de una consulta de 2 columnas."""
        self.cursor.execute(consulta)
        return {clave: identificador for clave, identificador in self.cursor.fetchall()}

    def cargar_fuentes(self):
        sql = ("INSERT INTO cat_fuentes (clave, nombre, url) VALUES (%s, %s, %s) "
               "ON DUPLICATE KEY UPDATE nombre = VALUES(nombre), url = VALUES(url)")
        for clave, info in FUENTES.items():
            self.cursor.execute(sql, (clave, info["nombre"], info["url"]))

    def cargar_sexenios(self):
        sql = ("INSERT INTO cat_sexenios (nombre_corto, presidente, fecha_inicio, fecha_fin) "
               "VALUES (%s, %s, %s, %s) "
               "ON DUPLICATE KEY UPDATE presidente = VALUES(presidente), "
               "fecha_inicio = VALUES(fecha_inicio), fecha_fin = VALUES(fecha_fin)")
        for nombre_corto, presidente, inicio, fin in SEXENIOS:
            self.cursor.execute(sql, (nombre_corto, presidente, inicio, fin))

    def cargar_indicadores(self):
        fuentes = self.mapa("SELECT clave, fuente_id FROM cat_fuentes")
        sql = ("INSERT INTO cat_indicadores "
               "(clave_serie, nombre, unidad, tipo_variacion, frecuencia_origen, fuente_id) "
               "VALUES (%s, %s, %s, %s, %s, %s) "
               "ON DUPLICATE KEY UPDATE nombre = VALUES(nombre), unidad = VALUES(unidad), "
               "tipo_variacion = VALUES(tipo_variacion), frecuencia_origen = VALUES(frecuencia_origen), "
               "fuente_id = VALUES(fuente_id)")
        for clave, info in INDICADORES_BANXICO.items():
            self.cursor.execute(sql, (clave, info["nombre"], info["unidad"], info["tipo_variacion"],
                                      info["frecuencia_origen"], fuentes["BANXICO"]))

    def cargar_periodos(self, fechas):
        """Inserta cada mes con el sexenio al que pertenece."""
        self.cursor.execute("SELECT sexenio_id, fecha_inicio, fecha_fin FROM cat_sexenios")
        sexenios = self.cursor.fetchall()
        sql = "INSERT IGNORE INTO cat_periodos (fecha, anio, mes, sexenio_id) VALUES (%s, %s, %s, %s)"
        for fecha in sorted(set(fechas)):
            fecha = pd.Timestamp(fecha).date()
            sexenio_id = None
            for identificador, inicio, fin in sexenios:
                if inicio <= fecha <= fin:
                    sexenio_id = identificador
            if sexenio_id is None:
                raise ValueError(f"El mes {fecha} no cae en ningún sexenio de config.py")
            self.cursor.execute(sql, (fecha, fecha.year, fecha.month, sexenio_id))

    def cargar_mediciones(self, tabla):
        periodos = self.mapa("SELECT fecha, periodo_id FROM cat_periodos")
        indicadores = self.mapa("SELECT clave_serie, indicador_id FROM cat_indicadores")
        sql = ("INSERT INTO mediciones_economicas "
               "(periodo_id, indicador_id, valor, variacion_mensual, variacion_anual) "
               "VALUES (%s, %s, %s, %s, %s) "
               "ON DUPLICATE KEY UPDATE valor = VALUES(valor), "
               "variacion_mensual = VALUES(variacion_mensual), variacion_anual = VALUES(variacion_anual)")
        total = 0
        for fila in tabla.itertuples(index=False):
            periodo_id = periodos[pd.Timestamp(fila.fecha).date()]
            self.cursor.execute(sql, (periodo_id, indicadores[fila.clave_serie], float(fila.valor),
                                      valor_o_nulo(fila.variacion_mensual),
                                      valor_o_nulo(fila.variacion_anual)))
            total += 1
        return total

    def imprimir_conteos(self):
        print("\n  Registros por tabla:")
        total = 0
        for tabla in TABLAS:
            self.cursor.execute(f"SELECT COUNT(*) FROM {tabla}")
            cantidad = self.cursor.fetchone()[0]
            total += cantidad
            print(f"    {tabla:<24} {cantidad:>5}")
        print(f"    {'TOTAL':<24} {total:>5}")

    def exportar_sql(self):
        """Escribe economia_sexenios_mx.sql con la estructura y todos los datos."""
        esquema = ARCHIVO_ESQUEMA.read_text(encoding="utf-8")
        esquema = esquema[esquema.index("CREATE DATABASE"):]  # sin el comentario de encabezado

        bloques = [
            "-- =============================================================================\n"
            "-- Proyecto  : Inflacion_Mexico - UABC - Grupo 952\n"
            "-- ARCHIVO   : economia_sexenios_mx.sql\n"
            f"-- Generado  : {datetime.now():%Y-%m-%d %H:%M} con inyeccion.py\n"
            "-- Descripción:\n"
            "--   Base de datos COMPLETA: estructura (5 tablas en 3FN y 3 vistas) y todos\n"
            "--   los datos reales extraídos de la API de Banxico como INSERTs.\n"
            "--   Para revisarla basta con ejecutar este archivo en MySQL:\n"
            "--     mysql -u root -p < economia_sexenios_mx.sql\n"
            "--   ATENCIÓN: borra y vuelve a crear la base economia_sexenios_mx.\n"
            "-- =============================================================================\n\n"
            "SET NAMES utf8mb4;\n"
            f"DROP DATABASE IF EXISTS {MYSQL_BASE_DATOS};\n",
            esquema,
        ]

        for tabla in TABLAS:
            self.cursor.execute(f"SELECT * FROM {tabla}")
            columnas = ", ".join(descripcion[0] for descripcion in self.cursor.description)
            filas = self.cursor.fetchall()
            bloques.append(f"-- Datos: {tabla} ({len(filas)} registros)")
            for inicio in range(0, len(filas), FILAS_POR_INSERT):
                bloque = filas[inicio:inicio + FILAS_POR_INSERT]
                valores = ",\n".join("  (" + ", ".join(texto_sql(v) for v in fila) + ")" for fila in bloque)
                bloques.append(f"INSERT INTO {tabla} ({columnas}) VALUES\n{valores};\n")

        ARCHIVO_SQL_COMPLETO.write_text("\n".join(bloques), encoding="utf-8")
        print(f"\n  Archivo .sql con INSERTs generado: {ARCHIVO_SQL_COMPLETO}")

    def cerrar(self):
        self.cursor.close()
        self.conexion.close()


def texto_sql(valor):
    """Convierte un valor de Python al texto que MySQL entiende en un INSERT."""
    if valor is None:
        return "NULL"
    if isinstance(valor, (int, float, Decimal)):
        return str(valor)
    if isinstance(valor, (date, datetime)):
        return f"'{valor.isoformat()}'"
    texto = str(valor).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{texto}'"


def inyectar_datos():
    """Carga todo en MySQL y exporta el .sql. Regresa True si terminó bien."""
    print("=" * 64)
    print(" PASO 4 - INYECCIÓN DE DATOS A MYSQL")
    print("=" * 64)

    if not ARCHIVO_MEDICIONES.exists():
        print("  No hay datos limpios. Corra primero: python limpieza.py")
        return False

    mediciones = pd.read_csv(ARCHIVO_MEDICIONES)

    try:
        cargador = CargadorMySQL(DB_CONFIG)
    except mysql.connector.Error as error:
        if error.errno == 1049:
            print("  La base de datos no existe. Ejecute esquema_bd.sql en Workbench o: python creacion_bd.py")
        else:
            print(f"  No se pudo conectar a MySQL: {error}")
            print("  Revise MYSQL_USUARIO y MYSQL_CONTRASENA en config.py")
        return False

    faltantes = cargador.faltan_tablas()
    if faltantes:
        print(f"  Faltan tablas: {', '.join(faltantes)}")
        print("  Ejecute esquema_bd.sql en Workbench o: python creacion_bd.py")
        cargador.cerrar()
        return False

    try:
        # mysql-connector trabaja sin autocommit: todo lo que se ejecute desde aquí
        # queda en una sola transacción hasta el commit() (o se deshace con rollback())
        cargador.conexion.commit()  # cierra la consulta anterior (SHOW TABLES)

        cargador.cargar_fuentes()
        cargador.cargar_sexenios()
        cargador.cargar_indicadores()

        cargador.cargar_periodos(mediciones["fecha"])
        print(f"  Mediciones cargadas: {cargador.cargar_mediciones(mediciones)}")

        cargador.conexion.commit()
        print("  COMMIT realizado.")
        cargador.imprimir_conteos()
        cargador.exportar_sql()
        print("\n  Siguiente paso: streamlit run dashboards.py")
        return True

    except (mysql.connector.Error, KeyError, ValueError) as error:
        cargador.conexion.rollback()
        print(f"  Error durante la carga, se hizo ROLLBACK: {error}")
        return False

    finally:
        cargador.cerrar()


if __name__ == "__main__":
    inyectar_datos()