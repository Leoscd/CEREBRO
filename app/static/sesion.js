const panelTrabajo = document.getElementById("panel-sesion");
if (panelTrabajo) {
    panelTrabajo.addEventListener("iniciar", () => iniciarSesion(panelTrabajo));
    if (panelTrabajo.dataset.ruta) iniciarSesion(panelTrabajo);
}

function iniciarSesion(panel) {

    const { ruta, csrf, estado: inicial, activa } = panel.dataset;
    const estados = {
        pendiente: "Pendiente",
        en_curso: "En curso",
        esperando_aprobacion: "Esperando aprobación",
        terminada: "Terminada",
        fallida: "Fallida",
        interrumpida: "Interrumpida",
    };
    const terminales = new Set(["terminada", "fallida", "interrumpida"]);
    const estado = document.getElementById("sesion-estado");
    const conexion = document.getElementById("sesion-conexion");
    const errorSesion = document.getElementById("sesion-error");
    const errorAccion = document.getElementById("sesion-accion-error");
    const interrumpir = document.getElementById("sesion-interrumpir");
    const tarjetas = document.getElementById("sesion-aprobaciones");
    const eventos = document.getElementById("sesion-eventos");
    let desde = 0;
    let firma = "";

    function texto(tag, contenido) {
        const nodo = document.createElement(tag);
        nodo.textContent = contenido;
        return nodo;
    }

    const tecnico = document.getElementById("sesion-tecnico");
    const detalle = document.getElementById("sesion-detalle");
    const historial = [];
    const numeros = new Intl.NumberFormat("es-AR");
    let mensaje = null;
    let contenido = "";
    let avance = null;

    tecnico.open = false;
    detalle.replaceChildren();
    tecnico.ontoggle = completarDetalle;

    function completarDetalle() {
        if (!tecnico.open) return;
        for (let i = detalle.childElementCount; i < historial.length; i++) {
            const { tipo, datos } = historial[i];
            const fila = document.createElement("li");
            fila.append(texto("strong", tipo), texto("pre", JSON.stringify(datos, null, 2)));
            detalle.append(fila);
        }
    }

    function cerrarMensaje(completo) {
        if (contenido.startsWith("{")) {
            let visible = contenido;
            if (completo) {
                try {
                    const informe = JSON.parse(contenido);
                    if (typeof informe.resumen === "string") visible = informe.resumen;
                } catch {
                    // Un mensaje común también puede empezar con una llave.
                }
            }
            mensaje.textContent = visible;
        }
        mensaje = null;
        contenido = "";
    }

    function mostrarEvento({ tipo, datos }) {
        if (tipo === "item/started" || tipo === "item/completed") {
            if (datos?.elemento === "agentMessage") cerrarMensaje(tipo === "item/completed");
            return;
        }
        if (typeof datos?.texto !== "string") return;
        if (tipo === "item/agentMessage/delta") {
            if (!mensaje) {
                mensaje = texto("p", "");
                eventos.append(mensaje);
            }
            const preparando = contenido.startsWith("{");
            contenido += datos.texto;
            if (!preparando) {
                mensaje.textContent = contenido.startsWith("{") ? "Preparando el informe…" : contenido;
            }
        } else if (tipo === "item/mcpToolCall/progress") {
            mostrarAvance(datos.texto);
        }
    }

    function mostrarAvance(fase) {
        const lectura = /^Leídas (\d+) de (\d+) entidades$/.exec(fase);
        if (!lectura) {
            eventos.append(texto("div", fase));
            return;
        }
        const leidas = Number(lectura[1]);
        const total = Number(lectura[2]);
        if (!avance || leidas < avance.leidas || total !== avance.total) {
            const linea = document.createElement("div");
            const etiqueta = texto("span", "");
            const barra = document.createElement("progress");
            barra.setAttribute("aria-label", "Entidades leídas");
            barra.max = total || 1;
            linea.append(etiqueta, barra);
            eventos.append(linea);
            avance = { etiqueta, barra, total };
        }
        avance.leidas = leidas;
        avance.etiqueta.textContent = "Leídas " + numeros.format(leidas) + " de " + numeros.format(total) + " entidades";
        avance.barra.value = leidas;
    }

    function aviso(nodo, contenido) {
        nodo.hidden = !contenido;
        nodo.textContent = contenido || "";
    }

    async function enviar(camino, datos, boton) {
        boton.disabled = true;
        aviso(errorAccion, "");
        try {
            const r = await fetch(ruta + camino, {
                method: "POST",
                headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRF": csrf },
                body: JSON.stringify(datos),
            });
            if (!r.ok) throw new Error((await r.json()).detail || "La acción no se pudo completar.");
        } catch (error) {
            aviso(errorAccion, error.message);
        } finally {
            firma = "";
        }
    }

    function mostrarAprobaciones(aprobaciones, conectado) {
        const nuevaFirma = JSON.stringify({ aprobaciones, conectado });
        if (nuevaFirma === firma) return;
        firma = nuevaFirma;
        tarjetas.replaceChildren();
        if (aprobaciones.length && panel.closest("#panel-archivo")) {
            const contexto = texto("p", document.querySelector("#sesion-pedido").textContent);
            contexto.className = "pedido-aprobacion";
            tarjetas.append(contexto);
        }
        for (const pedido of aprobaciones) {
            const tarjeta = document.createElement("section");
            tarjeta.className = "card stack";
            const titulo = [pedido.resumen.herramienta, pedido.resumen.objetivo].filter(Boolean).join(" · ");
            const metodo = texto("p", pedido.metodo);
            metodo.className = "muted";
            tarjeta.append(texto("strong", titulo || "Aprobación pendiente"), metodo);
            for (const [campo, valor] of Object.entries(pedido.resumen)) {
                if (campo === "herramienta" || campo === "objetivo") continue;
                if (campo === "ruta") {
                    tarjeta.append(texto("p", "Documento: " + valor));
                    continue;
                }
                const detalle = texto("pre", campo + "\n" + (typeof valor === "string" ? valor : JSON.stringify(valor, null, 2)));
                detalle.style.whiteSpace = "pre-wrap";
                detalle.style.overflowWrap = "anywhere";
                tarjeta.append(detalle);
            }
            for (const [decision, etiqueta] of [["accept", "Aprobar"], ["decline", "Rechazar"]]) {
                const boton = texto("button", etiqueta);
                boton.type = "button";
                boton.className = "btn small";
                boton.disabled = !conectado;
                boton.addEventListener("click", () => {
                    for (const accion of tarjeta.querySelectorAll("button")) accion.disabled = true;
                    void enviar("/aprobaciones/" + pedido.id, { decision }, boton);
                });
                tarjeta.append(boton);
            }
            tarjetas.append(tarjeta);
        }
    }

    async function consultar() {
        try {
            const r = await fetch(ruta + "/estado?desde=" + desde, {
                headers: { Accept: "application/json" },
                cache: "no-store",
            });
            if (r.status === 404 || r.redirected) {
                aviso(errorAccion, "El panel ya no está disponible. Volvé al proyecto.");
                return;
            }
            if (!r.ok) throw new Error("No se pudo consultar la sesión.");
            const datos = await r.json();
            const termina = terminales.has(datos.estado);
            estado.textContent = estados[datos.estado];
            aviso(conexion, !datos.conectado && !termina ? "La PC se desconectó." : "");
            aviso(errorSesion, datos.error);
            if (interrumpir) interrumpir.disabled = termina || !datos.conectado;
            mostrarAprobaciones(datos.aprobaciones, datos.conectado);
            for (const evento of datos.eventos) {
                mostrarEvento(evento);
                historial.push(evento);
                desde = evento.orden;
            }
            completarDetalle();
            if (termina && !datos.mas) {
                cerrarMensaje(false);
                if (panel.closest("#panel-archivo")) {
                    panel.dispatchEvent(new CustomEvent("finalizada", {detail: datos}));
                } else if (activa === "si" && datos.estado !== inicial) window.location.reload();
                return;
            }
            window.setTimeout(consultar, datos.mas ? 0 : 2000);
        } catch (error) {
            aviso(conexion, error.message);
            window.setTimeout(consultar, 2000);
        }
    }

    if (interrumpir) interrumpir.onclick = () => void enviar("/interrumpir", {}, interrumpir);
    void consultar();
}
