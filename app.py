from datetime import date, datetime
import os
import sqlite3
from flask import Flask, redirect, render_template, request, url_for

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "db.sqlite3")


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_tables_if_needed(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS asistencia (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        fecha TEXT NOT NULL,
        sesion TEXT DEFAULT ''
    )
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS miembros (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        edad INTEGER,
        area TEXT DEFAULT 'Miembro activo',
        es_musico INTEGER DEFAULT 0,
        es_nuevo INTEGER DEFAULT 0,
        instrumento TEXT DEFAULT '—',
        faltas INTEGER DEFAULT 0,
        asistencias INTEGER DEFAULT 0,
        ultima_falta TEXT DEFAULT 'Sin registro',
        fecha_ingreso TEXT DEFAULT ''
    )
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS musicos (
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
    conn.execute("""
    CREATE TABLE IF NOT EXISTS faltas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        rol TEXT DEFAULT 'Miembro',
        categoria TEXT DEFAULT 'Miembro',
        fecha TEXT NOT NULL,
        motivo TEXT DEFAULT 'No especificado'
    )
    """)

    # Migraciones seguras si db.sqlite3 ya existía
    cols_miembros = [c["name"] for c in conn.execute("PRAGMA table_info(miembros)").fetchall()]
    if "es_nuevo" not in cols_miembros:
        conn.execute("ALTER TABLE miembros ADD COLUMN es_nuevo INTEGER DEFAULT 0")
    if "fecha_ingreso" not in cols_miembros:
        conn.execute("ALTER TABLE miembros ADD COLUMN fecha_ingreso TEXT DEFAULT ''")

    cols_asistencia = [c["name"] for c in conn.execute("PRAGMA table_info(asistencia)").fetchall()]
    if "sesion" not in cols_asistencia:
        conn.execute("ALTER TABLE asistencia ADD COLUMN sesion TEXT DEFAULT ''")

    conn.commit()


def supera_un_ano(fecha_str):
    if not fecha_str:
        return False
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(fecha_str.strip(), fmt).date()
            dias = (date.today() - dt).days
            return dias >= 365
        except ValueError:
            continue
    return False


@app.route("/")
@app.route("/index.html")
def index():
    conn = get_db_connection()
    init_tables_if_needed(conn)
    asistencias = conn.execute(
        "SELECT id, nombre, fecha, sesion FROM asistencia ORDER BY id DESC"
    ).fetchall()
    miembros = conn.execute(
        """
        SELECT id, nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta, fecha_ingreso
        FROM miembros
        ORDER BY id DESC
        """
    ).fetchall()
    conn.close()

    return render_template(
        "index.html",
        asistencias=asistencias,
        miembros=miembros,
        fecha_actual=date.today().strftime("%d/%m/%Y"),
    )


@app.route("/Asistencia.html")
def asistencia():
    conn = get_db_connection()
    init_tables_if_needed(conn)

    filas = conn.execute(
        "SELECT id, nombre, fecha, sesion FROM asistencia ORDER BY id DESC"
    ).fetchall()
    candidatos = conn.execute(
        """
        SELECT nombre, area, instrumento
        FROM miembros
        ORDER BY nombre ASC
        """
    ).fetchall()
    conn.close()

    agrupadas = {}
    for f in filas:
        clave_sesion = f["sesion"] if f["sesion"] else f"fecha-{f['fecha']}"
        if clave_sesion not in agrupadas:
            agrupadas[clave_sesion] = {
                "fecha": f["fecha"],
                "sesion": clave_sesion,
                "personas": [],
            }
        agrupadas[clave_sesion]["personas"].append({
            "id": f["id"],
            "nombre": f["nombre"],
        })

    tarjetas_asistencia = list(agrupadas.values())

    return render_template(
        "Asistencia.html",
        tarjetas_asistencia=tarjetas_asistencia,
        candidatos=candidatos,
        fecha_actual=date.today().strftime("%d/%m/%Y"),
    )


@app.route("/tomar-asistencia", methods=["POST"])
def tomar_asistencia():
    seleccionados = request.form.getlist("nombres")
    extra = (request.form.get("nombre_extra") or "").strip()
    fecha_tarjeta = (request.form.get("fecha_tarjeta") or "").strip()
    hoy = date.today().strftime("%d/%m/%Y")
    fecha_final = fecha_tarjeta if fecha_tarjeta else hoy

    asistieron = [n.strip() for n in seleccionados if n.strip()]
    if extra:
        asistieron.append(extra)

    if asistieron:
        sesion_id = f"{fecha_final} #{datetime.now().strftime('%H%M%S%f')}"
        conn = get_db_connection()
        init_tables_if_needed(conn)

        todos_miembros = conn.execute(
            "SELECT nombre, es_musico, area, instrumento FROM miembros"
        ).fetchall()
        todos_musicos = conn.execute(
            "SELECT nombre, instrumento FROM musicos"
        ).fetchall()

        mapa_personas = {}
        for m in todos_miembros:
            clave = m["nombre"].strip().lower()
            mapa_personas[clave] = {
                "nombre": m["nombre"],
                "es_musico": bool(m["es_musico"]),
                "rol": f"Músico ({m['instrumento']})" if m["es_musico"] else (m["area"] or "Miembro"),
                "categoria": "Músico" if m["es_musico"] else "Miembro",
            }
        for mu in todos_musicos:
            clave = mu["nombre"].strip().lower()
            if clave not in mapa_personas:
                mapa_personas[clave] = {
                    "nombre": mu["nombre"],
                    "es_musico": True,
                    "rol": f"Músico ({mu['instrumento'] or 'General'})",
                    "categoria": "Músico",
                }

        set_asistieron = {n.strip().lower() for n in asistieron}

        for nombre in asistieron:
            conn.execute(
                "INSERT INTO asistencia (nombre, fecha, sesion) VALUES (?, ?, ?)",
                (nombre, fecha_final, sesion_id),
            )
            conn.execute(
                "UPDATE miembros SET asistencias = COALESCE(asistencias, 0) + 1 WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
                (nombre,),
            )
            conn.execute(
                "UPDATE musicos SET asistencias = COALESCE(asistencias, 0) + 1 WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
                (nombre,),
            )

        for clave, info in mapa_personas.items():
            if clave not in set_asistieron:
                nombre_real = info["nombre"]
                conn.execute(
                    """
                    UPDATE miembros
                    SET faltas = COALESCE(faltas, 0) + 1,
                        ultima_falta = ?
                    WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))
                    """,
                    (fecha_final, nombre_real),
                )
                conn.execute(
                    """
                    UPDATE musicos
                    SET faltas = COALESCE(faltas, 0) + 1,
                        ultima_falta = ?
                    WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))
                    """,
                    (fecha_final, nombre_real),
                )
                conn.execute(
                    """
                    INSERT INTO faltas (nombre, rol, categoria, fecha, motivo)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        nombre_real,
                        info["rol"],
                        info["categoria"],
                        fecha_final,
                        f"Inasistencia registrada ({fecha_final})",
                    ),
                )

        conn.commit()
        conn.close()

    return redirect(url_for("asistencia"))


@app.route("/eliminar-tarjeta-asistencia", methods=["POST"])
def eliminar_tarjeta_asistencia():
    sesion = (request.form.get("sesion") or "").strip()
    fecha = (request.form.get("fecha") or "").strip()

    conn = get_db_connection()
    init_tables_if_needed(conn)

    if sesion and not sesion.startswith("fecha-"):
        conn.execute("DELETE FROM asistencia WHERE sesion = ?", (sesion,))
    elif fecha:
        conn.execute("DELETE FROM asistencia WHERE fecha = ?", (fecha,))

    conn.commit()
    conn.close()

    return redirect(url_for("asistencia"))


@app.route("/Miembros.html")
def miembros():
    conn = get_db_connection()
    init_tables_if_needed(conn)
    lista_miembros = conn.execute(
        """
        SELECT id, nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta, fecha_ingreso
        FROM miembros
        ORDER BY id DESC
        """
    ).fetchall()
    conn.close()

    return render_template(
        "Miembros.html",
        miembros=lista_miembros,
        fecha_actual=date.today().strftime("%d/%m/%Y"),
    )


@app.route("/Miembros-Nuevos.html")
def miembros_nuevos():
    conn = get_db_connection()
    init_tables_if_needed(conn)
    lista_nuevos = conn.execute(
        """
        SELECT id, nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta, fecha_ingreso
        FROM miembros
        WHERE es_nuevo = 1
        ORDER BY id DESC
        """
    ).fetchall()
    conn.close()

    return render_template(
        "Miembros-Nuevos.html",
        miembros_nuevos=lista_nuevos,
        fecha_actual=date.today().strftime("%d/%m/%Y"),
    )


@app.route("/Musicos.html")
def musicos():
    conn = get_db_connection()
    init_tables_if_needed(conn)

    miembros_musicos = conn.execute("SELECT * FROM miembros WHERE es_musico = 1").fetchall()
    for mm in miembros_musicos:
        ya_esta = conn.execute(
            "SELECT id FROM musicos WHERE miembro_id = ? OR LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
            (mm["id"], mm["nombre"]),
        ).fetchone()
        if not ya_esta:
            conn.execute(
                """
                INSERT INTO musicos (miembro_id, nombre, edad, instrumento, faltas, asistencias, ultima_falta)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mm["id"],
                    mm["nombre"],
                    mm["edad"],
                    mm["instrumento"] or "Voz / General",
                    mm["faltas"],
                    mm["asistencias"],
                    mm["ultima_falta"],
                ),
            )
    conn.commit()

    lista_musicos = conn.execute(
        """
        SELECT id, miembro_id, nombre, edad, instrumento, faltas, asistencias, ultima_falta
        FROM musicos
        ORDER BY id DESC
        """
    ).fetchall()

    candidatos_miembros = conn.execute(
        """
        SELECT id, nombre, area, instrumento, es_musico
        FROM miembros
        ORDER BY nombre ASC
        """
    ).fetchall()
    conn.close()

    return render_template(
        "Musicos.html",
        musicos=lista_musicos,
        candidatos_miembros=candidatos_miembros,
        fecha_actual=date.today().strftime("%d/%m/%Y"),
    )


@app.route("/Faltas.html")
def faltas():
    conn = get_db_connection()
    init_tables_if_needed(conn)

    personas_faltas = conn.execute(
        """
        SELECT
            id,
            nombre,
            edad,
            instrumento,
            'Músico' AS categoria,
            faltas,
            asistencias,
            ultima_falta
        FROM musicos
        WHERE faltas > 0

        UNION ALL

        SELECT
            id,
            nombre,
            edad,
            area AS instrumento,
            'Miembro' AS categoria,
            faltas,
            asistencias,
            ultima_falta
        FROM miembros
        WHERE faltas > 0 AND es_musico = 0

        ORDER BY faltas DESC, nombre ASC
        """
    ).fetchall()

    todos_candidatos = conn.execute(
        "SELECT nombre, faltas FROM miembros ORDER BY nombre ASC"
    ).fetchall()
    conn.close()

    return render_template(
        "Faltas.html",
        personas_faltas=personas_faltas,
        todos_candidatos=todos_candidatos,
        fecha_actual=date.today().strftime("%d/%m/%Y"),
    )


@app.route("/agregar-registro", methods=["POST"])
def agregar_registro():
    origen = (request.form.get("origen") or "miembros").strip()
    if origen == "musicos":
        lista_nombres = [n.strip() for n in request.form.getlist("nombres_miembro") if n.strip()]
        if not lista_nombres:
            uno = (request.form.get("nombre_miembro") or request.form.get("nombre") or "").strip()
            if uno:
                lista_nombres = [uno]
    else:
        uno = (request.form.get("nombre") or "").strip()
        lista_nombres = [uno] if uno else []

    edad_raw = (request.form.get("edad") or "").strip()
    edad = int(edad_raw) if edad_raw.isdigit() else None
    area = (request.form.get("area") or "Miembro activo").strip()
    instrumento = (request.form.get("instrumento") or "—").strip()
    es_musico = 1 if (origen == "musicos" or request.form.get("es_musico") == "1") else 0
    es_nuevo = 0 if (origen == "musicos" or es_musico == 1) else 1
    faltas_num = max(0, int(request.form.get("faltas") or 0))
    motivo = (request.form.get("motivo") or "Falta registrada").strip()
    hoy = date.today().strftime("%d/%m/%Y")

    conn = get_db_connection()
    init_tables_if_needed(conn)

    if origen == "faltas":
        nombre_falta = (request.form.get("nombre_falta") or (lista_nombres[0] if lista_nombres else "")).strip()
        incremento = max(1, int(request.form.get("incremento_faltas") or 1))
        if nombre_falta:
            conn.execute(
                """
                UPDATE miembros
                SET faltas = COALESCE(faltas, 0) + ?,
                    ultima_falta = ?
                WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))
                """,
                (incremento, hoy, nombre_falta),
            )
            conn.execute(
                """
                UPDATE musicos
                SET faltas = COALESCE(faltas, 0) + ?,
                    ultima_falta = ?
                WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))
                """,
                (incremento, hoy, nombre_falta),
            )
            conn.execute(
                "INSERT INTO faltas (nombre, rol, categoria, fecha, motivo) VALUES (?, ?, ?, ?, ?)",
                (nombre_falta, "Control", "Falta", hoy, motivo),
            )
        conn.commit()
        conn.close()
        return redirect(url_for("faltas"))

    for nombre in lista_nombres:
        ultima_falta = hoy if faltas_num > 0 else "Sin registro"
        inst_final = (
            instrumento
            if (es_musico == 1 and instrumento and instrumento != "—")
            else ("Voz / General" if es_musico == 1 else "—")
        )

        existente = conn.execute(
            """
            SELECT id, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta, fecha_ingreso
            FROM miembros
            WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))
            """,
            (nombre,),
        ).fetchone()

        if existente:
            miembro_id = existente["id"]
            nueva_edad = edad if edad is not None else existente["edad"]
            nueva_area = area if (area and area != "Miembro activo") else existente["area"]
            nuevo_es_musico = 1 if es_musico == 1 else existente["es_musico"]
            nuevo_inst = inst_final if es_musico == 1 else (existente["instrumento"] or "—")
            nuevo_es_nuevo = 0 if origen == "musicos" else existente["es_nuevo"]
            fecha_ing_final = existente["fecha_ingreso"] or hoy

            conn.execute(
                """
                UPDATE miembros
                SET edad = ?,
                    area = ?,
                    es_musico = ?,
                    es_nuevo = ?,
                    instrumento = ?,
                    fecha_ingreso = ?
                WHERE id = ?
                """,
                (nueva_edad, nueva_area, nuevo_es_musico, nuevo_es_nuevo, nuevo_inst, fecha_ing_final, miembro_id),
            )

            if nuevo_es_musico == 1:
                musico_existente = conn.execute(
                    "SELECT id FROM musicos WHERE miembro_id = ? OR LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
                    (miembro_id, nombre),
                ).fetchone()
                if musico_existente:
                    conn.execute(
                        """
                        UPDATE musicos
                        SET miembro_id = ?,
                            edad = ?,
                            instrumento = ?
                        WHERE id = ?
                        """,
                        (miembro_id, nueva_edad, nuevo_inst, musico_existente["id"]),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO musicos (miembro_id, nombre, edad, instrumento, faltas, asistencias, ultima_falta)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            miembro_id,
                            nombre,
                            nueva_edad,
                            nuevo_inst,
                            existente["faltas"] or 0,
                            existente["asistencias"] or 0,
                            existente["ultima_falta"] or "Sin registro",
                        ),
                    )
        else:
            cur = conn.execute(
                """
                INSERT INTO miembros (nombre, edad, area, es_musico, es_nuevo, instrumento, faltas, asistencias, ultima_falta, fecha_ingreso)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (nombre, edad, area or "Miembro activo", es_musico, es_nuevo, inst_final, faltas_num, ultima_falta, hoy),
            )
            miembro_id = cur.lastrowid

            if es_musico == 1:
                conn.execute(
                    """
                    INSERT INTO musicos (miembro_id, nombre, edad, instrumento, faltas, asistencias, ultima_falta)
                    VALUES (?, ?, ?, ?, ?, 0, ?)
                    """,
                    (miembro_id, nombre, edad, inst_final, faltas_num, ultima_falta),
                )

    conn.commit()
    conn.close()

    if origen == "musicos":
        return redirect(url_for("musicos"))
    if origen == "miembros_nuevos":
        return redirect(url_for("miembros_nuevos"))
    return redirect(url_for("miembros"))


@app.route("/editar-registro", methods=["POST"])
def editar_registro():
    origen = (request.form.get("origen") or "miembros").strip()
    nombre_original = (request.form.get("nombre_original") or "").strip()
    nuevo_nombre = (request.form.get("nombre") or nombre_original).strip()
    edad_raw = (request.form.get("edad") or "").strip()
    edad = int(edad_raw) if edad_raw.isdigit() else None
    area_rol = (request.form.get("area_rol") or "").strip()
    rol_o_area = (request.form.get("rol_o_area") or "").strip()
    fecha_ingreso = (request.form.get("fecha_ingreso") or "").strip()
    mas_de_un_ano = request.form.get("mas_de_un_ano") == "1"
    faltas_num = max(0, int(request.form.get("faltas") or 0))
    asistencias_num = max(0, int(request.form.get("asistencias") or 0))
    ultima_falta = (request.form.get("ultima_falta") or "").strip()

    if faltas_num > 0 and (not ultima_falta or ultima_falta == "Sin registro"):
        ultima_falta = date.today().strftime("%d/%m/%Y")
    elif faltas_num == 0 and not ultima_falta:
        ultima_falta = "Sin registro"

    if nombre_original:
        conn = get_db_connection()
        init_tables_if_needed(conn)

        actual = conn.execute(
            "SELECT id, area, es_musico, es_nuevo, instrumento, fecha_ingreso FROM miembros WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
            (nombre_original,),
        ).fetchone()

        area_final = area_rol if area_rol else (rol_o_area if (actual and not actual["es_musico"] and rol_o_area) else "")
        inst_final = rol_o_area if (actual and actual["es_musico"] and rol_o_area) else (
            "Voz / General" if area_final.lower() in ("musicos", "músicos") else ""
        )
        es_musico_final = 1 if (
            (actual and actual["es_musico"])
            or area_final.lower() in ("musicos", "músicos")
        ) else 0

        fecha_ing_final = fecha_ingreso if fecha_ingreso else (actual["fecha_ingreso"] if actual else "")
        es_nuevo_final = 0 if (mas_de_un_ano or supera_un_ano(fecha_ing_final)) else (actual["es_nuevo"] if actual else 0)

        conn.execute(
            """
            UPDATE miembros
            SET nombre = ?,
                edad = COALESCE(?, edad),
                area = CASE WHEN ? != '' THEN ? ELSE area END,
                es_musico = ?,
                es_nuevo = ?,
                instrumento = CASE WHEN ? != '' THEN ? ELSE instrumento END,
                fecha_ingreso = CASE WHEN ? != '' THEN ? ELSE fecha_ingreso END,
                faltas = ?,
                asistencias = ?,
                ultima_falta = ?
            WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))
            """,
            (
                nuevo_nombre,
                edad,
                area_final,
                area_final,
                es_musico_final,
                es_nuevo_final,
                inst_final,
                inst_final,
                fecha_ing_final,
                fecha_ing_final,
                faltas_num,
                asistencias_num,
                ultima_falta,
                nombre_original,
            ),
        )

        if es_musico_final == 1:
            musico_row = conn.execute(
                "SELECT id FROM musicos WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
                (nombre_original,),
            ).fetchone()
            inst_musico = inst_final or (actual["instrumento"] if actual and actual["instrumento"] != "—" else "Voz / General")
            if musico_row:
                conn.execute(
                    """
                    UPDATE musicos
                    SET nombre = ?,
                        edad = COALESCE(?, edad),
                        instrumento = ?,
                        faltas = ?,
                        asistencias = ?,
                        ultima_falta = ?
                    WHERE id = ?
                    """,
                    (nuevo_nombre, edad, inst_musico, faltas_num, asistencias_num, ultima_falta, musico_row["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO musicos (miembro_id, nombre, edad, instrumento, faltas, asistencias, ultima_falta)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        actual["id"] if actual else None,
                        nuevo_nombre,
                        edad,
                        inst_musico,
                        faltas_num,
                        asistencias_num,
                        ultima_falta,
                    ),
                )

        conn.execute(
            "UPDATE faltas SET nombre = ? WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
            (nuevo_nombre, nombre_original),
        )
        conn.execute(
            "UPDATE asistencia SET nombre = ? WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
            (nuevo_nombre, nombre_original),
        )

        conn.commit()
        conn.close()

    if origen == "musicos":
        return redirect(url_for("musicos"))
    if origen == "faltas":
        return redirect(url_for("faltas"))
    return redirect(url_for("miembros"))


@app.route("/eliminar-registro", methods=["POST"])
def eliminar_registro():
    origen = (request.form.get("origen") or "miembros").strip()
    nombre = (request.form.get("nombre") or "").strip()

    if nombre:
        conn = get_db_connection()
        init_tables_if_needed(conn)

        if origen == "faltas":
            conn.execute(
                "UPDATE miembros SET faltas = 0, ultima_falta = 'Sin registro' WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
                (nombre,),
            )
            conn.execute(
                "UPDATE musicos SET faltas = 0, ultima_falta = 'Sin registro' WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
                (nombre,),
            )
            conn.execute("DELETE FROM faltas WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))", (nombre,))
        elif origen == "musicos":
            conn.execute("DELETE FROM musicos WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))", (nombre,))
            conn.execute(
                "UPDATE miembros SET es_musico = 0, instrumento = '—' WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))",
                (nombre,),
            )
        else:
            conn.execute("DELETE FROM musicos WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))", (nombre,))
            conn.execute("DELETE FROM miembros WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))", (nombre,))
            conn.execute("DELETE FROM faltas WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(?))", (nombre,))

        conn.commit()
        conn.close()

    if origen == "musicos":
        return redirect(url_for("musicos"))
    if origen == "faltas":
        return redirect(url_for("faltas"))
    if origen == "miembros_nuevos":
        return redirect(url_for("miembros_nuevos"))
    return redirect(url_for("miembros"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)