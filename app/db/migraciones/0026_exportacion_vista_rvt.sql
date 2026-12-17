ALTER TABLE sesiones_trabajo
    ADD COLUMN version_rvt_id bigint,
    ADD FOREIGN KEY (empresa_id, archivo_id, version_rvt_id) REFERENCES versiones_archivo(empresa_id, archivo_id, id),
    ADD CHECK (version_rvt_id IS NULL OR (archivo_id IS NOT NULL AND disciplina = 'revit'));
