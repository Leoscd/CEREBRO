import {comentarios} from "./comentarios.js";
import {capaTexto, comparar, prepararResaltado} from "./comparar.js";

const limitar = (valor, minimo, maximo) => Math.min(maximo, Math.max(minimo, valor));
const vista = document.querySelector("#vista-archivo");
const divisor = document.querySelector("#divisor-visor");
const claveAncho = "gsp:ancho-visor";
let ancho = 69;

function ajustarAncho(porcentaje) {
    ancho = limitar(Math.round(porcentaje), 30, 76);
    vista.style.setProperty("--ancho-visor", ancho + "%");
    divisor.setAttribute("aria-valuenow", ancho);
}

function guardarAncho() {
    try {
        localStorage.setItem(claveAncho, String(ancho));
    } catch {
        // El divisor también funciona si el navegador bloquea el almacenamiento.
    }
}

try {
    const recordado = Number.parseFloat(localStorage.getItem(claveAncho));
    if (Number.isFinite(recordado)) ajustarAncho(recordado);
} catch {
    // Se usa el ancho inicial.
}

divisor.addEventListener("pointerdown", (evento) => {
    if (evento.button === 0) divisor.setPointerCapture(evento.pointerId);
});
divisor.addEventListener("pointermove", (evento) => {
    if (!divisor.hasPointerCapture(evento.pointerId)) return;
    const area = vista.getBoundingClientRect();
    ajustarAncho(100 * (evento.clientX - area.left) / area.width);
});
divisor.addEventListener("lostpointercapture", guardarAncho);
divisor.addEventListener("keydown", (evento) => {
    const desplazamiento = {ArrowLeft: -2, ArrowRight: 2}[evento.key];
    if (desplazamiento === undefined) return;
    evento.preventDefault();
    ajustarAncho(ancho + desplazamiento);
    guardarAncho();
});

