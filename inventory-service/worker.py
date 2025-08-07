# /inventory-service/worker.py

import os
import pika
import json
import time
import mysql.connector

# --- Funciones de Conexión a Servicios ---

def get_db_connection():
    """
    Establece la conexión con la base de datos MySQL.
    Intenta la conexión varias veces antes de rendirse.
    """
    conn = None
    retries = 5
    while retries > 0:
        try:
            conn = mysql.connector.connect(
                host=os.getenv("DB_HOST_INVENTORY", "localhost"),
                user=os.getenv("DB_USER_INVENTORY", "root"),
                password=os.getenv("DB_PASSWORD_INVENTORY", "mysecretpassword"),
                database=os.getenv("DB_NAME_INVENTORY", "inventory_db")
            )
            if conn.is_connected():
                print("Conexión a MySQL exitosa.")
                return conn
        except mysql.connector.Error as e:
            print(f"Error al conectar a MySQL: {e}. Reintentando en 5 segundos...")
            retries -= 1
            time.sleep(5)
    
    # Si después de los reintentos no se conecta, salimos.
    if not conn or not conn.is_connected():
        print("No se pudo establecer conexión con la base de datos. Saliendo.")
        exit(1) # Salir del script si no hay DB.

# --- Lógica del Worker ---

def callback(ch, method, properties, body):
    """
    Función que se ejecuta cada vez que se consume un mensaje de la cola.
    """
    print(" [x] Mensaje recibido")
    data = json.loads(body)
    
    # 1. Lógica de negocio: Calcular insumos
    # [cite_start]Según el PDF: 5kg de semilla por tonelada de arroz [cite: 63, 138]
    if data['producto'].lower() == "arroz":
        # [cite_start]Asumimos que el producto es "Arroz" como en el ejemplo del PDF [cite: 48, 58]
        toneladas = data['toneladas']
        semilla_necesaria = toneladas * 5.0 # 5kg por tonelada
        
        # 2. Actualización de Stock en MySQL
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # La tabla 'insumos' debería tener las columnas: nombre_insumo, stock
            # [cite_start]Este es el SQL del PDF [cite: 65-68, 142]
            sql = "UPDATE insumos SET stock = stock - %s WHERE nombre_insumo = %s"
            val = (semilla_necesaria, 'Semilla Arroz L-23')
            
            cursor.execute(sql, val)
            conn.commit()
            
            print(f" [✔] Inventario de 'Semilla Arroz L-23' actualizado. Descontado: {semilla_necesaria} kg.")
            
            cursor.close()
            conn.close()
            
        except Exception as e:
            print(f" [!] Error al actualizar la base de datos de inventario: {e}")
            # Aquí podríamos implementar una lógica para reenviar el mensaje o moverlo a una cola de "fallidos"
    
    # Confirmamos a RabbitMQ que el mensaje fue procesado.
    ch.basic_ack(delivery_tag=method.delivery_tag)

# --- Punto de Entrada Principal ---
# Reemplaza esta función en /inventory-service/worker.py

def main():
    """
    Función principal que configura y ejecuta el consumidor de RabbitMQ.
    """
    # Conexión a RabbitMQ con reintentos
    rabbitmq_host = os.getenv("RABBITMQ_HOST", "localhost")
    connection = None
    retries = 5
    while retries > 0:
        try:
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(host=rabbitmq_host)
            )
            print("Conexión a RabbitMQ exitosa.")
            break # Salimos del bucle si la conexión es exitosa
        except pika.exceptions.AMQPConnectionError:
            print("No se puede conectar a RabbitMQ. Reintentando en 5 segundos...")
            retries -= 1
            time.sleep(5)
    
    if not connection:
        print("No se pudo establecer conexión con RabbitMQ. Saliendo.")
        exit(1)

    channel = connection.channel()

    # Declaramos el exchange, debe ser el mismo que en el servicio central
    channel.exchange_declare(exchange='cosechas_exchange', exchange_type='direct')

    # Declaramos una cola para el inventario
    channel.queue_declare(queue='cola_inventario', durable=True)
    
    # Vinculamos la cola al exchange con la routing_key 'nueva'
    channel.queue_bind(exchange='cosechas_exchange', queue='cola_inventario', routing_key='nueva')

    print(' [*] Esperando mensajes de nuevas cosechas. Para salir presiona CTRL+C')
    
    # Empezamos a consumir mensajes de la cola
    channel.basic_consume(queue='cola_inventario', on_message_callback=callback)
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