import {DxfViewer} from "dxf-viewer";

export {DxfViewer};

if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
    DxfViewer.SetupWorker();
}

const unidades = ["u", "in", "ft", "mi", "mm", "cm", "m", "km", "µin", "mil", "yd",
    "Å", "nm", "µm", "dm", "dam", "hm", "Gm", "ua", "al", "pc", "ft US", "in US", "yd US", "mi US"];
const formato = new Intl.NumberFormat("es-AR", {minimumFractionDigits: 2, maximumFractionDigits: 4});
const distancia = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

function superficie(puntos) {
    const origen = puntos[0];
    let doble = 0;
    for (let i = 2; i < puntos.length; i++) {
        const a = puntos[i - 1], b = puntos[i];
        doble += (a.x - origen.x) * (b.y - origen.y) - (a.y - origen.y) * (b.x - origen.x);
    }
    return Math.abs(doble) / 2;
}

function prepararCapas(panel, visor) {
    const lista = panel.querySelector("#capas-cad");
    const boton = panel.querySelector("#ver-capas");
    const casillas = [...lista.querySelectorAll("[data-capa]")];
    const clave = "gsp:capas:" + panel.dataset.contenido;
    const capas = new Map(visor.GetLayers().map(capa => [capa.name, capa]));
    const visibles = new Set();
    let preferencias;
    try {
        preferencias = new Map(JSON.parse(localStorage.getItem(clave)));
    } catch {
        preferencias = new Map();
    }

    function aplicar(casilla, actualizar = true) {
        const nombre = casilla.dataset.capa;
        if (casilla.checked) visibles.add(nombre);
        else visibles.delete(nombre);
        if (actualizar) visor.ShowLayer(nombre, casilla.checked);
    }

    function guardar() {
        const estado = casillas.map(casilla => [casilla.dataset.capa, casilla.checked]);
        try {
            localStorage.setItem(clave, JSON.stringify(estado));
        } catch {
            // Las capas se pueden usar incluso con el almacenamiento bloqueado.
        }
    }

    for (const casilla of casillas) {
        const nombre = casilla.dataset.capa;
        const capa = capas.get(nombre);
        if (!capa) {
            casilla.checked = false;
            casilla.disabled = true;
            continue;
        }
        casilla.nextElementSibling.style.backgroundColor = "#" + capa.color.toString(16).padStart(6, "0");
        casilla.checked = preferencias.get(nombre) ?? casilla.checked;
        aplicar(casilla, casilla.checked !== capa.visible);
        casilla.onchange = () => {
            aplicar(casilla);
            guardar();
        };
    }
    for (const accion of lista.querySelectorAll("[data-todas]")) {
        accion.onclick = () => {
            for (const casilla of casillas) {
                if (casilla.disabled || casilla.checked === (accion.dataset.todas === "1")) continue;
                casilla.checked = accion.dataset.todas === "1";
                aplicar(casilla);
            }
            guardar();
        };
    }
    boton.onclick = () => {
        lista.hidden = !lista.hidden;
        boton.setAttribute("aria-expanded", String(!lista.hidden));
    };
    return visibles;
}

const porMetro = new Map([["m", 1], ["cm", 100], ["mm", 1000]]);

function prepararUnidad(panel, doc, dibujar) {
    const selector = panel.querySelector("#unidad-cad");
    const aviso = panel.querySelector("#aviso-unidad");
    const original = aviso.textContent;
    const declarada = unidades[doc.header?.$INSUNITS];
    const detectada = selector.dataset.unidad || (declarada && declarada !== "u" ? declarada : "m");
    const clave = "gsp:unidad:" + panel.dataset.contenido;
    if (!porMetro.has(detectada)) selector.add(new Option(detectada, detectada));
    selector.value = detectada;
    try {
        const guardada = localStorage.getItem(clave);
        if (porMetro.has(guardada)) selector.value = guardada;
    } catch {
        // Si se bloquea el almacenamiento se conserva la detección de este plano.
    }

    function actualizarAviso() {
        aviso.textContent = selector.value === detectada ? original :
            "Elegiste " + selector.value + " para el dibujo. La unidad inicial era " + detectada + ". Medimos en metros.";
        aviso.hidden = !aviso.textContent;
    }
    actualizarAviso();
    selector.onchange = () => {
        try {
            if (selector.value === detectada) localStorage.removeItem(clave);
            else localStorage.setItem(clave, selector.value);
        } catch {
            // El cambio sigue activo mientras se mantenga abierta la ficha.
        }
        actualizarAviso();
        dibujar();
    };
    return selector;
}