async function iniciarPdf(visor, { usarFragmento = true } = {}) {
    const buscar = id => visor.querySelector("#" + id);
    const superficie = buscar("pagina-pdf");
    const estado = buscar("estado-pdf");
    const anterior = buscar("pagina-anterior");
    const siguiente = buscar("pagina-siguiente");
    const numero = buscar("numero-pagina");
    const acercar = buscar("acercar");
    const alejar = buscar("alejar");
    const desdeFragmento = () => usarFragmento && Number(new URLSearchParams(location.hash.slice(1)).get("page")) || 1;
    let zoom = 1;
    let pagina = 1;
    let renderActual;
    let solicitud = 0;
    let documento;
    let pdfjs;
    let carga;
    let observador;
    let retirado = false;
    const cambiarPagina = () => irPagina(desdeFragmento(), false);
    visor.addEventListener("retirar", () => {
        retirado = true;
        solicitud += 1;
        renderActual?.cancel();
        observador?.disconnect();
        window.removeEventListener("hashchange", cambiarPagina);
        void carga?.destroy().catch(() => {});
    }, { once: true });

    async function dibujar() {
        const turno = ++solicitud;
        renderActual?.cancel();
        try {
            const hoja = await documento.getPage(pagina);
            if (turno !== solicitud) return;
            const base = hoja.getViewport({scale: 1});
            const anchoDisponible = Math.max(160, superficie.clientWidth - 24);
            const plano = hoja.getViewport({scale: zoom * anchoDisponible / base.width});
            // Acota la memoria incluso para planos con proporciones extremas.
            const pixeles = Math.min(devicePixelRatio || 1, 2, Math.sqrt(12_000_000 / (plano.width * plano.height)));
            const lienzo = document.createElement("canvas");
            lienzo.width = Math.max(1, Math.ceil(plano.width * pixeles));
            lienzo.height = Math.max(1, Math.ceil(plano.height * pixeles));
            lienzo.style.width = plano.width + "px";
            lienzo.style.height = plano.height + "px";
            lienzo.setAttribute("aria-label", "Página " + pagina + " del PDF");
            renderActual = hoja.render({
                canvas: lienzo, viewport: plano, transform: [pixeles, 0, 0, pixeles, 0, 0],
            });
            await renderActual.promise;
            if (turno !== solicitud) return;
            const hojaPdf = document.createElement("div");
            hojaPdf.className = "hoja-pdf";
            hojaPdf.append(lienzo);
            superficie.replaceChildren(hojaPdf);
            if (usarFragmento) comentarios.plano2d(hojaPdf, lienzo, pagina, irPagina);
            estado.hidden = true;
            if (usarFragmento) {
                const boton = buscar("resaltar");
                if (!boton) return;
                boton.disabled = true;
                const capa = await capaTexto(hojaPdf, hoja, plano, pdfjs).catch(() => null);
                if (turno === solicitud) prepararResaltado(boton, capa, pagina, estado, comentarios);
            }
        } catch (error) {
            if (turno !== solicitud || error.name === "RenderingCancelledException") return;
            estado.textContent = "No se pudo mostrar esta página.";
            estado.hidden = false;
        }
    }

    function irPagina(destino, actualizarFragmento = true) {
        pagina = limitar(Math.trunc(destino) || 1, 1, documento.numPages);
        numero.value = pagina;
        anterior.disabled = pagina === 1;
        siguiente.disabled = pagina === documento.numPages;
        if (usarFragmento && actualizarFragmento) history.replaceState(null, "", "#page=" + pagina);
        dibujar();
    }

    function ajustarZoom(incremento) {
        zoom = limitar(zoom + incremento, 0.5, 3);
        alejar.disabled = zoom === 0.5;
        acercar.disabled = zoom === 3;
        dibujar();
    }

    try {
        pdfjs = await import(visor.dataset.biblioteca);
        if (retirado) return;
        const directorio = new URL(".", new URL(visor.dataset.biblioteca, location.origin));
        pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdf.worker.mjs", directorio).href;
        carga = pdfjs.getDocument({
            url: visor.dataset.contenido,
            cMapUrl: new URL("cmaps/", directorio).href,
            cMapPacked: true,
            standardFontDataUrl: new URL("standard_fonts/", directorio).href,
            wasmUrl: new URL("wasm/", directorio).href,
            iccUrl: new URL("iccs/", directorio).href,
            isEvalSupported: false,
        });
        documento = await carga.promise;
    } catch {
        if (!retirado) estado.textContent = usarFragmento
            ? "No se pudo abrir el PDF. Podés descargarlo desde el historial."
            : "No se pudo abrir el PDF de la lámina.";
        return;
    }
    if (retirado) return;
    numero.max = documento.numPages;
    numero.disabled = false;
    acercar.disabled = false;
    alejar.disabled = false;
    buscar("total-paginas").textContent = "de " + documento.numPages;
    anterior.addEventListener("click", () => irPagina(pagina - 1));
    siguiente.addEventListener("click", () => irPagina(pagina + 1));
    numero.addEventListener("change", () => irPagina(Number(numero.value)));
    acercar.addEventListener("click", () => ajustarZoom(0.25));
    alejar.addEventListener("click", () => ajustarZoom(-0.25));
    if (usarFragmento) window.addEventListener("hashchange", cambiarPagina);
    let ultimoAncho = superficie.clientWidth;
    observador = new ResizeObserver(() => {
        const actual = superficie.clientWidth;
        if (actual === ultimoAncho) return;
        ultimoAncho = actual;
        dibujar();
    });
    observador.observe(superficie);
    irPagina(desdeFragmento(), false);
}

