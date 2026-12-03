ALTER TABLE sesiones_trabajo
    ADD UNIQUE (empresa_id, id),
    ADD COLUMN informe_archivo_id bigint,
    ADD COLUMN informe_fecha date,
    ADD CHECK ((informe_archivo_id IS NULL) = (informe_fecha IS NULL)),
    ADD FOREIGN KEY (empresa_id, proyecto_id, informe_archivo_id) REFERENCES archivos(empresa_id, proyecto_id, id);

CREATE TABLE sesion_archivos (
    empresa_id bigint NOT NULL,
    proyecto_id bigint NOT NULL,
    sesion_id bigint NOT NULL,
    ruta text NOT NULL,
    archivo_id bigint NOT NULL,
    version_id bigint NOT NULL,
    subido_en timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (sesion_id, ruta),
    FOREIGN KEY (empresa_id, proyecto_id, sesion_id) REFERENCES sesiones_trabajo(empresa_id, proyecto_id, id),
    FOREIGN KEY (empresa_id, proyecto_id, archivo_id) REFERENCES archivos(empresa_id, proyecto_id, id),
    FOREIGN KEY (empresa_id, archivo_id, version_id) REFERENCES versiones_archivo(empresa_id, archivo_id, id)
);

ALTER TABLE biblioteca_documentos
    ADD COLUMN sesion_origen_id bigint,
    ADD FOREIGN KEY (empresa_id, sesion_origen_id) REFERENCES sesiones_trabajo(empresa_id, id);
