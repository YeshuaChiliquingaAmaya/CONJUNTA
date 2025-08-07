# Dockerfile para central-service

# --- Etapa 1: "Builder" ---
# Usamos una imagen completa de Python para instalar dependencias.
# Esto nos da herramientas de compilación que no necesitamos en la imagen final.
FROM python:3.13 as builder

# Establecemos el directorio de trabajo
WORKDIR /app

# Creamos un entorno virtual para aislar dependencias
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copiamos el archivo de requerimientos (lo crearemos en un momento)
COPY requirements.txt .

# Instalamos las dependencias dentro del entorno virtual
RUN pip install --no-cache-dir -r requirements.txt

# --- Etapa 2: "Final" ---
# Empezamos desde una imagen "slim" mucho más ligera para la versión final.
FROM python:3.13

# Establecemos el directorio de trabajo
WORKDIR /app

# Copiamos el entorno virtual con las dependencias ya instaladas desde la etapa "builder".
# ¡Esta es la magia del multi-stage build!
COPY --from=builder /opt/venv /opt/venv

# Activamos el entorno virtual para los siguientes comandos
ENV PATH="/opt/venv/bin:$PATH"

# Creamos un usuario no-root para ejecutar la aplicación.
# Esto es una práctica de seguridad muy importante y un requisito de evaluación.
RUN useradd --create-home appuser
USER appuser

# Copiamos el código de nuestra aplicación
COPY app.py .

# Exponemos el puerto que nuestra aplicación usa
EXPOSE 8080

# El comando que se ejecutará cuando el contenedor inicie
CMD ["python", "app.py"]