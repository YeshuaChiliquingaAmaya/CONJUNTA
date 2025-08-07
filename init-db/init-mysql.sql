CREATE TABLE IF NOT EXISTS insumos (
    insumo_id INT AUTO_INCREMENT PRIMARY KEY,
    nombre_insumo VARCHAR(255) NOT NULL UNIQUE,
    stock DECIMAL(10, 2) NOT NULL
);
INSERT INTO insumos (nombre_insumo, stock) VALUES ('Semilla Arroz L-23', 5000.00)
ON DUPLICATE KEY UPDATE stock=stock;
INSERT INTO insumos (nombre_insumo, stock) VALUES ('Fertilizante N-PK', 10000.00)
ON DUPLICATE KEY UPDATE stock=stock;