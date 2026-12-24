const panel = document.querySelector("#zona-comentarios");
const form = panel.querySelector("#comentar");
const marcar = panel.querySelector("#marcar");
const lista = panel.querySelector("#hilos");
const error = panel.querySelector("[role=alert]");
const version = () => Number(document.querySelector("#version-actual").dataset.numero);
let visor, pendiente, elegido, hilos = [], solicitud = 0;

function nodo(tipo, texto, clase) {
    const el = document.createElement(tipo);
    if (clase) el.className = clase;
    if (texto) el.textContent = texto;
    return el;
}

function boton(texto, accion) {
    const el = nodo("button", texto);
    el.type = "button";
    el.onclick = accion;
    return el;
}

function abrir() {
    if (document.querySelector("#vista-archivo").classList.contains("plegado")) document.querySelector("#plegar").click();
    document.querySelector("#tab-comentarios").click();
}

function activar(valor) {
    if (!marcar) return;
    marcar.setAttribute("aria-pressed", String(valor));
    marcar.textContent = valor ? "Cancelar" : pendiente ? "Quitar marca" : "Marcar";
    panel.querySelector("#punto-pendiente").textContent = valor ? "Elegí un punto en el visor." :
        pendiente ? "Marca lista para publicar." : "";
    visor?.activar?.(valor);
    visor?.superficie.classList.toggle("marcando", valor);
}

function fijar(ancla) {
    pendiente = ancla;
    activar(false);
    redibujar();
    if (ancla) {
        abrir();
        form.elements.texto.focus();
    }
}

marcar?.addEventListener("click", () => {
    if (pendiente) fijar(null);
    else activar(!comentarios.eligiendo);
});

function seleccionar(h, desdeMarca) {
    elegido = h.id;
    for (const articulo of lista.children) articulo.classList.toggle("destacado", articulo.id === "hilo-" + h.id);
    if (desdeMarca) {
        abrir();
        document.getElementById("hilo-" + h.id).scrollIntoView({block:"nearest"});
    } else if (h.version === version() && h.ancla?.tipo === visor?.tipo && visor) {
        visor.ir?.(h.ancla);
    }
    redibujar();
}

function redibujar() {
    if (!visor || visor.capa.hidden) return;
    const {capa, tipo, proyectar} = visor;
    const visibles = new Set();
    capa.querySelectorAll(".resaltado").forEach(el => el.remove());
    for (const h of pendiente ? [...hilos, {ancla:pendiente, version:version(), id:0}] : hilos) {
        if (h.version !== version() || h.ancla?.tipo !== tipo) continue;
        const punto = proyectar(h.ancla);
        if (!punto) continue;
        let pin = capa.querySelector('[data-id="' + h.id + '"]');
        if (!pin) {
            pin = boton(String(h.numero || "+"), () => h.id ? seleccionar(h, true) : fijar(null));
            pin.className = "marca";
            pin.dataset.id = h.id;
            pin.setAttribute("aria-label", h.id ? "Comentario " + h.numero : "Quitar marca");
            capa.append(pin);
        }
        if (h.ancla.rects) {
            for (const [x,y,w,alto] of h.ancla.rects) {
                const zona = nodo("span", "", "resaltado");
                Object.assign(zona.style, {left:100*x+"%", top:100*y+"%", width:100*w+"%", height:100*alto+"%"});
                capa.append(zona);
                visibles.add(zona);
            }
        }
        pin.style.left = punto.x + "px";
        pin.style.top = punto.y + "px";
        pin.classList.toggle("destacada", h.id === elegido);
        visibles.add(pin);
    }
    for (const pin of [...capa.children]) if (!visibles.has(pin)) pin.remove();
}

function conectar(api) {
    if (!marcar) return;
    visor?.capa.remove();
    visor = api;
    visor.capa = nodo("div", "", "capa-marcas");
    visor.superficie.append(visor.capa);
    marcar.hidden = false;
    lista.querySelectorAll(".sin-marca").forEach(n => n.hidden = true);
    redibujar();
}

function suspender(valor) {
    if (!marcar) return;
    if (valor) fijar(null);
    marcar.hidden = valor || !visor;
    if (visor) visor.capa.hidden = valor;
    lista.querySelectorAll(".sin-marca").forEach(n => n.hidden = !marcar.hidden);
    if (!valor) requestAnimationFrame(redibujar);
}

