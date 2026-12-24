function elemento(tipo, clase, texto) {
    const el = document.createElement(tipo);
    el.className = clase;
    if (texto) el.textContent = texto;
    return el;
}

export async function capaTexto(hoja, pagina, viewport, pdfjs) {
    const container = elemento("div", "texto-pdf");
    container.style.setProperty("--total-scale-factor", viewport.scale * viewport.userUnit);
    hoja.append(container);
    const capa = new pdfjs.TextLayer({container, viewport, textContentSource:pagina.streamTextContent()});
    await capa.render();
    return container;
}

export function prepararResaltado(boton, capa, pagina, estado, comentarios) {
    boton.disabled = false;
    boton.onmousedown = e => e.preventDefault();
    boton.onclick = () => {
        let aviso = "Seleccioná texto de la página antes de resaltar.";
        const seleccion = getSelection();
        if (!capa?.textContent.trim()) aviso = "Esta página no tiene texto seleccionable.";
        else if (!seleccion.isCollapsed && capa.contains(seleccion.anchorNode) && capa.contains(seleccion.focusNode)) {
            const caja = capa.parentElement.getBoundingClientRect();
            const fraccion = v => Math.min(1, Math.max(0, v));
            const rects = [];
            for (const r of seleccion.getRangeAt(0).getClientRects()) {
                const x = fraccion((r.left - caja.left) / caja.width);
                const y = fraccion((r.top - caja.top) / caja.height);
                const w = fraccion((r.right - caja.left) / caja.width) - x;
                const h = fraccion((r.bottom - caja.top) / caja.height) - y;
                if (w > 0 && h > 0) rects.push([x,y,w,h]);
            }
            if (rects.length && rects.length <= 50) {
                estado.hidden = true;
                seleccion.removeAllRanges();
                comentarios.fijar({tipo:"pdf", pagina, rects});
                return;
            }
            aviso = "Elegí un fragmento más corto, de hasta 50 rectángulos.";
        }
        estado.textContent = aviso;
        estado.hidden = false;
    };
}

function palabras(capa) {
    const lista = [];
    for (const span of capa.querySelectorAll('span[role="presentation"]')) {
        for (const m of span.textContent.matchAll(/\S+/gu)) {
            lista.push({texto:m[0], inicio:m.index, span});
            if (lista.length > 5000) return lista;
        }
    }
    return lista;
}

// Subsecuencia común más larga. Dos filas de longitudes y un byte por dirección.
function diferencias(a, b) {
    const pasos = new Uint8Array(a.length * b.length);
    let arriba = new Uint16Array(b.length + 1), fila = arriba.slice();
    for (let i = 0; i < a.length; i++) {
        for (let j = 0; j < b.length; j++) {
            const k = i*b.length+j;
            if (a[i].texto === b[j].texto) fila[j+1] = arriba[j]+1;
            else if (arriba[j+1] >= fila[j]) {
                pasos[k] = 1;
                fila[j+1] = arriba[j+1];
            } else {
                pasos[k] = 2;
                fila[j+1] = fila[j];
            }
        }
        [arriba, fila] = [fila, arriba];
    }
    let i = a.length, j = b.length;
    while (i && j) {
        const paso = pasos[(i-1)*b.length+j-1];
        if (paso === 1) i--;
        else if (paso === 2) j--;
        else {
            a[--i].igual = true;
            b[--j].igual = true;
        }
    }
    for (const lista of [a,b]) {
        // Desde el final para que los índices previos sigan apuntando al primer nodo de texto.
        for (const palabra of lista.reverse()) {
            if (palabra.igual) continue;
            const rango = document.createRange();
            rango.setStart(palabra.span.firstChild, palabra.inicio);
            rango.setEnd(palabra.span.firstChild, palabra.inicio + palabra.texto.length);
            rango.surroundContents(document.createElement("mark"));
        }
    }
}

function boton(texto, accion) {
    const el = elemento("button", "btn small", texto);
    el.type = "button";
    el.onclick = accion;
    return el;
}

function sincronizar(lados) {
    lados.forEach((lado, i) => {
        lado.onscroll = () => {
            const otro = lados[1-i];
            if (lado.scrollLeft !== otro.scrollLeft) otro.scrollLeft = lado.scrollLeft;
            if (lado.scrollTop !== otro.scrollTop) otro.scrollTop = lado.scrollTop;
        };
    });
}