function prepararMedicion(panel, visor, visibles, comentarios) {
    const modo = panel.querySelector("#medir-cad");
    const cerrar = panel.querySelector("#cerrar-area");
    const borrar = panel.querySelector("#borrar-cad");
    const salida = panel.querySelector("#medida-cad");
    const trazo = panel.querySelector("#trazo-cad");
    const ctx = trazo.getContext("2d");
    const plano = visor.GetCanvas();
    const doc = visor.GetDxf();
    const unidad = prepararUnidad(panel, doc, dibujar);
    const origen = visor.GetOrigin();
    const aPantalla = p => visor.SceneToCanvasCoord(p.x, p.y);
    const vertices = [];
    for (const entidad of doc.entities) {
        if (entidad.hidden || entidad.inPaperSpace) continue;
        for (const p of entidad.vertices ?? []) {
            if (!Number.isFinite(p.x) || !Number.isFinite(p.y)) continue;
            vertices.push({x: p.x - origen.x, y: p.y - origen.y, capa: entidad.layer ?? "0"});
        }
    }
    vertices.sort((a, b) => a.x - b.x);
    const puntos = [];
    let finalizada = false;
    let cursor;
    let inicio;

    function enganchar(evento) {
        const rect = plano.getBoundingClientRect();
        const x = evento.clientX - rect.left, y = evento.clientY - rect.top;
        const punto = visor.CanvasToSceneCoord(x, y);
        let radio = Math.abs(visor.CanvasToSceneCoord(x + 12, y).x - punto.x);
        let elegido = punto;
        let inicio = 0, fin = vertices.length;
        while (inicio < fin) {
            const medio = Math.floor((inicio + fin) / 2);
            if (vertices[medio].x < punto.x - radio) inicio = medio + 1;
            else fin = medio;
        }
        for (let i = inicio; i < vertices.length && vertices[i].x <= punto.x + radio; i++) {
            const candidato = vertices[i];
            if (!visibles.has(candidato.capa)) continue;
            const d = distancia(punto, candidato);
            if (d <= radio) {
                radio = d;
                elegido = candidato;
            }
        }
        return elegido;
    }

    function dibujar() {
        trazo.width = plano.clientWidth;
        trazo.height = plano.clientHeight;
        const area = modo.value === "area";
        const marca = puntos.map(aPantalla);
        if (cursor && !finalizada) marca.push(aPantalla(cursor));
        ctx.strokeStyle = "#41dcff";
        ctx.lineWidth = 2;
        ctx.beginPath();
        for (const p of marca) ctx.lineTo(p.x, p.y);
        if (area && marca.length >= 3) {
            ctx.closePath();
            ctx.fillStyle = "rgba(45,183,244,.18)";
            ctx.fill();
        }
        ctx.stroke();
        for (const p of marca) {
            ctx.beginPath();
            ctx.arc(p.x, p.y, 4, 0, 2 * Math.PI);
            ctx.fillStyle = "#102534";
            ctx.fill();
            ctx.stroke();
        }
        cerrar.hidden = !area || puntos.length < 3 || finalizada;
        borrar.hidden = !puntos.length;
        salida.hidden = !modo.value;
        if (finalizada) {
            const medida = area ? superficie(puntos) : distancia(...puntos);
            const escala = porMetro.get(unidad.value);
            const valor = escala ? medida / (area ? escala ** 2 : escala) : medida;
            salida.textContent = formato.format(valor) + " " + (escala ? "m" : unidad.value) + (area ? "²" : "");
        } else {
            salida.textContent = !puntos.length ? "Marcá el primer punto" :
                area ? "Agregá vértices o volvé al inicio" : "Marcá el segundo punto";
        }
    }

    function limpiar() {
        puntos.length = 0;
        finalizada = false;
        cursor = null;
        plano.style.cursor = modo.value ? "crosshair" : "grab";
        dibujar();
    }

    plano.addEventListener("pointerdown", evento => {
        inicio = {x: evento.clientX, y: evento.clientY};
    });
    plano.addEventListener("pointermove", evento => {
        if (!modo.value || evento.buttons || finalizada) return;
        cursor = enganchar(evento);
        dibujar();
    });
    plano.addEventListener("pointerleave", () => {
        cursor = null;
        dibujar();
    });
    plano.addEventListener("click", evento => {
        if (!inicio || distancia(inicio, {x: evento.clientX, y: evento.clientY}) > 4) return;
        if (comentarios.eligiendo) {
            const punto = enganchar(evento);
            comentarios.fijar({tipo:"plano", x:punto.x + origen.x, y:punto.y + origen.y});
            return;
        }
        if (!modo.value) return;
        if (finalizada) limpiar();
        const punto = enganchar(evento);
        cursor = null;
        if (puntos.length >= 3 && distancia(aPantalla(punto), aPantalla(puntos[0])) <= 12) {
            finalizada = true;
        } else if (!puntos.length || distancia(punto, puntos.at(-1)) > 0) {
            puntos.push(punto);
            finalizada = modo.value === "distancia" && puntos.length === 2;
        }
        dibujar();
    });
    cerrar.onclick = () => {
        finalizada = true;
        dibujar();
    };
    borrar.onclick = limpiar;
    modo.onchange = () => {
        if (modo.value) comentarios.fijar(null);
        limpiar();
    };
    const superficie = panel.querySelector("[data-marcas]");
    const escena = a => ({x:a.x - origen.x, y:a.y - origen.y});
    comentarios.conectar({
        tipo:superficie.dataset.marcas, superficie,
        activar(activo) {
            if (activo) {
                modo.value = "";
                limpiar();
            }
        },
        proyectar: a => aPantalla(escena(a)),
        ir(a) {
            const camara = visor.GetCamera();
            visor.SetView(escena(a), (camara.right - camara.left) / camara.zoom);
            visor.Render();
        },
    });
    for (const evento of ["resized", "viewChanged"]) {
        visor.Subscribe(evento, () => requestAnimationFrame(comentarios.redibujar));
    }
    visor.Subscribe("viewChanged", () => requestAnimationFrame(dibujar));
    visor.Subscribe("resized", dibujar);
    limpiar();
}

