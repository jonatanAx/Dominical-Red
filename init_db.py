import sqlite3
from datetime import date

conn = sqlite3.connect("db.sqlite3")
cursor = conn.cursor()

# Reiniciar tablas para dejar datos limpios y consistentes
cursor.execute("DROP TABLE IF EXISTS asistencia")
cursor.execute("DROP TABLE IF EXISTS miembros")
cursor.execute("DROP TABLE IF EXISTS musicos")
cursor.execute("DROP TABLE IF EXISTS faltas")

# 1. Tabla de Asistencia (con ID interno privado)
cursor.execute("""
CREATE TABLE asistencia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    fecha TEXT NOT NULL
)
""")

# 2. Tabla de Miembros (incluye a los músicos como miembros con privilegio/instrumento y marca miembros nuevos)
cursor.execute("""
CREATE TABLE miembros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    edad INTEGER,
    area TEXT DEFAULT 'Miembro activo',
    es_musico INTEGER DEFAULT 0,
    es_nuevo INTEGER DEFAULT 0,
    instrumento TEXT DEFAULT '—',
    faltas INTEGER DEFAULT 0,
    asistencias INTEGER DEFAULT 0,
    ultima_falta TEXT DEFAULT 'Sin registro'
)
""")

# 3. Tabla de Músicos (vinculada/sincronizada con los miembros que tienen privilegio musical)
cursor.execute("""
CREATE TABLE musicos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    miembro_id INTEGER,
    nombre TEXT NOT NULL,
    edad INTEGER,
    instrumento TEXT NOT NULL,
    faltas INTEGER DEFAULT 0,
    asistencias INTEGER DEFAULT 0,
    ultima_falta TEXT DEFAULT 'Sin registro'
)
""")

# 4. Tabla de Faltas
cursor.execute("""
CREATE TABLE faltas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    rol TEXT DEFAULT 'Miembro',
    categoria TEXT DEFAULT 'Miembro',
    fecha TEXT NOT NULL,
    motivo TEXT DEFAULT 'No especificado'
)
""")

hoy = date.today().strftime("%d/%m/%Y")

personas_base = [
    # (nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta)
    ("Daniel Flores", 24, "Servicio", 0, 0, "—", 0, 20, "Sin registro"),
    ("Valeria López", 20, "Medios", 0, 0, "—", 4, 15, "22/11/2026"),
    ("Carlos Méndez", 22, "Ujieres", 0, 0, "—", 1, 18, "12/10/2026"),
    ("Sofía Castro", 19, "Alabanza", 1, 0, "Piano", 4, 14, "15/11/2026"),
    ("Kevin Ortiz", 23, "Alabanza", 1, 0, "Batería", 2, 17, "25/10/2026"),
    ("Mateo Rivas", 21, "Alabanza", 1, 0, "Guitarra", 1, 19, "04/10/2026"),
]

for p in personas_base:
    nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta = p
    cursor.execute(
        """
        INSERT INTO miembros (nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta),
    )
    miembro_id = cursor.lastrowid

    if es_musico == 1:
        cursor.execute(
            """
            INSERT INTO musicos (miembro_id, nombre, edad, instrumento, faltas, asistencias, ultima_falta)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (miembro_id, nombre, edad, instrumento, faltas, asistencias, ultima_falta),
        )

    if faltas > 0:
        categoria = "Músico" if es_musico == 1 else "Miembro"
        rol = instrumento if es_musico == 1 else area
        cursor.execute(
            """
            INSERT INTO faltas (nombre, rol, categoria, fecha, motivo)
            VALUES (?, ?, ?, ?, ?)
            """,
            (nombre, rol, categoria, ultima_falta, "Falta registrada"),
        )

cursor.executemany(
    "INSERT INTO asistencia (nombre, fecha) VALUES (?, ?)",
    [
        ("Carlos Méndez", hoy),
        ("Valeria López", hoy),
        ("Daniel Flores", hoy),
    ],
)

conn.commit()
conn.close()
print("Base de datos db.sqlite3 sincronizada con éxito.")