async function compararPdf(ctx) {
    const {zona, barra, aviso, versiones, ruta, limpiar} = ctx;
    const pdfjs = await import("/static/vendor/pdfjs/pdf.mjs");
    const dir = new URL("/static/vendor/pdfjs/",location.origin).href;
    pdfjs.GlobalWorkerOptions.workerSrc = dir + "pdf.worker.mjs";
    const cargas = versiones.map(n => pdfjs.getDocument({url:ruta(n,"vista.pdf"), isEvalSupported:false,
        cMapUrl:dir+"cmaps/", cMapPacked:true, standardFontDataUrl:dir+"standard_fonts/", wasmUrl:dir+"wasm/"}));
    limpiar(() => cargas.forEach(c => void c.destroy()));
    const docs = await Promise.all(cargas.map(c => c.promise));
    const total = Math.max(...docs.map(doc => doc.numPages));
    const distintas = docs[0].numPages !== docs[1].numPages;
    const lados = versiones.map((n,i) => {
        const panel = elemento("section", "lado-pdf");
        panel.append(elemento("strong", "", "v"+n+(i ? " · Agregado" : " · Quitado")));
        const lado = elemento("div","hojas");
        panel.append(lado);
        zona.append(panel);
        return lado;
    });
    sincronizar(lados);
    let numero = 1, zoom = 1, turno = 0;
    const pagina = elemento("span","");
    const previo = boton("Anterior", () => cambiar(-1));
    const siguiente = boton("Siguiente", () => cambiar(1));
    barra.append(previo,pagina,siguiente,boton("−",()=>ampliar(-.25)),boton("+",()=>ampliar(.25)));
    function cambiar(delta) {
        numero = Math.min(total, Math.max(1, numero+delta));
        lados.forEach(el => el.scrollTo(0,0));
        void dibujar();
    }
    function ampliar(delta) {
        zoom = Math.min(3, Math.max(.5, zoom+delta));
        void dibujar();
    }
    async function dibujar() {
        const id = ++turno;
        const num = numero;
        pagina.textContent = "Página "+num+" de "+total;
        previo.disabled = num === 1;
        siguiente.disabled = num === total;
        aviso.textContent = "Comparando…";
        try {
            const capas = await Promise.all(docs.map(async (doc, i) => {
                if (num > doc.numPages) {
                    lados[i].replaceChildren("Sin página en esta versión.");
                    return null;
                }
                const pg = await doc.getPage(num);
                if (id !== turno) return null;
                const escala = zoom * Math.max(150,lados[0].clientWidth-16) / pg.getViewport({scale:1}).width;
                const vp = pg.getViewport({scale:escala});
                const hoja = elemento("div","hoja-pdf");
                const canvas = document.createElement("canvas");
                const factor = Math.min(2,Math.sqrt(6000000/(vp.width*vp.height)));
                canvas.width = Math.ceil(vp.width*factor);
                canvas.height = Math.ceil(vp.height*factor);
                canvas.style.width = vp.width+"px";
                canvas.style.height = vp.height+"px";
                hoja.append(canvas);
                const capa = await capaTexto(hoja, pg, vp, pdfjs);
                await pg.render({canvas,viewport:vp,transform:[factor,0,0,factor,0,0]}).promise;
                if (id === turno) lados[i].replaceChildren(hoja);
                return palabras(capa);
            }));
            if (id !== turno) return;
            let mensaje = distintas ? "Las versiones tienen distinta cantidad de páginas. " : "";
            if (capas.some(c => !c?.length)) mensaje += "No se comparó esta página porque falta texto.";
            else if (capas.some(c => c.length > 5000)) mensaje += "No se comparó esta página porque supera 5.000 palabras.";
            else {
                diferencias(...capas);
                mensaje += zona.querySelector("mark") ? "Cambios marcados en la página." : "Sin cambios de texto.";
            }
            aviso.textContent = mensaje;
        } catch {
            if (id === turno) aviso.textContent = "No se pudo comparar esta página.";
        }
    }
    const ancho = new ResizeObserver(dibujar);
    ancho.observe(lados[0]);
    limpiar(() => { turno++; ancho.disconnect(); });
}

function deslizador({barra, versiones}, capas, plano) {
    const control = elemento("input", "opacidad");
    control.type = "range";
    control.value = 50;
    control.setAttribute("aria-label","Mezcla entre versiones");
    function mezclar() {
        const t = Number(control.value) / 100;
        capas[0].style.opacity = plano ? Math.min(1,2*(1-t)) : 1-t;
        capas[1].style.opacity = plano ? Math.min(1,2*t) : t;
        control.setAttribute("aria-valuetext", "v"+versiones[0]+" a v"+versiones[1]+", "+control.value+" %");
    }
    control.oninput = mezclar;
    barra.append(elemento("strong",plano ? "azul-cad" : "", "v"+versiones[0]), control,
                 elemento("strong",plano ? "rojo-cad" : "", "v"+versiones[1]));
    mezclar();
}

