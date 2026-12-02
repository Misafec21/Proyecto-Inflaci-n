# Inflacion_Mexico

Análisis de la **inflación**, el **salario mínimo** y el **tipo de cambio** en México durante los últimos tres sexenios (Peña Nieto, López Obrador y Sheinbaum), con un proceso ETL en Python, una base de datos MySQL normalizada (3FN) y tres dashboards en Streamlit.

> Proyecto Final · Programación para la extracción de datos · UABC · Facultad de Contaduría y Administración · **Grupo 952**

## Integrantes

- Soberanis Arteaga Jesús Antonio
- Misael Alejandro Felix Camacho
- Leonel Antonio Mendoza Gonzalez

## Problema y preguntas

Los datos oficiales sobre precios, salario mínimo y tipo de cambio existen, pero están repartidos en series técnicas de Banxico que pocas personas consultan. Este proyecto los reúne en una base de datos y los presenta por sexenio para responder:

1. **¿En qué sexenio subieron más los precios?** Inflación general anual.
2. **¿El salario mínimo le ganó a la inflación?** Salario mínimo nominal contra salario real.
3. **¿Cómo nos pega el dólar?** Tipo de cambio contra inflación.

## Fuente de datos

API del Sistema de Información Económica (SIE) de Banxico, consultada con `requests`: https://www.banxico.org.mx/SieAPIRest/service/v1/

| Serie | Dato | Frecuencia |
|---|---|---|
| SP1 | Índice Nacional de Precios al Consumidor (INPC general) | Mensual |
| SL11298 | Salario mínimo general (pesos por día) | Mensual |
| SF43718 | Tipo de cambio FIX (pesos por dólar) | Diaria |

Periodo: diciembre de 2012 a la fecha (se descarga desde diciembre de 2011 para calcular variaciones anuales).

## Archivos

| Archivo | Paso | Qué hace |
|---|---|---|
| `config.py` | - | Usuario y contraseña de MySQL, token de Banxico, series, sexenios y rutas |
| `extraccion.py` | 1 | Descarga las 3 series de la API de Banxico a `datos/crudos` |
| `limpieza.py` | 2 | Limpia, deja un dato por mes, calcula variaciones y guarda en `datos/limpios` |
| `esquema_bd.sql` | 3 | Estructura de la base: 5 tablas en 3FN y 3 vistas |
| `creacion_bd.py` | 3 | Crea la base de datos ejecutando `esquema_bd.sql` |
| `inyeccion.py` | 4 | Inyecta los datos a MySQL y genera `economia_sexenios_mx.sql` |
| `economia_sexenios_mx.sql` | - | Base completa: estructura + todos los datos como INSERTs |
| `dashboard.py` | 5 | Aplicación Streamlit con los 3 dashboards |

## Base de datos `economia_sexenios_mx` (3FN)

| Tabla | Tipo | Contenido |
|---|---|---|
| `cat_fuentes` | Catálogo | Fuente de los datos (Banxico) |
| `cat_sexenios` | Catálogo | Presidente, fecha de inicio y de fin de cada sexenio |
| `cat_periodos` | Catálogo | Un registro por mes (año, mes) y el sexenio al que pertenece |
| `cat_indicadores` | Catálogo | Series: clave, nombre, unidad, frecuencia y fuente |
| `mediciones_economicas` | Hechos | Valor mensual de cada indicador con su variación mensual y anual (%) |

Vistas: `vw_inflacion_sexenio` (dashboard 1), `vw_salario_real` (dashboard 2) y `vw_dolar_vs_inflacion` (dashboard 3).

## Librerías

| Librería | Para qué se usa |
|---|---|
| `requests` | Consultar la API de Banxico (extracción) |
| `pandas` | Limpieza y transformación de los datos |
| `mysql-connector-python` | Conexión, creación e inyección de datos en MySQL |
| `streamlit` | Dashboards |

También se usan módulos que ya vienen con Python (`time`, `datetime`, `pathlib`, `decimal`); no se instalan.

