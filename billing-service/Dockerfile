# Dockerfile para billing-service

# Etapa 1: "Builder"
FROM python:3.13 as builder
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Etapa 2: "Final"
FROM python:3.13
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN useradd --create-home appuser
USER appuser
COPY worker.py .

# El comando para ejecutar el worker
CMD ["python", "worker.py"]