async function compararImagenes(ctx) {
    const {versiones, zona, ruta, aviso} = ctx;
    const fotos = versiones.map(n => {
        const img = new Image();
        img.alt = "Versión "+n;
        img.src = ruta(n,"contenido");
        return img;
    });
    await Promise.all(fotos.map(img => img.decode()));
    const medidas = fotos.map(img => img.naturalWidth+" × "+img.naturalHeight);
    aviso.textContent = medidas[0] === medidas[1] ? "Misma escala, "+medidas[0]+" px." :
        "Tamaños distintos. "+medidas.map((m,i)=> "v"+versiones[i]+" de "+m+" px").join(" y ")+".";
    const pila = elemento("div","fotos-superpuestas");
    pila.append(...fotos);
    zona.append(pila);
    deslizador(ctx, fotos, false);
}

async function compararPlanos(ctx, opciones, biblioteca, limite) {
    const {versiones, zona, ruta, aviso, limpiar} = ctx;
    function respaldo(motivo) {
        aviso.textContent = motivo+" Se muestran los SVG por separado.";
        zona.replaceChildren();
        for (const n of versiones) {
            const panel = elemento("section","lado-pdf");
            const img = new Image();
            img.alt = "Vista previa v"+n;
            img.src = ruta(n,"vista.svg");
            panel.append(elemento("strong","","v"+n),img);
            zona.append(panel);
        }
    }
    const unidades = opciones.map(op => op.dataset.unidad);
    const distintas = "Los planos declaran unidades distintas.";
    if (unidades.every(Boolean) && unidades[0] !== unidades[1]) return respaldo(distintas);
    if (opciones.some(op => Number(op.dataset.bytes) > limite)) return respaldo("Un DXF supera los 25 MiB.");
    const pila = elemento("div","planos-superpuestos");
    const capas = versiones.map(n => {
        const panel = elemento("div","");
        panel.dataset.contenido = ruta(n,"vista.dxf");
        pila.append(panel);
        return panel;
    });
    zona.append(pila);
    try {
        const {superponerPlanos} = await import(biblioteca);
        if (!zona.isConnected) return;
        if (await superponerPlanos(capas, limpiar) === "unidades") return respaldo(distintas);
        aviso.textContent = "Coordenadas del dibujo. Mové el control a cada extremo para aislar una versión.";
        deslizador(ctx, capas, true);
    } catch {
        respaldo("No se pudieron cargar ambos planos con WebGL.");
    }
}

export function comparar(comentarios, limiteCad) {
    const form = document.querySelector("#comparar-versiones");
    if (!form) return;
    const vista = document.querySelector(".vista-archivo-visor");
    let cerrar;
    form.onsubmit = async evento => {
        evento.preventDefault();
        cerrar?.();
        const opciones = [...form.querySelectorAll("select")].map(el => el.selectedOptions[0]);
        const versiones = opciones.map(el => el.value);
        const espacio = elemento("section", "comparacion");
        const barra = elemento("div","herramientas-visor");
        const aviso = elemento("p","muted","Cargando versiones…");
        aviso.setAttribute("role","status");
        const zona = elemento("div","par-versiones");
        const tareas = [];
        cerrar = () => {
            tareas.forEach(fn => fn());
            espacio.remove();
            vista.style.display = "";
            comentarios.suspender(false);
            cerrar = null;
        };
        barra.append(boton("Volver", cerrar));
        espacio.append(barra,aviso,zona);
        vista.style.display = "none";
        vista.before(espacio);
        comentarios.suspender(true);
        if (versiones[0] === versiones[1]) {
            aviso.textContent = "Elegí dos versiones distintas.";
            return;
        }
        const ctx = {zona, barra, aviso, versiones, ruta:(n,tipo)=>form.dataset.base+n+"/"+tipo,
            limpiar:fn=>espacio.isConnected ? tareas.push(fn) : fn()};
        try {
            if (form.dataset.tipo === "plano") await compararPlanos(ctx, opciones, form.dataset.biblioteca, limiteCad);
            else if (form.dataset.tipo === "imagen") await compararImagenes(ctx);
            else await compararPdf(ctx);
        } catch {
            aviso.textContent = "No se pudieron abrir las versiones.";
        }
    };
}
