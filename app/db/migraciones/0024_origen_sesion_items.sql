ALTER TABLE items_presupuesto
    ADD COLUMN origen_sesion_id bigint,
    ADD FOREIGN KEY (empresa_id, origen_sesion_id) REFERENCES sesiones_trabajo(empresa_id, id),
    ADD CHECK (origen_sesion_id IS NULL OR origen_cantidad IN ('revit', 'autocad'));

CREATE INDEX items_presupuesto_por_sesion
    ON items_presupuesto (empresa_id, origen_sesion_id) WHERE origen_sesion_id IS NOT NULL;
