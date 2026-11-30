CREATE TABLE contenidos_redes (
    id bigserial PRIMARY KEY,
    empresa_id bigint NOT NULL,
    proyecto_id bigint NOT NULL,
    tipo text NOT NULL CHECK (tipo IN ('carrusel','reel')),
    estado text NOT NULL DEFAULT 'borrador' CHECK (estado IN ('borrador','listo','publicado')),
    titulo text NOT NULL CHECK (btrim(titulo) <> ''),
    texto text NOT NULL DEFAULT '',
    hashtags text[] NOT NULL DEFAULT '{}',
    guion jsonb NOT NULL DEFAULT '[]',
    fotos jsonb NOT NULL DEFAULT '[]',
    slides jsonb NOT NULL DEFAULT '[]',
    creado_por bigint NOT NULL,
    creado_en timestamptz NOT NULL DEFAULT now(),
    actualizado_en timestamptz NOT NULL DEFAULT now(),
    publicado_en timestamptz,
    FOREIGN KEY (empresa_id, proyecto_id) REFERENCES proyectos(empresa_id,id),
    FOREIGN KEY (empresa_id, creado_por) REFERENCES usuarios(empresa_id,id),
    CHECK ((estado='publicado') = (publicado_en IS NOT NULL))
);
CREATE INDEX contenidos_redes_proyecto_idx ON contenidos_redes(empresa_id, proyecto_id, id DESC);