async function cargarPlano(panel, visor) {
    let temporal;
    if (panel.querySelector("[data-congelada]")) {
        // La biblioteca descarta la geometría congelada. En la copia de visualización
        // se limpia solo ese bit y las casillas conservan la visibilidad de origen.
        const respuesta = await fetch(panel.dataset.contenido);
        if (!respuesta.ok) throw Error("DXF no disponible");
        const lineas = (await respuesta.text()).split(/\r?\n/);
        let capa = false;
        for (let i = 0; i + 1 < lineas.length; i += 2) {
            const codigo = lineas[i].trim();
            const valor = lineas[i + 1].trim();
            if (codigo === "0") capa = valor === "LAYER";
            if (capa && codigo === "70") lineas[i + 1] = String(Number(valor) & ~1);
        }
        temporal = URL.createObjectURL(new Blob([lineas.join("\n")]));
    }
    try {
        await visor.Load({
            url: temporal ?? panel.dataset.contenido,
            fonts: ["/static/vendor/pdfjs/standard_fonts/LiberationSans-Regular.ttf"],
            workerFactory: () => new Worker(import.meta.url, {type: "module"}),
        });
    } finally {
        if (temporal) URL.revokeObjectURL(temporal);
    }
}

export async function abrirCad(panel, comentarios) {
    const visor = new DxfViewer(panel.querySelector("#lienzo-cad"), {
        autoResize: true, colorCorrection: true, retainParsedDxf: true,
        sceneOptions: {suppressPaperSpace: true},
    });
    if (!visor.HasRenderer()) throw Error("WebGL no disponible");
    try {
        visor.SetClearColor("#161d25");
        await cargarPlano(panel, visor);
        const limites = visor.GetBounds();
        if (!limites) throw Error("Plano sin geometría");
        const origen = visor.GetOrigin();
        function encuadrar() {
            visor.FitView(limites.minX - origen.x, limites.maxX - origen.x,
                         limites.minY - origen.y, limites.maxY - origen.y);
            visor.Render();
        }
        panel.querySelector("#encuadrar-cad").onclick = encuadrar;
        const movil = matchMedia("(max-width: 800px)");
        function cambiarPantalla() {
            panel.querySelector("#capas-cad").hidden = movil.matches;
            panel.querySelector("#ver-capas").setAttribute("aria-expanded", String(!movil.matches));
            const lienzo = panel.querySelector("#lienzo-cad");
            visor.SetSize(lienzo.clientWidth, lienzo.clientHeight);
            encuadrar();
        }
        movil.addEventListener("change", cambiarPantalla);
        for (const boton of panel.querySelectorAll("[data-zoom]")) {
            boton.onclick = () => {
                const camara = visor.GetCamera();
                visor.SetView(camara.position, (camara.right - camara.left) / camara.zoom / Number(boton.dataset.zoom));
                visor.Render();
            };
        }
        prepararMedicion(panel, visor, prepararCapas(panel, visor), comentarios);
        if (movil.matches) cambiarPantalla();
        panel.addEventListener("retirar", () => {
            movil.removeEventListener("change", cambiarPantalla);
            visor.Destroy();
        }, {once: true});
    } catch (error) {
        visor.Destroy();
        throw error;
    }
}

