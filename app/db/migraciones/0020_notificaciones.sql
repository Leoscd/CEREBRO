CREATE TABLE notificaciones (
    id          bigserial PRIMARY KEY,
    empresa_id  bigint NOT NULL,
    usuario_id  bigint NOT NULL,
    tipo        text NOT NULL,
    texto       text NOT NULL,
    enlace      text NOT NULL CHECK (
        left(enlace,1)='/' AND left(enlace,2)<>'//' AND strpos(enlace,chr(92))=0 AND enlace !~ '[[:cntrl:]]'
    ),
    creada_en   timestamptz NOT NULL DEFAULT now(),
    leida_en    timestamptz,
    FOREIGN KEY (empresa_id,usuario_id) REFERENCES usuarios(empresa_id,id)
);

CREATE INDEX notificaciones_usuario_leidas ON notificaciones (empresa_id,usuario_id,leida_en);
CREATE INDEX notificaciones_usuario_lista ON notificaciones (empresa_id,usuario_id,id DESC);
