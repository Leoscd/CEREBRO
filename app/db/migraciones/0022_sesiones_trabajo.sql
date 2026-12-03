ALTER TABLE archivos ADD UNIQUE (empresa_id, proyecto_id, id);

CREATE TABLE sesiones_trabajo (
    id bigserial PRIMARY KEY,
    empresa_id bigint NOT NULL,
    proyecto_id bigint NOT NULL,
    archivo_id bigint,
    usuario_id bigint NOT NULL,
    dispositivo_id bigint NOT NULL,
    disciplina text NOT NULL CHECK (disciplina IN ('revit','autocad','sketchup','general')),
    pedido text NOT NULL,
    estado text NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente','en_curso','esperando_aprobacion','terminada','fallida','interrumpida')),
    thread_id text,
    tokens_entrada bigint NOT NULL DEFAULT 0 CHECK (tokens_entrada >= 0),
    tokens_salida bigint NOT NULL DEFAULT 0 CHECK (tokens_salida >= 0),
    informe jsonb,
    error text,
    creada_en timestamptz NOT NULL DEFAULT now(),
    iniciada_en timestamptz,
    terminada_en timestamptz,
    FOREIGN KEY (empresa_id, proyecto_id) REFERENCES proyectos(empresa_id, id),
    FOREIGN KEY (empresa_id, proyecto_id, archivo_id) REFERENCES archivos(empresa_id, proyecto_id, id),
    FOREIGN KEY (empresa_id, usuario_id, dispositivo_id) REFERENCES dispositivos(empresa_id, usuario_id, id),
    UNIQUE (empresa_id, proyecto_id, id)
);

CREATE INDEX sesiones_trabajo_proyecto_usuario ON sesiones_trabajo (empresa_id, proyecto_id, usuario_id, id DESC);

CREATE TABLE sesion_eventos (
    sesion_id bigint NOT NULL REFERENCES sesiones_trabajo(id),
    orden bigint NOT NULL CHECK (orden > 0),
    tipo text NOT NULL,
    datos jsonb NOT NULL,
    fecha timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (sesion_id, orden)
);

CREATE TABLE sesion_aprobaciones (
    id bigserial PRIMARY KEY,
    sesion_id bigint NOT NULL REFERENCES sesiones_trabajo(id),
    pedido_id jsonb NOT NULL CHECK (jsonb_typeof(pedido_id) IN ('number','string')),
    metodo text NOT NULL,
    thread_id text,
    turn_id text,
    resumen jsonb NOT NULL,
    estado text NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','aprobada','rechazada')),
    decidida_por bigint REFERENCES usuarios(id),
    decidida_en timestamptz,
    creada_en timestamptz NOT NULL DEFAULT now(),
    UNIQUE (sesion_id, pedido_id)
);

CREATE INDEX sesion_aprobaciones_pendientes
    ON sesion_aprobaciones (sesion_id, id) WHERE estado='pendiente';
