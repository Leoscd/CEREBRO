ALTER TABLE conversaciones ALTER COLUMN proyecto_id DROP NOT NULL;
ALTER TABLE conversaciones ADD CONSTRAINT conversaciones_proyecto_segun_agente
    CHECK ((agente='gerencia') = (proyecto_id IS NULL));

CREATE UNIQUE INDEX conversaciones_gerencia_por_usuario
    ON conversaciones (empresa_id,usuario_id,agente) WHERE proyecto_id IS NULL;
