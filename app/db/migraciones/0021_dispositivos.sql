CREATE TABLE codigos_vinculacion (
    codigo_hash char(64) PRIMARY KEY,
    empresa_id bigint NOT NULL,
    usuario_id bigint NOT NULL,
    vence_en timestamptz NOT NULL DEFAULT (now() + interval '10 minutes'),
    usado_en timestamptz,
    FOREIGN KEY (empresa_id, usuario_id) REFERENCES usuarios(empresa_id, id)
);

CREATE TABLE dispositivos (
    id bigserial PRIMARY KEY,
    empresa_id bigint NOT NULL,
    usuario_id bigint NOT NULL,
    nombre text NOT NULL CHECK (length(btrim(nombre)) BETWEEN 1 AND 120),
    token_hash char(64) NOT NULL UNIQUE,
    capacidades jsonb NOT NULL DEFAULT '{}',
    herramientas_permitidas jsonb NOT NULL DEFAULT '[]',
    carpetas_vinculadas jsonb NOT NULL DEFAULT '{}',
    creado_en timestamptz NOT NULL DEFAULT now(),
    ultimo_contacto_en timestamptz,
    revocado_en timestamptz,
    FOREIGN KEY (empresa_id, usuario_id) REFERENCES usuarios(empresa_id, id),
    UNIQUE (empresa_id, usuario_id, id)
);
