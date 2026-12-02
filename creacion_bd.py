# =============================================================================
# Proyecto  : Inflacion_Mexico - UABC - Grupo 952
# Integrantes: Soberanis Arteaga Jesús Antonio, Misael Alejandro Felix Camacho,
#              Leonel Antonio Mendoza Gonzalez
#
# ARCHIVO: creacion_bd.py
# DESCRIPCIÓN: Prepara MySQL para recibir los datos (mysql-connector-python):
#   1) Borra la base economia_sexenios_mx si ya existía, para empezar siempre
#      con la estructura correcta y sin datos viejos.
#   2) Ejecuta esquema_bd.sql: crea la base, las 5 tablas en 3FN (con llaves
#      primarias, foráneas y restricciones) y las 3 vistas de los dashboards.
#   3) Revisa que todas las tablas y vistas hayan quedado creadas.
#   Este paso NO mete datos; eso lo hace inyeccion.py (paso 4).
#
# CÓMO CORRERLO: python creacion_bd.py
# =============================================================================

import mysql.connector

from config import ARCHIVO_ESQUEMA, DB_CONFIG, MYSQL_BASE_DATOS

TABLAS_ESPERADAS = ["cat_fuentes", "cat_sexenios", "cat_periodos", "cat_indicadores",
                    "mediciones_economicas"]
VISTAS_ESPERADAS = ["vw_inflacion_sexenio", "vw_salario_real", "vw_dolar_vs_inflacion"]


def leer_instrucciones_sql(ruta):
    """Lee un archivo .sql y regresa la lista de instrucciones (sin comentarios)."""
    lineas = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea.strip().startswith("--"):
            lineas.append(linea)
    texto = "\n".join(lineas)
    return [instruccion.strip() for instruccion in texto.split(";") if instruccion.strip()]


def crear_base_datos():
    """Crea la base de datos desde cero. Regresa True si todo quedó creado."""
    print("=" * 64)
    print(" PASO 3 - PREPARACIÓN Y CREACIÓN DE LA BASE DE DATOS")
    print("=" * 64)

    # Se conecta sin elegir base de datos, porque todavía no existe
    configuracion = dict(DB_CONFIG)
    configuracion.pop("database", None)
    try:
        conexion = mysql.connector.connect(**configuracion)
    except mysql.connector.Error as error:
        print(f"  No se pudo conectar a MySQL: {error}")
        print("  Revise que MySQL esté encendido y su usuario/contraseña en config.py")
        return False

    cursor = conexion.cursor()
    try:
        print(f"  Borrando la base {MYSQL_BASE_DATOS} si ya existía...")
        cursor.execute(f"DROP DATABASE IF EXISTS {MYSQL_BASE_DATOS}")

        print(f"  Ejecutando {ARCHIVO_ESQUEMA.name}...")
        for instruccion in leer_instrucciones_sql(ARCHIVO_ESQUEMA):
            cursor.execute(instruccion)

        # Revisar qué quedó creado
        cursor.execute("SHOW FULL TABLES")
        creadas = {nombre: tipo for nombre, tipo in cursor.fetchall()}
    except mysql.connector.Error as error:
        print(f"  Error al crear la estructura: {error}")
        return False
    finally:
        cursor.close()
        conexion.close()

    todo_bien = True
    print("\n  Tablas:")
    for tabla in TABLAS_ESPERADAS:
        existe = creadas.get(tabla) == "BASE TABLE"
        todo_bien = todo_bien and existe
        print(f"    {'[OK]' if existe else '[X] '} {tabla}")
    print("  Vistas:")
    for vista in VISTAS_ESPERADAS:
        existe = creadas.get(vista) == "VIEW"
        todo_bien = todo_bien and existe
        print(f"    {'[OK]' if existe else '[X] '} {vista}")

    if todo_bien:
        print("\n  Base de datos lista y vacía. Siguiente paso: python inyeccion.py")
    return todo_bien


if __name__ == "__main__":
    crear_base_datos()