# /central-service/app.py

import os
import psycopg2
import pika
import json
import uuid
import time
from flask import Flask, request, jsonify

# --- Configuración de la Aplicación Flask ---
app = Flask(__name__)

# --- Funciones de Conexión a Servicios ---


def get_db_connection():
    """
    Establece la conexión con la base de datos PostgreSQL.
    Reintenta la conexión 5 veces si falla, esperando 5 segundos entre intentos.
    """
    retries = 5
    while retries > 0:
        try:
            conn = psycopg2.connect(
                host=os.getenv("DB_HOST", "localhost"),
                database=os.getenv("DB_NAME", "postgres"),
                user=os.getenv("DB_USER", "postgres"),
                password=os.getenv("DB_PASSWORD", "mysecretpassword")
            )
            print("Conexión a PostgreSQL exitosa.")
            return conn
        except psycopg2.OperationalError as e:
            print(f"Error al conectar a PostgreSQL: {e}. Reintentando en 5 segundos...")
            retries -= 1
            time.sleep(5)
    
    # Si después de los reintentos no se conecta, lanzamos una excepción para que el log lo capture.
    raise Exception("No se pudo establecer conexión con la base de datos de PostgreSQL después de varios intentos.")

def get_rabbitmq_connection():
    """
    Establece la conexión con RabbitMQ.
    """
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host=os.getenv("RABBITMQ_HOST", "localhost"))
    )
    return connection

# --- Endpoints de la API REST ---

@app.route('/cosechas', methods=['POST'])
def registrar_cosecha():
    """
    Endpoint para registrar una nueva cosecha.
    Recibe un JSON, lo valida, lo inserta en PostgreSQL y publica un evento en RabbitMQ.
    """
    # 1. Obtener y validar los datos de la solicitud
    data = request.get_json()
    if not data or not all(k in data for k in ['agricultor_id', 'producto', 'toneladas']):
        return jsonify({"error": "Faltan datos requeridos (agricultor_id, producto, toneladas)"}), 400

    # Generamos un ID único para la cosecha
    cosecha_id = str(uuid.uuid4())
    
    # 2. Persistencia en PostgreSQL
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        # La tabla 'cosechas' debería tener las columnas: cosecha_id, agricultor_id, producto, toneladas, estado
        cur.execute(
            "INSERT INTO cosechas (cosecha_id, agricultor_id, producto, toneladas, estado) VALUES (%s, %s, %s, %s, %s)",
            (cosecha_id, data['agricultor_id'], data['producto'], data['toneladas'], 'REGISTRADA')
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        # Si hay un error en la BD, no continuamos y devolvemos un error 500
        return jsonify({"error": "Error al guardar en la base de datos", "detalle": str(e)}), 500

    # 3. Publicación del Evento en RabbitMQ
    try:
        connection = get_rabbitmq_connection()
        channel = connection.channel()
        
        # Declaramos el 'exchange' para asegurarnos de que existe
        channel.exchange_declare(exchange='cosechas_exchange', exchange_type='direct')
        
        # Creamos el cuerpo del mensaje según el formato del PDF [cite: 54-60, 119-130]
        mensaje = {
            "evento": "nueva_cosecha",
            "cosecha_id": cosecha_id,
            "producto": data['producto'],
            "toneladas": data['toneladas']
        }
        
        # Publicamos el mensaje en el exchange con una 'routing_key'
        channel.basic_publish(
            exchange='cosechas_exchange',
            routing_key='nueva', # Clave de enrutamiento para que RabbitMQ sepa a qué cola enviarlo
            body=json.dumps(mensaje)
        )
        connection.close()
    except Exception as e:
        # Aquí podríamos implementar una lógica para reintentar o manejar el fallo
        # Por ahora, solo informamos del error.
        print(f"Error al publicar en RabbitMQ: {e}")
        # A pesar del error en RabbitMQ, la cosecha ya se guardó, así que devolvemos un éxito parcial.
        return jsonify({"status": "Cosecha registrada, pero hubo un error al notificar a los otros servicios"}), 207

    # 4. Respuesta Exitosa
    return jsonify({"status": "Cosecha registrada exitosamente", "cosecha_id": cosecha_id}), 201

if __name__ == '__main__':
    # Ejecutamos la aplicación en el puerto 8080 como se sugiere en el diagrama [cite: 30]
    app.run(host='0.0.0.0', port=8080, debug=True)
    # AÑADIR ESTO EN /central-service/app.py

@app.route('/cosechas/<string:cosecha_id>/estado', methods=['PUT'])
def actualizar_estado_cosecha(cosecha_id):
    """
    Endpoint para que otros servicios (como Facturación) actualicen el estado de una cosecha.
    """
    data = request.get_json()
    if not data or 'estado' not in data:
        return jsonify({"error": "Falta el campo 'estado'"}), 400
    
    nuevo_estado = data['estado']
    factura_id = data.get('factura_id') # Opcional, puede venir o no

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Actualizamos el estado y el factura_id si viene en el payload
        cur.execute(
            "UPDATE cosechas SET estado = %s, factura_id = %s WHERE cosecha_id = %s",
            (nuevo_estado, factura_id, cosecha_id)
        )
        
        # Verificamos si alguna fila fue actualizada para saber si la cosecha existía
        if cur.rowcount == 0:
            return jsonify({"error": "Cosecha no encontrada"}), 404
        
        conn.commit()
        cur.close()
        conn.close()
        
        print(f" [✔] Cosecha {cosecha_id} actualizada a estado '{nuevo_estado}'")
        return jsonify({"status": "Estado actualizado"}), 200
        
    except Exception as e:
        return jsonify({"error": "Error al actualizar en la base de datos", "detalle": str(e)}), 500
    
# --- Health Check para Kubernetes ---
# Este endpoint es útil para que Kubernetes verifique que el servicio está vivo.
@app.route('/health', methods=['GET'])
def health_check():
    """
    Endpoint de Health Check para Kubernetes.
    Devuelve un 200 OK si la aplicación está viva.
    """
    return jsonify({"status": "healthy"}), 200