function iniciarImagen(visor) {
    const imagen = visor.querySelector("img");
    const acercar = document.querySelector("#acercar");
    const alejar = document.querySelector("#alejar");
    let zoom = 1;
    let x = 0;
    let y = 0;
    let origen;

    function dibujarImagen() {
        const limiteX = (zoom - 1) * visor.clientWidth / 2;
        const limiteY = (zoom - 1) * visor.clientHeight / 2;
        x = limitar(x, -limiteX, limiteX);
        y = limitar(y, -limiteY, limiteY);
        imagen.style.transform = "translate(" + x + "px, " + y + "px) scale(" + zoom + ")";
        comentarios.redibujar();
        visor.classList.toggle("ampliada", zoom > 1);
        alejar.disabled = zoom === 1;
        acercar.disabled = zoom === 4;
    }

    function ajustarZoom(valor) {
        zoom = limitar(valor, 1, 4);
        dibujarImagen();
    }

    acercar.addEventListener("click", () => ajustarZoom(zoom + 0.5));
    alejar.addEventListener("click", () => ajustarZoom(zoom - 0.5));
    document.querySelector("#restablecer").addEventListener("click", () => ajustarZoom(1));
    visor.addEventListener("pointerdown", (evento) => {
        if (zoom === 1 || evento.button !== 0 || comentarios.eligiendo || evento.target.closest(".marca")) return;
        origen = {x: evento.clientX - x, y: evento.clientY - y};
        visor.setPointerCapture(evento.pointerId);
    });
    visor.addEventListener("pointermove", (evento) => {
        if (!origen || !visor.hasPointerCapture(evento.pointerId)) return;
        x = evento.clientX - origen.x;
        y = evento.clientY - origen.y;
        dibujarImagen();
    });
    visor.addEventListener("lostpointercapture", () => { origen = undefined; });
}

// El primer bloque de un GLB 2 es su único documento JSON.
async function leerGltf(archivo, extension) {
    if (extension === "gltf") return JSON.parse(await archivo.text());
    const cabecera = new DataView(await archivo.slice(0, 20).arrayBuffer());
    const longitud = cabecera.getUint32(12, true);
    if (cabecera.getUint32(4, true) !== 2 || cabecera.getUint32(8, true) !== archivo.size ||
        cabecera.getUint32(16, true) !== 0x4e4f534a || 20 + longitud > archivo.size) {
        throw new Error("GLB inválido");
    }
    for (let pos = 20 + longitud; pos < archivo.size;) {
        const bloque = new DataView(await archivo.slice(pos, pos + 8).arrayBuffer());
        pos += 8 + bloque.getUint32(0, true);
        if (bloque.getUint32(4, true) === 0x4e4f534a || pos > archivo.size) throw new Error("GLB inválido");
    }
    return JSON.parse(await archivo.slice(20, 20 + longitud).text());
}

async function iniciarModelo3d(contenedor) {
    const estado = contenedor.querySelector("#estado-modelo");
    const encuadrar = contenedor.querySelector("#encuadrar-modelo");
    const superficie = contenedor.querySelector(".superficie-modelo");
    const fallo = () => { estado.textContent = "No se pudo mostrar el modelo. Podés descargar el original."; };
    try {
        const respuesta = await fetch(contenedor.dataset.contenido, {credentials: "same-origin"});
        if (!respuesta.ok) throw new Error("Contenido no disponible");
        const archivo = new File([await respuesta.blob()], contenedor.dataset.nombre);
        const extension = archivo.name.split(".").pop().toLowerCase();
        if (extension === "gltf" || extension === "glb") {
            const gltf = await leerGltf(archivo, extension);
            const recursos = [...(gltf.buffers || []), ...(gltf.images || [])];
            if (recursos.some(({uri}) => uri !== undefined && !uri.startsWith("data:"))) {
                estado.textContent = "Subí el modelo como GLB o glTF embebido";
                return;
            }
            if (gltf.extensionsRequired?.includes("KHR_draco_mesh_compression")) {
                estado.textContent = "Exportá el modelo sin compresión Draco.";
                return;
            }
        }
        const cargador = new OV.ThreeModelLoader();
        const visor = new OV.Viewer();
        visor.Init(superficie.querySelector("canvas"));
        // Fondo del marco según el tema, sin modificar los materiales del modelo.
        const fondo = () => {
            const [r, g, b] = getComputedStyle(superficie).backgroundColor.match(/\d+/g).map(Number);
            visor.SetBackgroundColor({r, g, b, a: 255});
        };
        fondo();
        superficie.addEventListener("tema", fondo);
        const ajustar = () => visor.Resize(superficie.clientWidth, superficie.clientHeight);
        ajustar();
        new ResizeObserver(ajustar).observe(superficie);
        cargador.LoadModel(OV.InputFilesFromFileObjects([archivo]), new OV.ImportSettings(), {
            onLoadStart() {},
            onFileListProgress() {},
            onFileLoadProgress() {},
            onImportStart() { estado.textContent = "Leyendo la geometría…"; },
            onVisualizationStart() { estado.textContent = "Dibujando el modelo…"; },
            onTextureLoaded() { visor.Render(); },
            onLoadError: fallo,
            onModelFinished(resultado, objeto) {
                visor.SetMainObject(objeto);
                const esfera = visor.GetBoundingSphere(() => true);
                visor.AdjustClippingPlanesToSphere(esfera);
                visor.SetUpVector(OV.Direction.Y, false);
                visor.FitSphereToWindow(esfera, false);
                encuadrar.addEventListener("click", () => visor.FitSphereToWindow(esfera, true));
                encuadrar.disabled = false;
                estado.hidden = true;
            },
        });
    } catch {
        fallo();
    }
}