function plano2d(superficie, contenido, pagina, irPagina) {
    const tipo = pagina ? "pdf" : "imagen";
    function caja() {
        const r = contenido.getBoundingClientRect();
        if (pagina) return r;
        const escala = Math.min(r.width / contenido.naturalWidth, r.height / contenido.naturalHeight);
        const width = contenido.naturalWidth * escala, height = contenido.naturalHeight * escala;
        return {left:r.left + (r.width-width)/2, top:r.top + (r.height-height)/2, width, height};
    }
    conectar({tipo, superficie,
        proyectar(a) {
            if (pagina && a.pagina !== pagina) return null;
            const r = caja(), s = superficie.getBoundingClientRect();
            const [x,y] = a.rects?.[0] || [a.x,a.y];
            return {x:r.left-s.left+x*r.width, y:r.top-s.top+y*r.height};
        },
        ir(a) {
            if (pagina && pagina !== a.pagina) irPagina(a.pagina);
            else superficie.querySelector('[data-id="' + elegido + '"]')?.scrollIntoView({block:"nearest"});
        },
    });
    if (pagina) superficie.querySelector('[data-id="' + elegido + '"]')?.scrollIntoView({block:"nearest"});
    else {
        contenido.addEventListener("load", redibujar);
        visor.observador = new ResizeObserver(redibujar);
        visor.observador.observe(superficie);
    }
    superficie.addEventListener("click", e => {
        if (!comentarios.eligiendo || e.target.closest(".marca")) return;
        const r = caja(), x = (e.clientX-r.left)/r.width, y = (e.clientY-r.top)/r.height;
        if (x >= 0 && y >= 0 && x <= 1 && y <= 1) fijar({tipo, x, y, ...(pagina ? {pagina} : {})});
    });
}

async function guardar(ruta, datos, control) {
    control.disabled = true;
    error.textContent = "";
    try {
        const r = await fetch(panel.dataset.url + ruta, {method:"POST", body:JSON.stringify(datos),
            headers:{"Content-Type":"application/json", "X-CSRF":panel.dataset.csrf, Accept:"application/json"}});
        if (!r.ok || r.redirected) throw Error();
        if (!ruta) {
            form.reset();
            fijar(null);
        }
        await cargar();
    } catch {
        error.textContent = "No se pudo guardar. Revisá el texto y el acceso.";
    } finally {
        control.disabled = false;
    }
}

form?.addEventListener("submit", e => {
    e.preventDefault();
    if (comentarios.eligiendo) return;
    guardar("", {texto:form.elements.texto.value, version:version(), ancla:pendiente,
        visible_cliente:!!form.elements.visible?.checked}, form.querySelector("[type=submit]"));
});

function mensaje(h) {
    const el = nodo("div");
    el.append(nodo("strong", h.autor), nodo("small", " · " + new Date(h.creado_en).toLocaleString("es-AR", {hour12:false}), "muted"),
        nodo("p", h.texto));
    return el;
}

function hilo(h) {
    const articulo = nodo("article");
    articulo.id = "hilo-" + h.id;
    const anterior = h.version !== version();
    const estado = h.resuelto_en ? "Resuelto" : "Abierto";
    const ir = boton("#" + h.numero + " · " + estado, () => seleccionar(h, false));
    articulo.append(ir, nodo("small", h.visible_cliente ? " Visible para el cliente" : " Interno", "muted"));
    if (anterior) articulo.append(nodo("p", "versión anterior · v" + h.version, "muted"));
    if (!anterior && ["plano","modelo"].includes(h.ancla?.tipo)) {
        const aviso = nodo("small", "Abrí el plano interactivo para ver la marca", "sin-marca");
        aviso.hidden = !marcar.hidden;
        articulo.append(aviso);
    }
    articulo.append(mensaje(h));
    for (const r of h.respuestas) {
        const respuesta = mensaje(r);
        respuesta.className = "respuesta";
        articulo.append(respuesta);
    }
    const respuesta = nodo("form", "", "stack");
    respuesta.hidden = true;
    const texto = nodo("textarea");
    texto.required = true;
    texto.maxLength = 2000;
    texto.setAttribute("aria-label", "Responder al comentario " + h.numero);
    const enviar = nodo("button", "Enviar respuesta", "btn small");
    respuesta.append(texto, enviar);
    respuesta.onsubmit = e => {
        e.preventDefault();
        guardar("/" + h.id + "/responder", {texto:texto.value}, enviar);
    };
    articulo.append(boton("Responder", () => { respuesta.hidden = !respuesta.hidden; texto.focus(); }));
    if (h.puede_resolver) articulo.append(boton(h.resuelto_en ? "Reabrir" : "Resolver",
        e => guardar("/" + h.id + "/resolver", {}, e.currentTarget)));
    articulo.append(respuesta);
    articulo.onclick = e => {
        if (!e.target.closest("button,form")) seleccionar(h, false);
    };
    return articulo;
}

async function cargar() {
    const turno = ++solicitud;
    try {
        const res = await fetch(panel.dataset.url, {headers:{Accept:"application/json"}});
        if (!res.ok) throw Error();
        const datos = await res.json();
        if (turno !== solicitud) return;
        hilos = datos;
        lista.replaceChildren(...hilos.map(hilo));
        if (!hilos.length) lista.append(nodo("p", "Todavía no hay comentarios.", "muted"));
        redibujar();
    } catch {
        error.textContent = "No se pudieron cargar los comentarios.";
    }
}

export const comentarios = {
    conectar, plano2d, redibujar, fijar, activar, suspender,
    get eligiendo() { return marcar?.getAttribute("aria-pressed") === "true"; },
    reiniciar() {
        visor?.observador?.disconnect();
        visor = pendiente = elegido = null;
        if (marcar) marcar.hidden = true;
        activar(false);
        cargar();
    },
};
