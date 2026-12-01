# PROYECTO FINAL PROGRAMACION COMPUTACIONAL III

![Logo Red Dominical](/static/img/1-removebg-preview.png)

# Red Dominical

## Descripción del proyecto
Sistema web desarrollado en Python con **Flask** y **SQLite** (con vistas en HTML, CSS y JavaScript) para administrar la asistencia, miembros, miembros nuevos, músicos e inasistencias de la iglesia, reemplazando el control manual en cuadernos o papel. Incluye indicadores visuales de actividad y roles/privilegios (como Pastor, Músicos, Diaconisas y Maestros), exportación de datos y acceso desde otros dispositivos dentro de la red local.

# Planteamiento del problema
- Los encargados de asistencia en la iglesia actualmente anotan la asistencia de actividades de trabajo o cultos de cada miembro en un cuaderno o una página de papel. Muchas veces se han sufrido incidentes donde las páginas se rompen, se mojan o simplemente se pierden, lo cual resulta muy difícil llevar un seguimiento de asistencia o inscripción de trabajos de cada uno de los miembros.

Como solución se ha propuesto crear un sistema web de asistencia donde se almacenen miembros nuevos, miembros en general y un apartado de inasistencias. Al detectarse que un miembro faltó más de 3 veces, su nombre aparecerá en rojo o será enviado a un apartado de inasistencias, al igual que los niños de la iglesia.

# INTEGRANTES

- Jonatan David Cabrera Hernandez SMSS037035
- Rosbery Idalia Barahona Cruz SMSS035125

## Librerías y versiones
*(Verifica o pega aquí el contenido exacto de tu `requirements.txt`)*
- `Flask==3.1.0`
- `Werkzeug==3.1.3`
- `Jinja2==3.1.4`

## Pasos para la instalación del proyecto
1. **Clonar o descargar el repositorio** en la computadora y abrir la carpeta del proyecto (`Dominical-red`).
2. **Crear y activar un entorno virtual**:
   ```bash
   python -m venv venv
   venv\Scripts\activate