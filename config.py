# =============================================================================
# Proyecto  : Inflacion_Mexico - Inflación, salario mínimo y dólar en
#             México en los últimos tres sexenios
# Universidad: UABC - Facultad de Contaduría y Administración
# Grupo     : 952
# Integrantes:
#   - Soberanis Arteaga Jesús Antonio
#   - Misael Alejandro Felix Camacho
#   - Leonel Antonio Mendoza Gonzalez
#
# ARCHIVO: config.py
# DESCRIPCIÓN: Configuración central. Todos los demás archivos leen de aquí:
#   1) Carpetas donde se guardan los datos.
#   2) Datos de conexión a MySQL.
#   3) Token y series de la API de Banxico.
#   4) Fechas de los sexenios.
#
# INSTRUCCIONES: Solo cambie MYSQL_USUARIO y MYSQL_CONTRASENA con los datos
#                de su MySQL. Lo demás ya está listo.
# =============================================================================

from pathlib import Path

# -----------------------------------------------------------------------------
# 1) Carpetas y archivos (se calculan solos, funcionan en Windows, Mac y Linux)
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CARPETA_CRUDOS = BASE_DIR / "datos" / "crudos"      # datos tal como se descargan
CARPETA_LIMPIOS = BASE_DIR / "datos" / "limpios"    # datos después de la limpieza
ARCHIVO_ESQUEMA = BASE_DIR / "esquema_bd.sql"       # tablas y vistas (sin datos)
ARCHIVO_SQL_COMPLETO = BASE_DIR / "economia_sexenios_mx.sql"  # tablas + vistas + INSERTs


def crear_carpetas():
    """Crea las carpetas de datos si no existen."""
    CARPETA_CRUDOS.mkdir(parents=True, exist_ok=True)
    CARPETA_LIMPIOS.mkdir(parents=True, exist_ok=True)


# -----------------------------------------------------------------------------
# 2) Conexión a MySQL  <-- CAMBIE AQUÍ SU USUARIO Y CONTRASEÑA
# -----------------------------------------------------------------------------
MYSQL_HOST = "localhost"
MYSQL_PUERTO = 3306
MYSQL_USUARIO = "root"
MYSQL_CONTRASENA = "su contraseña"
MYSQL_BASE_DATOS = "economia_sexenios_mx"

# Diccionario que recibe mysql.connector.connect(**DB_CONFIG)
DB_CONFIG = {
    "host": MYSQL_HOST,
    "port": MYSQL_PUERTO,
    "user": MYSQL_USUARIO,
    "password": MYSQL_CONTRASENA,
    "database": MYSQL_BASE_DATOS,
    "charset": "utf8mb4",
}

# -----------------------------------------------------------------------------
# 3) API del Sistema de Información Económica (SIE) de Banxico
#    Token gratuito: https://www.banxico.org.mx/SieAPIRest/service/v1/token
#    Si el token deja de funcionar, genere uno nuevo y péguelo aquí.
# -----------------------------------------------------------------------------
BANXICO_TOKEN = "2858289d564a6ea4a6f234cb44e55224aadfd315f059ff5750ed3617a1914198"
BANXICO_URL = "https://www.banxico.org.mx/SieAPIRest/service/v1/series"

# El análisis empieza en diciembre de 2012 (inicio del sexenio de Peña Nieto).
# Se descarga desde un año antes para poder calcular la inflación anual de
# diciembre de 2012 (la inflación anual compara contra el mismo mes del año anterior).
FECHA_INICIO = "2011-12-01"
FECHA_INICIO_ANALISIS = "2012-12-01"

# Series de Banxico que usa el proyecto.
#   tipo_variacion = 'porcentual': su cambio se mide en porcentaje,
#                    (valor / valor_anterior - 1) * 100
#   Las series diarias (tipo de cambio) se resumen con el promedio del mes.
INDICADORES_BANXICO = {
    "SP1": {
        "nombre": "Índice Nacional de Precios al Consumidor (INPC general)",
        "unidad": "Índice (base 2Q jul 2018 = 100)",
        "tipo_variacion": "porcentual",
        "frecuencia_origen": "Mensual",
    },
    "SL11298": {
        "nombre": "Salario mínimo general",
        "unidad": "Pesos por día",
        "tipo_variacion": "porcentual",
        "frecuencia_origen": "Mensual",
    },
    "SF43718": {
        "nombre": "Tipo de cambio FIX",
        "unidad": "Pesos por dólar",
        "tipo_variacion": "porcentual",
        "frecuencia_origen": "Diaria",
    },
}

# -----------------------------------------------------------------------------
# 4) Sexenios (se guardan en la tabla cat_sexenios)
#    (nombre corto, presidente, fecha de inicio, fecha de fin)
# -----------------------------------------------------------------------------
SEXENIOS = [
    ("Peña Nieto", "Enrique Peña Nieto", "2012-12-01", "2018-11-30"),
    ("López Obrador", "Andrés Manuel López Obrador", "2018-12-01", "2024-09-30"),
    ("Sheinbaum", "Claudia Sheinbaum Pardo", "2024-10-01", "2030-09-30"),
]

# Fuente de datos (se guarda en la tabla cat_fuentes)
FUENTES = {
    "BANXICO": {
        "nombre": "Banco de México - Sistema de Información Económica (SIE)",
        "url": "https://www.banxico.org.mx/SieAPIRest/service/v1/",
    },
}