async function iniciarIfc(contenedor) {
    try {
        const { abrirIfc } = await import(contenedor.dataset.biblioteca);
        return await abrirIfc(contenedor, comentarios);
    } catch (error) {
        console.error(error);
        const estado = contenedor.querySelector("#estado-modelo");
        estado.textContent = "No se pudo mostrar el IFC. Podés descargar el archivo.";
    }
}

function iniciarLaminas(zona) {
    if (!zona) return;
    const botones = [...zona.querySelectorAll("[data-pdf]")];
    const destino = zona.querySelector("#visor-lamina");
    const plantilla = zona.querySelector("#plantilla-lamina");
    function mostrar(boton) {
        if (!boton || boton.getAttribute("aria-pressed") === "true") return;
        for (const opcion of botones) {
            opcion.setAttribute("aria-pressed", String(opcion === boton));
            opcion.classList.toggle("activo-3d", opcion === boton);
        }
        destino.firstElementChild?.dispatchEvent(new Event("retirar"));
        const visor = plantilla.content.firstElementChild.cloneNode(true);
        visor.dataset.contenido = boton.dataset.pdf;
        destino.replaceChildren(visor);
        void iniciarPdf(visor, { usarFragmento: false });
    }
    for (const boton of botones) boton.onclick = () => mostrar(boton);
    return () => mostrar(botones[0]);
}

function iniciarModos(selector, modelo) {
    const modeloPosicion = document.createComment("Visor de modelo");
    const laminas = document.querySelector("#zona-laminas");
    const resumen = document.querySelector("#resumen-modelo");
    const documento = document.querySelector("#archivo-sin-vista");
    const primeraLamina = iniciarLaminas(laminas);
    const opcionPlano = selector.querySelector('option[value="plano"]');
    const atajo = modelo?.querySelector("#ir-plantas");
    let carga;
    let abierto;
    if (atajo) atajo.onclick = () => {
        selector.value = opcionPlano.disabled ? "laminas" : "plano";
        void mostrarModo();
    };

    async function mostrarModo() {
        const modo = selector.value;
        const verLaminas = modo === "laminas";
        comentarios.suspender(verLaminas);
        selector.disabled = true;
        try {
            if (abierto) await abierto.mostrarPlantas(modo === "plano");
            if (modelo && verLaminas && modelo.isConnected) modelo.replaceWith(modeloPosicion);
            if (!verLaminas) modeloPosicion.replaceWith(modelo ?? "");
            if (resumen) resumen.hidden = modo !== "modelo";
            if (documento) documento.hidden = verLaminas;
            if (laminas) laminas.hidden = !verLaminas;
            if (verLaminas) {
                history.replaceState(null, "", "#laminas");
                primeraLamina?.();
            } else {
                if (location.hash === "#laminas") history.replaceState(null, "", location.pathname + location.search);
                if (modelo && !abierto) {
                    carga ??= iniciarIfc(modelo);
                    abierto = await carga;
                    if (opcionPlano) opcionPlano.disabled = !abierto?.pisos.length;
                    if (atajo) atajo.disabled = opcionPlano.disabled && !laminas;
                }
            }
        } finally {
            selector.disabled = false;
        }
    }
    selector.onchange = () => void mostrarModo();
    if (laminas && (location.hash === "#laminas" || (!modelo && laminas.querySelector("[data-pdf]")))) {
        selector.value = "laminas";
    }
    void mostrarModo();
}