// Conservamos un único control de cámara. El segundo lienzo sólo recibe su proyección.
export async function superponerPlanos(paneles, limpiar) {
    const visores = [];
    let cerrado = false;
    function destruir() {
        if (cerrado) return;
        cerrado = true;
        for (const visor of visores) visor.Destroy();
    }
    limpiar(destruir);
    try {
        for (const panel of paneles) {
            if (cerrado) return;
            const visor = new DxfViewer(panel, {
                autoResize:true, colorCorrection:true, retainParsedDxf:true,
                sceneOptions:{suppressPaperSpace:true},
            });
            if (!visor.HasRenderer()) throw Error("WebGL no disponible");
            visores.push(visor);
            visor.SetClearColor("#000000");
            await cargarPlano(panel, visor);
            if (cerrado) return;
            if (!visor.GetBounds()) throw Error("Plano sin geometría");
        }
        const unidades = visores.map(v => v.GetDxf().header?.$INSUNITS);
        if (unidades.every(Boolean) && unidades[0] !== unidades[1]) {
            destruir();
            return "unidades";
        }
        const [a,b] = visores;
        const oa = a.GetOrigin(), ob = b.GetOrigin();
        function sincronizar() {
            if (cerrado) return;
            const c = a.GetCamera();
            b.SetView({x:c.position.x + (oa.x-ob.x), y:c.position.y + (oa.y-ob.y)},
                (c.right-c.left) / c.zoom);
            b.Render();
        }
        a.Subscribe("viewChanged", sincronizar);
        b.Subscribe("resized", sincronizar);
        const u = a.GetBounds(), v = b.GetBounds();
        a.FitView(Math.min(u.minX,v.minX)-oa.x, Math.max(u.maxX,v.maxX)-oa.x,
                  Math.min(u.minY,v.minY)-oa.y, Math.max(u.maxY,v.maxY)-oa.y);
        a.Render();
        sincronizar();
    } catch (error) {
        destruir();
        throw error;
    }
}
