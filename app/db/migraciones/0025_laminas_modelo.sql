CREATE TABLE laminas_modelo (
    empresa_id bigint NOT NULL,
    proyecto_id bigint NOT NULL,
    modelo_id bigint NOT NULL,
    version_modelo_id bigint NOT NULL,
    pdf_id bigint NOT NULL,
    numero text NOT NULL CHECK (length(btrim(numero)) BETWEEN 1 AND 40),
    nombre text NOT NULL CHECK (length(btrim(nombre)) BETWEEN 1 AND 160),
    PRIMARY KEY (empresa_id, version_modelo_id, pdf_id),
    FOREIGN KEY (empresa_id, proyecto_id, modelo_id) REFERENCES archivos(empresa_id, proyecto_id, id) ON DELETE CASCADE,
    FOREIGN KEY (empresa_id, proyecto_id, pdf_id) REFERENCES archivos(empresa_id, proyecto_id, id) ON DELETE CASCADE,
    FOREIGN KEY (empresa_id, modelo_id, version_modelo_id) REFERENCES versiones_archivo(empresa_id, archivo_id, id)
        ON DELETE CASCADE,
    CHECK (modelo_id <> pdf_id)
);
