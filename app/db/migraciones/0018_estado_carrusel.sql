ALTER TABLE contenidos_redes ADD COLUMN estado_carrusel text NOT NULL DEFAULT 'sin_generar'
    CHECK (estado_carrusel IN ('sin_generar','pendiente','listo','error'));
