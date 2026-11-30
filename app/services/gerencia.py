"""Consultas de Gerencia sobre una sola empresa."""
from collections import Counter

from app.services import cronograma, dinero


def proyectos_atrasados(db, empresa_id, dia):
    cal = cronograma.calendario(db, empresa_id)
    filas = db.execute(
        """SELECT p.id,p.codigo,p.nombre,t.nombre AS tarea,t.inicio,t.fin,coalesce(a.avance_pb,0) AS real_pb
             FROM tareas_obra t JOIN proyectos p ON (p.empresa_id,p.id)=(t.empresa_id,t.proyecto_id)
             LEFT JOIN LATERAL (
                 SELECT avance_pb FROM avances_tarea v
                  WHERE (v.empresa_id,v.proyecto_id,v.tarea_id)=(t.empresa_id,t.proyecto_id,t.id) AND v.fecha<=%s
                  ORDER BY v.fecha DESC,v.id DESC LIMIT 1
             ) a ON true
            WHERE t.empresa_id=%s AND t.inicio<=%s
            ORDER BY p.id,t.orden,t.id""",
        (dia, empresa_id, dia),
    )
    atrasos = {}
    for fila in filas:
        atraso = cronograma.previsto(fila, dia, cal) - fila["real_pb"]
        if atraso <= 0:
            continue
        proyecto = atrasos.setdefault(fila["id"], {
            "id": fila["id"], "codigo": fila["codigo"], "nombre": fila["nombre"],
            "cantidad": 0, "atraso_pb": 0, "tarea": "",
        })
        proyecto["cantidad"] += 1
        if atraso > proyecto["atraso_pb"]:
            proyecto.update(tarea=fila["tarea"], atraso_pb=atraso)
    return sorted(atrasos.values(), key=lambda p: (-p["atraso_pb"], p["codigo"]))


def presupuesto_vs_gastado(db, empresa_id):
    filas = db.execute(
        """WITH emitidos AS (
               SELECT * FROM presupuestos WHERE empresa_id=%s AND estado='emitido'
           ), vigentes AS (
               SELECT DISTINCT ON (proyecto_id,coalesce(raiz_id,id)) *
                 FROM emitidos ORDER BY proyecto_id,coalesce(raiz_id,id),version DESC
           ), costo_directo AS (
               SELECT v.proyecto_id,v.id,v.gastos_generales_pb,v.beneficio_pb,v.impuestos_pb,
                      coalesce(sum(round(i.precio_emitido_centavos*i.cantidad)),0) AS directo
                 FROM vigentes v LEFT JOIN items_presupuesto i
                   ON (i.empresa_id,i.presupuesto_id)=(v.empresa_id,v.id)
                 GROUP BY v.proyecto_id,v.id,v.gastos_generales_pb,v.beneficio_pb,v.impuestos_pb
           ), gastos_proyecto AS (
               SELECT proyecto_id,sum(importe_centavos) AS importe
                 FROM gastos WHERE empresa_id=%s GROUP BY proyecto_id
           ), ultimo_certificado AS (
               SELECT DISTINCT ON (c.presupuesto_id) c.id,c.empresa_id,c.presupuesto_id,e.proyecto_id
                 FROM certificados c JOIN emitidos e ON (c.empresa_id,c.presupuesto_id)=(e.empresa_id,e.id)
                WHERE c.estado='emitido' ORDER BY c.presupuesto_id,c.numero DESC
           ), certificado_proyecto AS (
               SELECT c.proyecto_id,
                      sum(round(round(i.precio_emitido_centavos*i.cantidad)*d.avance_pb/10000)) AS importe
                 FROM ultimo_certificado c JOIN certificado_items d
                   ON (d.empresa_id,d.presupuesto_id,d.certificado_id)=(c.empresa_id,c.presupuesto_id,c.id)
                 JOIN items_presupuesto i ON (i.empresa_id,i.presupuesto_id,i.id)
                     =(d.empresa_id,d.presupuesto_id,d.item_presupuesto_id)
                 GROUP BY c.proyecto_id
           )
           SELECT p.id,p.codigo,p.nombre,v.directo,v.gastos_generales_pb,v.beneficio_pb,v.impuestos_pb,
                  coalesce(g.importe,0) AS gastado_centavos,coalesce(c.importe,0) AS certificado_centavos
             FROM costo_directo v JOIN proyectos p ON p.empresa_id=%s AND p.id=v.proyecto_id
             LEFT JOIN gastos_proyecto g ON g.proyecto_id=p.id
             LEFT JOIN certificado_proyecto c ON c.proyecto_id=p.id
            ORDER BY p.codigo,v.id""",
        (empresa_id, empresa_id, empresa_id),
    )
    proyectos = {}
    for f in filas:
        directo = int(f["directo"])
        con_gastos = directo + dinero.aplicar_coeficiente(directo, f["gastos_generales_pb"])
        con_beneficio = con_gastos + dinero.aplicar_coeficiente(con_gastos, f["beneficio_pb"])
        total = con_beneficio + dinero.aplicar_coeficiente(con_beneficio, f["impuestos_pb"])
        proyecto = proyectos.setdefault(f["id"], {
            "id": f["id"], "codigo": f["codigo"], "nombre": f["nombre"], "presupuestado_centavos": 0,
            "gastado_centavos": int(f["gastado_centavos"]), "certificado_centavos": int(f["certificado_centavos"]),
        })
        proyecto["presupuestado_centavos"] += total
    for p in proyectos.values():
        base = p["presupuestado_centavos"]
        p["gastado_pb"] = dinero._redondear(p["gastado_centavos"] * 10000, base) if base > 0 else None
    return list(proyectos.values())


