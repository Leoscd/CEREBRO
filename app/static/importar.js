async function enviar(form, archivo) {
    const datos = new FormData();
    datos.set("carpeta_id", form.elements.carpeta_id.value);
    datos.set("ruta", archivo.webkitRelativePath);
    datos.set("archivo", archivo, archivo.name);
    const respuesta = await fetch(form.action, {
        method: "POST", headers: {"X-CSRF": form.elements.csrf.value}, body: datos,
    });
    const resultado = await respuesta.json().catch(() => ({}));
    if (!respuesta.ok || !resultado.estado) {
        throw new Error(resultado.detail || (respuesta.status === 413 ?
            "El archivo supera el tamaño permitido" : "No se pudo confirmar la subida"));
    }
    return resultado.estado;
}

document.addEventListener("change", async evento => {
    const entrada = evento.target;
    if (!entrada.matches(".importar input[type=file]") || !entrada.files.length) return;
    const form = entrada.form;
    const barra = form.querySelector("progress");
    const salida = form.querySelector("output");
    const rechazos = form.querySelector(".rechazos");
    const totales = {importado: 0, version: 0, igual: 0, omitido: 0};
    entrada.disabled = true;
    rechazos.replaceChildren();
    barra.max = entrada.files.length;
    barra.value = 0;
    barra.hidden = false;
    for (const archivo of entrada.files) {
        salida.textContent = `Archivo ${barra.value + 1} de ${barra.max} · ${archivo.webkitRelativePath}`;
        try {
            const estado = await enviar(form, archivo);
            totales[estado]++;
        } catch (error) {
            const item = document.createElement("li");
            item.textContent = archivo.webkitRelativePath + " — " + error.message;
            rechazos.append(item);
        }
        barra.value++;
    }
    salida.textContent = `Importados: ${totales.importado} · Versiones nuevas: ${totales.version} · ` +
        `Iguales: ${totales.igual} · Omitidos: ${totales.omitido} · Rechazados: ${rechazos.childElementCount}`;
    if (totales.importado || totales.version) {
        const seccion = form.closest("section");
        try {
            const respuesta = await fetch(location.href, {cache: "no-store"});
            const ficha = new DOMParser().parseFromString(await respuesta.text(), "text/html");
            const nueva = ficha.getElementById(seccion.id);
            nueva.querySelector(".importar").replaceWith(form);
            seccion.replaceWith(nueva);
        } catch {
            salida.textContent += " · Recargá para actualizar el árbol.";
        }
    }
    entrada.value = "";
    entrada.disabled = false;
});
