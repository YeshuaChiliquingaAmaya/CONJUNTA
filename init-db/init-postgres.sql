CREATE TABLE IF NOT EXISTS cosechas (
    cosecha_id UUID PRIMARY KEY,
    agricultor_id UUID NOT NULL,
    producto VARCHAR(255) NOT NULL,
    toneladas DECIMAL(10, 2) NOT NULL,
    estado VARCHAR(50) NOT NULL,
    factura_id UUID,
    fecha_registro TIMESTAMPTZ DEFAULT NOW()
);