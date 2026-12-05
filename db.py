"""Utilidades compartidas de conexión a MySQL.

Las credenciales se leen solo de variables de entorno (definidas en `.env`
y pasadas por compose.yaml); no hay contraseñas escritas en el código.
"""
import os
from pathlib import Path

import mysql.connector


def conectar():
    password = os.environ.get("DB_PASSWORD")
    if not password:
        raise RuntimeError("Falta la variable de entorno DB_PASSWORD (revisa tu archivo .env).")
    return mysql.connector.connect(
        host=os.environ.get("DB_HOST", "mysql"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_USER", "dash_user"),
        password=password,
        database=os.environ.get("DB_NAME", "agricultura"),
    )


def asegurar_esquema():
    """Crea las tablas de MLOps si no existen.

    MySQL solo ejecuta los scripts de /docker-entrypoint-initdb.d cuando el
    volumen está vacío. Esta función permite actualizar una instalación que ya
    tenía datos sin tener que borrar el volumen.
    """
    sql = (Path(__file__).parent / "mysql" / "02-mlops.sql").read_text(encoding="utf-8")
    sentencias = [s.strip() for s in sql.split(";") if s.strip() and not s.strip().upper().startswith("USE")]
    conexion = conectar()
    with conexion.cursor() as cursor:
        for sentencia in sentencias:
            cursor.execute(sentencia)
    conexion.commit()
    conexion.close()