const limiteCad = 25 * 1024 ** 2;
async function iniciarCad(panel, respaldo) {
    const estado = document.querySelector("#estado-cad");
    const botones = respaldo.previousElementSibling;
    function mostrarRespaldo() {
        comentarios.suspender(true);
        panel.dispatchEvent(new Event("retirar"));
        panel.hidden = true;
        botones.hidden = respaldo.hidden = estado.hidden = false;
        estado.textContent = "No se pudo abrir el plano interactivo. Estás viendo la vista previa SVG.";
    }
    try {
        // El visor conserva las entidades para el enganche y la geometría para WebGL.
        if (Number(panel.dataset.bytes) > limiteCad) throw Error("Plano demasiado grande");
        const {abrirCad} = await import(panel.dataset.biblioteca);
        if (!panel.isConnected) return;
        botones.hidden = respaldo.hidden = true;
        panel.inert = true;
        panel.hidden = false;
        await abrirCad(panel, comentarios);
        const lienzo = panel.querySelector("#lienzo-cad canvas");
        if (!panel.isConnected || lienzo.getContext("webgl2")?.isContextLost()) {
            mostrarRespaldo();
            return;
        }
        lienzo.addEventListener("webglcontextlost", mostrarRespaldo, {once: true});
        panel.inert = false;
        estado.hidden = true;
    } catch {
        mostrarRespaldo();
    }
}

function iniciarVisor() {
    comentarios.reiniciar();
    comparar(comentarios, limiteCad);
    const pdf = document.querySelector("#visor-pdf");
    const configOffice = document.querySelector("#config-onlyoffice");
    if (configOffice) {
        try {
            new window.DocsAPI.DocEditor("visor-onlyoffice", JSON.parse(configOffice.textContent));
        } catch {
            document.querySelector("#visor-onlyoffice").textContent = "No se pudo abrir ONLYOFFICE. Podés descargar el archivo.";
        }
    }
    if (pdf) iniciarPdf(pdf);
    const imagen = document.querySelector("#visor-imagen");
    if (imagen) iniciarImagen(imagen);
    const cad = document.querySelector("#visor-cad");
    if (imagen && !cad && !imagen.querySelector("img").src.endsWith("/vista.svg")) {
        comentarios.plano2d(imagen, imagen.querySelector("img"));
    }
    if (cad) void iniciarCad(cad, imagen);
    const modelo = document.querySelector("#visor-modelo3d");
    const modos = document.querySelector("#selector-modos");
    if (modos) iniciarModos(modos, modelo);
    else if (modelo?.dataset.biblioteca) void iniciarIfc(modelo);
    else if (modelo) void iniciarModelo3d(modelo);
}
iniciarVisor();

const tabs = [...vista.querySelectorAll('[role="tab"]')];
// La misma tarjeta (y su bloqueo al decidir) se comparte con IA.
function ubicarAprobaciones(tab) {
    const tarjetas = document.querySelector("#sesion-aprobaciones");
    if (!tarjetas) return;
    if (tab.id === "tab-ia") document.querySelector("#panel-agente").before(tarjetas);
    else document.querySelector("#sesion-pedido").after(tarjetas);
}
ubicarAprobaciones(tabs[0]);

