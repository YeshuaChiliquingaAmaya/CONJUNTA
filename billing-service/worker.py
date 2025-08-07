# /billing-service/worker.py

import os
import pika
import json
import time
import mariadb
import uuid
import requests

# --- Funciones de Conexión a Servicios ---

def get_db_connection():
    """
    Establece la conexión con la base de datos MariaDB.
    """
    try:
        conn = mariadb.connect(
            host=os.getenv("DB_HOST_BILLING", "localhost"),
            user=os.getenv("DB_USER_BILLING", "root"),
            password=os.getenv("DB_PASSWORD_BILLING", "mysecretpassword"),
            database=os.getenv("DB_NAME_BILLING", "billing_db")
        )
        print("Conexión a MariaDB exitosa.")
        return conn
    except mariadb.Error as e:
        print(f"Error al conectar a MariaDB: {e}")
        return None

# --- Lógica del Worker ---

def callback(ch, method, properties, body):
    """
    Función que se ejecuta cada vez que se consume un mensaje de la cola.
    """
    print(" [x] Mensaje de facturación recibido")
    data = json.loads(body)
    cosecha_id = data['cosecha_id']
    
    # 1. Lógica de negocio: Calcular monto 
    precios = {"arroz": 120, "cafe premium": 300} # Precios de referencia USD/tonelada
    producto = data['producto'].lower()
    monto = 0
    if producto in precios:
        monto = data['toneladas'] * precios[producto]
    else:
        # Precio por defecto si el producto no está en nuestra lista
        monto = data['toneladas'] * 100 
    
    factura_id = str(uuid.uuid4())

    # 2. Persistencia en MariaDB 
    conn = get_db_connection()
    if not conn:
        print(" [!] No se pudo conectar a la base de datos de facturación. Se reintentará el mensaje.")
        # Negamos el 'ack' y pedimos que el mensaje se vuelva a encolar para un reintento futuro
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return

    try:
        cursor = conn.cursor()
        # La tabla 'facturas' debería tener: factura_id, cosecha_id, monto, pagado
        cursor.execute(
            "INSERT INTO facturas (factura_id, cosecha_id, monto, pagado) VALUES (?, ?, ?, ?)",
            (factura_id, cosecha_id, monto, False)
        )
        conn.commit()
        print(f" [✔] Factura {factura_id} creada por un monto de ${monto}.")
    except mariadb.Error as e:
        print(f" [!] Error al guardar la factura: {e}")
        conn.rollback()
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return
    finally:
        if conn:
            conn.close()

    # 3. Actualización de estado en Microservicio Central vía API REST [cite: 167]
    central_service_url = os.getenv("CENTRAL_SERVICE_URL", "http://localhost:8080")
    update_url = f"{central_service_url}/cosechas/{cosecha_id}/estado"
    
    try:
        payload = {"estado": "FACTURADA", "factura_id": factura_id}
        response = requests.put(update_url, json=payload)
        
        if response.status_code == 200:
            print(f" [✔] Estado de la cosecha {cosecha_id} actualizado a FACTURADA en el servicio central.")
        else:
            print(f" [!] Error al actualizar estado en el servicio central. Status: {response.status_code}, Body: {response.text}")
            # Si esta llamada falla, la factura ya está creada.
            # Se necesitaría una lógica de compensación o reintento. Por ahora solo lo registramos.

    except requests.exceptions.RequestException as e:
        print(f" [!] No se pudo conectar con el servicio central: {e}")

    # Confirmamos a RabbitMQ que el mensaje fue procesado.
    ch.basic_ack(delivery_tag=method.delivery_tag)

def main():
    rabbitmq_host = os.getenv("RABBITMQ_HOST", "localhost")
    connection = pika.BlockingConnection(pika.ConnectionParameters(host=rabbitmq_host))
    channel = connection.channel()

    channel.exchange_declare(exchange='cosechas_exchange', exchange_type='direct')
    
    # Declaramos la cola para facturación
    result = channel.queue_declare(queue='cola_facturacion', durable=True)
    queue_name = result.method.queue

    # Vinculamos la cola al mismo exchange con la misma routing_key
    # Así, tanto Inventario como Facturación reciben el mismo mensaje.
    channel.queue_bind(exchange='cosechas_exchange', queue=queue_name, routing_key='nueva')

    print(' [*] Esperando mensajes para facturación. Para salir presiona CTRL+C')
    channel.basic_consume(queue=queue_name, on_message_callback=callback)
    channel.start_consuming()

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Interrumpido')
        try:
            sys.exit(0)
        except SystemExit:
            os._exit(0)