def precios_que_subieron(db, empresa_id, dias=30, umbral_pb=500):
    # Si no había cotización al comienzo, usar la primera disponible en el período.
    filas = db.execute(
        """WITH periodo AS (SELECT now()-make_interval(days=>%s) AS inicio)
           SELECT m.id,m.nombre,m.unidad,base.precio_centavos AS anterior_centavos,
                  actual.precio_centavos AS actual_centavos,
                  round((actual.precio_centavos::numeric-base.precio_centavos)*10000
                        /base.precio_centavos) AS variacion_pb
             FROM materiales m CROSS JOIN periodo
             JOIN LATERAL (
                SELECT precio_centavos FROM precios
                 WHERE empresa_id=m.empresa_id AND material_id=m.id AND vigente_desde<=now()
                 ORDER BY vigente_desde DESC,id DESC LIMIT 1
             ) actual ON true
             LEFT JOIN LATERAL (
                SELECT precio_centavos FROM precios
                 WHERE empresa_id=m.empresa_id AND material_id=m.id AND vigente_desde<=periodo.inicio
                 ORDER BY vigente_desde DESC,id DESC LIMIT 1
             ) previa ON true
             LEFT JOIN LATERAL (
                SELECT precio_centavos FROM precios
                 WHERE empresa_id=m.empresa_id AND material_id=m.id AND vigente_desde>periodo.inicio
                       AND vigente_desde<=now()
                 ORDER BY vigente_desde,id LIMIT 1
             ) primera ON previa.precio_centavos IS NULL
             CROSS JOIN LATERAL (SELECT coalesce(previa.precio_centavos,primera.precio_centavos) AS precio_centavos) base
            WHERE m.empresa_id=%s AND m.activo AND m.tipo='material'
              AND (actual.precio_centavos::numeric-base.precio_centavos)*10000 > base.precio_centavos::numeric*%s
            ORDER BY variacion_pb DESC,m.nombre,m.id""",
        (dias, empresa_id, umbral_pb),
    )
    return [fila | {"variacion_pb": int(fila["variacion_pb"])} for fila in filas]


def uso_ia(db, empresa_id, dias=30):
    filas = db.execute(
        """WITH uso AS (
               SELECT split_part(c.agente,':',1) AS agente,u.id AS usuario_id,
                      coalesce(nullif(u.nombre,''),u.email) AS nombre,r.tokens_entrada,r.tokens_salida
                 FROM agent_runs r JOIN conversaciones c ON (c.empresa_id,c.id)=(r.empresa_id,r.conversacion_id)
                 JOIN usuarios u ON (u.empresa_id,u.id)=(c.empresa_id,c.usuario_id)
                WHERE r.empresa_id=%s AND r.creado_en>=now()-make_interval(days=>%s) AND r.creado_en<=now()
           )
           SELECT agente,usuario_id,nombre,count(*) AS corridas,
                  sum(tokens_entrada) AS tokens_entrada,sum(tokens_salida) AS tokens_salida
             FROM uso GROUP BY GROUPING SETS ((agente),(usuario_id,nombre))
             ORDER BY corridas DESC,agente,nombre,usuario_id""",
        (empresa_id, dias),
    )
    resultado = {"agentes": [], "usuarios": []}
    for fila in filas:
        fila["tokens_entrada"] = int(fila["tokens_entrada"])
        fila["tokens_salida"] = int(fila["tokens_salida"])
        if fila["agente"] is None:
            del fila["agente"]
            resultado["usuarios"].append(fila)
        else:
            del fila["usuario_id"], fila["nombre"]
            resultado["agentes"].append(fila)
    return resultado


def actividad_equipo(db, empresa_id, dias=7):
    filas = db.execute(
        """SELECT a.usuario_id,coalesce(nullif(u.nombre,''),u.email,'Sistema') AS nombre,
                  a.accion,count(*) AS cantidad
             FROM auditoria a LEFT JOIN usuarios u ON (u.empresa_id,u.id)=(a.empresa_id,a.usuario_id)
            WHERE a.empresa_id=%s AND a.creado_en>=now()-make_interval(days=>%s) AND a.creado_en<=now()
            GROUP BY a.usuario_id,u.nombre,u.email,a.accion""",
        (empresa_id, dias),
    )
    usuarios = {}
    acciones = Counter()
    for fila in filas:
        uid, nombre, accion, cantidad = fila["usuario_id"], fila["nombre"], fila["accion"], fila["cantidad"]
        usuario = usuarios.setdefault(uid, {"usuario_id": uid, "nombre": nombre, "cantidad": 0})
        usuario["cantidad"] += cantidad
        acciones[accion] += cantidad
    frecuentes = sorted(acciones.items(), key=lambda f: (-f[1], f[0]))[:5]
    return {"usuarios": sorted(usuarios.values(), key=lambda u: (-u["cantidad"], u["nombre"], u["usuario_id"] or 0)),
            "frecuentes": [{"accion": a, "cantidad": c} for a, c in frecuentes]}