## Cómo correrlo

### Requisitos

- Python 3.10 o superior (en Windows, al instalarlo marcar **"Add python.exe to PATH"**)
- MySQL 8 o superior encendido (y, si se desea, MySQL Workbench). También funciona con MariaDB (XAMPP).

### 1. Instalar las librerías (en un entorno virtual)

Desde la carpeta del proyecto:

**Windows** (cmd o PowerShell)
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**Mac / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Poner el usuario y la contraseña de MySQL

Abrir `config.py` y cambiar solo estas dos líneas:
```python
MYSQL_USUARIO = "root"
MYSQL_CONTRASENA = "tu_contrasena"
```

### 3. Cargar la base de datos (elegir una opción)

**Opción A · Revisión rápida, sin internet:** importar la base ya exportada con todos los datos.
- En MySQL Workbench: *File → Open SQL Script…* → `economia_sexenios_mx.sql` → ejecutar (⚡).
- O desde la terminal (Mac, o **cmd** en Windows; en PowerShell no funciona el `<`): `mysql -u root -p < economia_sexenios_mx.sql`

**Opción B · Correr el ETL completo** (descarga datos actuales de Banxico), en este orden:
```bash
python extraccion.py      # Paso 1: extracción de la API de Banxico
python limpieza.py        # Paso 2: limpieza y transformación
python creacion_bd.py     # Paso 3: crea la base, tablas y vistas (o ejecutar esquema_bd.sql en Workbench)
python inyeccion.py       # Paso 4: inyecta los datos y regenera economia_sexenios_mx.sql
```

### 4. Abrir los dashboards

```bash
streamlit run dashboard.py
```
Se abre en el navegador en http://localhost:8501. Si la primera vez Streamlit pide un correo en la terminal, basta con presionar Enter. En Windows, si el firewall pregunta, elegir *Permitir acceso*.

Para detener los dashboards: `Ctrl + C` en la terminal.

## Solución de problemas

| Mensaje | Solución |
|---|---|
| `Access denied for user 'root'` | Revisar `MYSQL_USUARIO` y `MYSQL_CONTRASENA` en `config.py` |
| `Authentication plugin 'caching_sha2_password' is not supported` | Está instalado el paquete viejo `mysql-connector`. Ejecutar `pip uninstall -y mysql-connector mysql-connector-python` y luego `pip install mysql-connector-python` |
| `Can't connect to MySQL server` | Encender el servidor de MySQL |
| `No module named ...` | Activar el entorno virtual y correr `pip install -r requirements.txt` |
| `Banxico rechazó el token` | Generar un token gratis en https://www.banxico.org.mx/SieAPIRest/service/v1/token y pegarlo en `BANXICO_TOKEN` de `config.py` |
| `streamlit: command not found` / `streamlit no se reconoce` | Usar `python -m streamlit run dashboard.py` |
| Windows: `'python' no se reconoce como un comando` | Usar `py` en lugar de `python` (por ejemplo `py -m venv .venv`), o reinstalar Python marcando *Add python.exe to PATH* |
| Windows PowerShell: `la ejecución de scripts está deshabilitada en este sistema` al activar el entorno | Ejecutar una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y volver a activar, o usar **cmd** en lugar de PowerShell |
| Mac: `python: command not found` | Usar `python3` en lugar de `python` |

## Notas

- Inflación anual = variación del INPC contra el mismo mes del año anterior.
- El tipo de cambio es diario; se usa el promedio de cada mes.
- Salario real = salario mínimo / INPC × 100, es decir, en pesos con el poder de compra de julio de 2018 (base del INPC).
- Sexenios: Peña Nieto (dic 2012 – nov 2018), López Obrador (dic 2018 – sep 2024), Sheinbaum (oct 2024 – en curso).
- Si el token de Banxico deja de funcionar, se saca uno gratis en https://www.banxico.org.mx/SieAPIRest/service/v1/token y se pega en `config.py`.