function seleccionar(tab) {
    ubicarAprobaciones(tab);
    for (const boton of tabs) {
        const activo = boton === tab;
        boton.setAttribute("aria-selected", String(activo));
        boton.tabIndex = activo ? 0 : -1;
        document.getElementById(boton.getAttribute("aria-controls")).hidden = !activo;
    }
    tab.focus();
}
tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => seleccionar(tab));
    tab.addEventListener("keydown", evento => {
        const destinos = {ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: tabs.length - 1};
        if (!Object.hasOwn(destinos, evento.key)) return;
        evento.preventDefault();
        seleccionar(tabs[(destinos[evento.key] + tabs.length) % tabs.length]);
    });
});

const plegar = document.querySelector("#plegar");
function abrirComentarios() {
    if (location.hash === "#comentarios") seleccionar(document.querySelector("#tab-comentarios"));
}
abrirComentarios();
window.addEventListener("hashchange", abrirComentarios);
plegar.addEventListener("click", () => {
    const cerrado = vista.classList.toggle("plegado");
    plegar.setAttribute("aria-expanded", String(!cerrado));
    plegar.textContent = cerrado ? "Ver panel" : "Ocultar panel";
});
const tema = document.querySelector("#tema-archivo");
tema.addEventListener("click", () => {
    tema.textContent = document.body.classList.toggle("archivo-claro") ? "Oscuro" : "Claro";
    document.querySelector(".superficie-modelo")?.dispatchEvent(new Event("tema"));
});

const pedido = document.querySelector("#pedido-archivo");
const sesion = document.querySelector("#panel-sesion");
pedido?.addEventListener("submit", async evento => {
    evento.preventDefault();
    const boton = pedido.querySelector("button");
    if (boton.disabled) return;
    boton.disabled = true;
    const alerta = pedido.querySelector('[role="alert"]');
    alerta.textContent = "";
    try {
        const datos = new FormData(pedido);
        const r = await fetch(pedido.action, {
            method: "POST", body: datos, headers: {Accept: "application/json", "X-CSRF": datos.get("csrf")},
        });
        const res = await r.json();
        if (!r.ok || !res.ruta) throw Error(typeof res.detail === "string" ? res.detail : "Revisá el pedido y la PC.");
        sesion.dataset.ruta = res.ruta;
        sesion.dataset.estado = "pendiente";
        sesion.hidden = false;
        document.querySelector("#sin-sesion").hidden = true;
        document.querySelector("#sesion-pedido").textContent = datos.get("pedido");
        document.querySelector("#sesion-eventos").replaceChildren();
        document.querySelector("#sesion-accion-error").hidden = true;
        document.querySelector("#sesion-estado").textContent = "Pendiente";
        pedido.reset();
        seleccionar(document.querySelector("#tab-sesion"));
        sesion.dispatchEvent(new Event("iniciar"));
    } catch (error) {
        alerta.textContent = error instanceof SyntaxError ? "Volvé a iniciar sesión." : error.message;
        boton.disabled = false;
    }
});

sesion?.addEventListener("finalizada", async evento => {
    const version = evento.detail.version_archivo;
    try {
        if (!version || version === Number(document.querySelector("#version-actual").dataset.numero)) return;
        const r = await fetch(location.href, {cache: "no-store"});
        if (!r.ok || r.redirected) throw Error();
        const nueva = new DOMParser().parseFromString(await r.text(), "text/html");
        document.querySelector("#visor-pdf")?.dispatchEvent(new Event("retirar"));
        document.querySelector("#visor-cad")?.dispatchEvent(new Event("retirar"));
        for (const selector of ["#version-actual", "#modo-archivo", "#zona-versiones", ".vista-archivo-visor"]) {
            const nodo = document.querySelector(selector);
            const otro = nueva.querySelector(selector);
            otro.hidden = nodo.hidden;
            nodo.replaceWith(otro);
        }
        iniciarVisor();
    } catch {
        const error = document.querySelector("#sesion-accion-error");
        error.textContent = "Hay una versión nueva. Actualizá la pantalla para verla.";
        error.hidden = false;
    } finally {
        if (pedido) pedido.querySelector("button").disabled = false;
    }
});
