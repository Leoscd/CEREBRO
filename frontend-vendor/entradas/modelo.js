import { Classifier, Clipper, Components, FragmentsManager, Hider, IfcLoader, OrthoPerspectiveCamera, Raycasters,
  SimpleScene, Views, Worlds } from "@thatopen/components";
import { AreaMeasurement, ClipStyler, Highlighter, LengthMeasurement, Line, RendererWith2D } from "@thatopen/components-front";
import { Color, DoubleSide, MeshBasicMaterial, Vector2, Vector3 } from "three";

const etiquetas = {
  Length: "Longitud", Width: "Ancho", Height: "Altura", Thickness: "Espesor",
  NetSideArea: "Área lateral neta", GrossSideArea: "Área lateral bruta",
  NetArea: "Área neta", GrossArea: "Área bruta", NetVolume: "Volumen neto", GrossVolume: "Volumen bruto",
  NetFloorArea: "Área de piso neta", GrossFloorArea: "Área de piso bruta", Perimeter: "Perímetro",
};
const formato = new Intl.NumberFormat("es-AR", { maximumFractionDigits: 5 });
const tipoDe = dato => dato?._category?.value ?? "";
const valorDe = dato => dato?.value;
const relaciones = Object.fromEntries([
  "IsDefinedBy", "HasAssociations", "HasPropertySets", "ForLayerSet", "ForProfileSet",
  "MaterialLayers", "MaterialProfiles", "MaterialConstituents", "Materials",
].map(nombre => [nombre, { attributes: true, relations: true }]));
for (const nombre of ["HasProperties", "Quantities", "Material", "ContainedInStructure", "Unit"]) {
  relaciones[nombre] = { attributes: true, relations: false };
}
for (const nombre of ["DefinesOccurrence", "ObjectTypeOf", "AssociatedTo"]) {
  relaciones[nombre] = { attributes: false, relations: false };
}

function elemento(tag, contenido) {
  const nodo = document.createElement(tag);
  nodo.textContent = contenido;
  return nodo;
}

function mostrarGrupos(destino, titulo, pares) {
  const filas = pares.filter(([, valor]) => valor !== undefined && valor !== null && valor !== "");
  if (!filas.length) return;
  const lista = document.createElement("dl");
  for (const [nombre, valor] of filas) {
    lista.append(elemento("dt", nombre), elemento("dd", typeof valor === "number" ? formato.format(valor) : String(valor)));
  }
  destino.append(elemento("h3", titulo), lista);
}

function materiales(datos) {
  const nombres = new Set();
  for (const dato of datos) {
    if (tipoDe(dato) === "IFCMATERIAL") nombres.add(valorDe(dato.Name));
    for (const relacion of Object.values(dato).filter(Array.isArray)) {
      for (const nombre of materiales(relacion)) nombres.add(nombre);
    }
  }
  return [...nombres].filter(Boolean);
}

function mostrarPropiedades(destino, dato, unidades) {
  destino.replaceChildren();
  const definiciones = dato.IsDefinedBy ?? [];
  const tipo = definiciones.find(item => !["IFCPROPERTYSET", "IFCELEMENTQUANTITY"].includes(tipoDe(item)));
  mostrarGrupos(destino, valorDe(dato.Name) || "Elemento", [
    ["Clase", tipoDe(dato)], ["Tipo", valorDe(tipo?.Name) || valorDe(dato.ObjectType) || tipoDe(tipo)],
    ["Material", materiales([...(dato.HasAssociations ?? []), ...(tipo?.HasAssociations ?? [])]).join(", ")],
    ["Piso", valorDe(dato.ContainedInStructure?.[0]?.Name)],
  ]);
  for (const grupo of [...definiciones, ...(tipo?.HasPropertySets ?? [])]) {
    const propiedades = (grupo.HasProperties ?? []).map(item => [valorDe(item.Name), valorDe(item.NominalValue)]);
    const cantidades = (grupo.Quantities ?? []).map(item => {
      const nombre = valorDe(item.Name);
      const cantidad = Object.entries(item).find(([clave]) => /^(Area|Count|Length|Time|Volume|Weight|Number)Value$/.test(clave));
      const valor = valorDe(cantidad?.[1]);
      const clase = cantidad?.[0].replace(/Value$/, "").toUpperCase() + "UNIT";
      const unidad = item.Unit?.[0] ?? unidades.get(clase);
      return [etiquetas[nombre] ?? nombre, typeof valor === "number" && unidad
        ? formato.format(valor) + " " + rotuloUnidad(unidad) : valor];
    });
    mostrarGrupos(destino, cantidades.length ? "Cantidades del IFC" : valorDe(grupo.Name), [...propiedades, ...cantidades]);
  }
}

function rotuloUnidad(unidad) {
  const nombre = valorDe(unidad.Name);
  const prefijo = valorDe(unidad.Prefix);
  const abreviatura = { METRE: "m", SQUARE_METRE: "m²", CUBIC_METRE: "m³", GRAM: "g", SECOND: "s" }[nombre];
  const simbolo = { MILLI: "m", CENTI: "c", DECI: "d", KILO: "k", MICRO: "µ" }[prefijo];
  if (abreviatura && (!prefijo || simbolo)) return (simbolo ?? "") + abreviatura;
  return [prefijo, nombre].filter(Boolean).join(" ");
}

async function obtenerUnidades(modelo) {
  const { IFCPROJECT: proyectos = [] } = await modelo.getItemsOfCategories([/^IFCPROJECT$/]);
  if (!proyectos.length) return new Map();
  const [proyecto] = await modelo.getItemsData([proyectos[0]], { relations: {
    UnitsInContext: { attributes: true, relations: true }, Units: { attributes: true, relations: false },
  } });
  return new Map((proyecto?.UnitsInContext?.[0]?.Units ?? []).map(unidad => [valorDe(unidad.UnitType), unidad]));
}

async function obtenerPisos(modelo) {
  const { IFCBUILDINGSTOREY: pisos = [] } = await modelo.getItemsOfCategories([/^IFCBUILDINGSTOREY$/]);
  if (!pisos.length) return [];
  const datos = await modelo.getItemsData(pisos);
  return Promise.all(pisos.map(async (id, indice) => ({
    id,
    nombre: valorDe(datos[indice]?.Name) || ("Piso " + (indice + 1)),
    elevacion: valorDe(datos[indice]?.Elevation),
    ids: await modelo.getItemsChildren([id]),
  })));
}

async function cargarModelo(contenedor, componentes) {
  const fragmentos = componentes.get(FragmentsManager);
  if (contenedor.dataset.frag) {
    const respuesta = await fetch(contenedor.dataset.frag);
    if (respuesta.ok) return fragmentos.core.load(await respuesta.arrayBuffer(), { modelId: "modelo" });
  }
  const respuesta = await fetch(contenedor.dataset.contenido);
  if (!respuesta.ok) throw new Error("IFC no disponible");
  const lector = componentes.get(IfcLoader);
  await lector.setup({ autoSetWasm: false, wasm: { path: new URL("./", import.meta.url).href, absolute: true } });
  return lector.load(new Uint8Array(await respuesta.arrayBuffer()), false, "modelo");
}

export async function abrirIfc(contenedor, comentarios) {
  const obtener = id => contenedor.querySelector("#" + id);
  const estado = obtener("estado-modelo");
  const superficie = contenedor.querySelector(".superficie-modelo");
  const lienzo = contenedor.querySelector(".lienzo-ifc");
  const color = nombre => new Color(getComputedStyle(superficie).getPropertyValue(nombre).trim());
  const componentes = new Components();
  const mundo = componentes.get(Worlds).create();
  mundo.scene = new SimpleScene(componentes);
  mundo.renderer = new RendererWith2D(componentes, lienzo);
  // El renderer agrega position: relative. El lienzo usa la altura de su marco aun después de ocultarlo.
  lienzo.style.removeProperty("position");
  mundo.renderer.updateFragmentsOnResize = true;
  mundo.camera = new OrthoPerspectiveCamera(componentes);
  mundo.scene.setup();
  const cambiarFondo = () => { mundo.scene.three.background = new Color(getComputedStyle(superficie).backgroundColor); };
  cambiarFondo();
  superficie.addEventListener("tema", cambiarFondo);

  const fragmentos = componentes.get(FragmentsManager);
  fragmentos.init(new URL("./fragments-worker.mjs", import.meta.url).href);
  fragmentos.list.onItemSet.add(({ value: modelo }) => {
    modelo.useCamera(mundo.camera.three);
    mundo.scene.three.add(modelo.object);
    void fragmentos.core.update(true);
  });
  mundo.camera.controls.addEventListener("update", () => void fragmentos.core.update());
  mundo.onCameraChanged.add(() => {
    for (const modelo of fragmentos.list.values()) modelo.useCamera(mundo.camera.three);
    void fragmentos.core.update(true);
  });
  componentes.init();
  await mundo.camera.controls.setLookAt(10, 8, 10, 0, 0, 0, false);

  let modelo;
  try {
    modelo = await cargarModelo(contenedor, componentes);
  } catch (error) {
    superficie.removeEventListener("tema", cambiarFondo);
    componentes.dispose();
    throw error;
  }
  await mundo.camera.fitToItems();
  await fragmentos.core.update(true);
  const encuadrar = obtener("encuadrar-modelo");
  encuadrar.disabled = false;
  encuadrar.onclick = () => void mundo.camera.fitToItems();

  const ficha = obtener("propiedades-modelo");
  const [pisos, unidades] = await Promise.all([obtenerPisos(modelo), obtenerUnidades(modelo)]);
  const seleccionar = componentes.get(Highlighter);
  seleccionar.setup({ world: mundo, selectMaterialDefinition: {
    color: color("--accent"), opacity: .65, transparent: true, renderedFaces: 0,
  } });
  const seleccion = seleccionar.events.select;
  let pedido = 0;
  seleccion.onClear.add(() => { pedido += 1; ficha.hidden = true; });
  seleccion.onHighlight.add(async mapa => {
    const id = mapa[modelo.modelId]?.values().next().value;
    if (id == null) return;
    const actual = ++pedido;
    const [dato] = await modelo.getItemsData([id], { attributesDefault: true, relations: relaciones });
    if (!dato || actual !== pedido) return;
    mostrarPropiedades(obtener("datos-elemento"), dato, unidades);
    ficha.hidden = false;
  });
  obtener("cerrar-propiedades").onclick = () => void seleccionar.clear("select");

  const piso = obtener("piso-modelo");
  for (const dato of pisos) piso.add(new Option(dato.nombre, dato.id));
  piso.disabled = pisos.length === 0;
  const aislar = componentes.get(Hider);

  const cortar = componentes.get(Clipper);
  cortar.setup({ color: color("--bad"), opacity: .2 });
  cortar.enabled = true;
  const corte = obtener("corte-modelo");
  const planos = new Map();
  corte.disabled = false;
  corte.onchange = () => {
    for (const plano of planos.values()) { plano.enabled = false; plano.visible = false; }
    if (corte.value && !planos.has(corte.value)) {
      const normal = corte.value === "horizontal" ? new Vector3(0, -1, 0) : new Vector3(1, 0, 0);
      const id = cortar.createFromNormalAndCoplanarPoint(mundo, normal, modelo.box.getCenter(new Vector3()));
      planos.set(corte.value, cortar.list.get(id));
    }
    const plano = planos.get(corte.value);
    if (plano) { plano.enabled = true; plano.visible = true; }
    comentarios.redibujar();
    void fragmentos.core.update(true);
  };

  const vistas = componentes.get(Views);
  const estiloPlanta = componentes.get(ClipStyler);
  const grupos = componentes.get(Classifier);
  const relleno = new MeshBasicMaterial({ color: color("--text"), side: DoubleSide });
  estiloPlanta.styles.set("Planta", { fillsMaterial: relleno });
  superficie.addEventListener("tema", () => {
    relleno.color.copy(color("--text"));
    estiloPlanta.updateStyle("Planta");
  });
  for (const dato of pisos) grupos.addGroupItems("Pisos", String(dato.id), { [modelo.modelId]: new Set(dato.ids) });
  const altura = obtener("altura-planta");
  const [, alturaModelo] = await modelo.getCoordinates();
  let planta;
  let enPlano = false;

  function cerrarPlanta() {
    if (!planta) return;
    vistas.close(planta.id);
    vistas.list.delete(planta.id);
    planta = undefined;
  }

  async function aplicarPiso() {
    piso.disabled = true;
    altura.disabled = true;
    try {
      await seleccionar.clear("select");
      primerPunto = undefined;
      for (const herramienta of Object.values(herramientas)) herramienta.list.clear();
      const elegido = piso.value ? pisos.find(dato => dato.id === Number(piso.value)) : undefined;
      const ids = elegido ? { [modelo.modelId]: new Set(elegido.ids) } : undefined;
      if (ids) await aislar.isolate(ids);
      else await aislar.set(true);
      cerrarPlanta();
      if (enPlano && elegido?.ids.length) {
        const caja = await modelo.getMergedBox(elegido.ids);
        if (!caja.isEmpty()) {
          const base = Number.isFinite(elegido.elevacion) ? elegido.elevacion + (alturaModelo ?? 0) : caja.min.y;
          const corteSobrePiso = altura.validity.valid && Number.isFinite(altura.valueAsNumber) ? altura.valueAsNumber : 1.2;
          const centro = caja.getCenter(new Vector3());
          const cota = base + corteSobrePiso;
          planta = vistas.create(new Vector3(0, -1, 0), centro.clone().setY(cota), { world: mundo });
          planta.range = Math.max(.2, cota - caja.min.y + .1);
          const seccion = estiloPlanta.createFromView(planta, { world: mundo,
            items: { Elementos: { style: "Planta", data: { Pisos: [String(elegido.id)] } } },
          });
          vistas.open(planta.id);
          await planta.camera.controls.setLookAt(centro.x, cota + 10, centro.z, centro.x, cota, centro.z, false);
          await planta.camera.fitToItems(ids);
          await seccion.update();
        }
      }
      await fragmentos.core.update(true);
    } finally {
      piso.disabled = pisos.length === 0;
      altura.disabled = false;
    }
  }

  piso.onchange = aplicarPiso;
  altura.onchange = aplicarPiso;

  async function mostrarPlantas(activo) {
    if (activo === enPlano || !pisos.length) return;
    enPlano = activo;
    piso.options[0].hidden = activo;
    piso.options[0].disabled = activo;
    obtener("marca-modo-modelo").textContent = activo ? "Planta" : "3D";
    obtener("control-corte-modelo").hidden = activo;
    obtener("control-altura-planta").hidden = !activo;
    lienzo.setAttribute("aria-label", activo ? "Planta del modelo IFC" : "Vista 3D del modelo IFC");
    medir.querySelector('option[value="area"]').disabled = activo;
    if (activo && medir.value === "area") {
      medir.value = "";
      medir.onchange();
    }
    if (activo) {
      if (!piso.value) piso.value = String(pisos[0].id);
      corte.value = "";
      corte.onchange();
    }
    await aplicarPiso();
  }

  const herramientas = { distancia: componentes.get(LengthMeasurement), area: componentes.get(AreaMeasurement) };
  for (const herramienta of Object.values(herramientas)) herramienta.world = mundo;
  herramientas.area.mode = "face";
  const medir = obtener("medir-modelo");
  const ayuda = obtener("medida-modelo");
  const rayos = componentes.get(Raycasters).get(mundo);
  let primerPunto;
  let punteroInicial;
  let buscando = false;
  medir.disabled = false;
  medir.onchange = () => {
    if (medir.value) comentarios.fijar(null);
    primerPunto = undefined;
    seleccionar.enabled = !medir.value;
    void seleccionar.clear("select");
    for (const [nombre, herramienta] of Object.entries(herramientas)) {
      herramienta.cancelCreation();
      herramienta.enabled = medir.value === nombre;
    }
    ayuda.hidden = !medir.value;
    ayuda.textContent = medir.value === "distancia" ? "Marcá dos puntos" : "Seleccioná una cara";
  };
  lienzo.addEventListener("pointerdown", evento => { punteroInicial = new Vector2(evento.clientX, evento.clientY); });
  lienzo.addEventListener("click", async evento => {
    const cursor = new Vector2(evento.clientX, evento.clientY);
    if ((!medir.value && !comentarios.eligiendo) || buscando || (punteroInicial && cursor.distanceTo(punteroInicial) > 5)) return;
    if (medir.value === "area") {
      await herramientas.area.create();
      return;
    }
    const { left, top, width, height } = mundo.renderer.three.domElement.getBoundingClientRect();
    const posicion = new Vector2((cursor.x - left) / width * 2 - 1, 1 - (cursor.y - top) / height * 2);
    buscando = true;
    try {
      if (comentarios.eligiendo) {
        const impacto = await rayos.castRay({ position: posicion });
        if (!impacto) return;
        const punto = modelo.object.worldToLocal(impacto.point.clone()).toArray();
        const [elemento] = impacto.localId == null ? [] : await modelo.getGuidsByLocalIds([impacto.localId]);
        if (comentarios.eligiendo) comentarios.fijar({tipo:"modelo", punto, elemento:elemento ?? null});
        return;
      }
      let punto;
      if (planta) {
        rayos.three.setFromCamera(posicion, mundo.camera.three);
        // Los puntos del plano comparten cota. El pequeño desplazamiento evita recortar la cota dibujada.
        const superficieMedicion = planta.plane.clone();
        superficieMedicion.constant -= .015;
        punto = rayos.three.ray.intersectPlane(superficieMedicion, new Vector3());
      } else {
        const impacto = await rayos.castRay({ position: posicion });
        punto = impacto?.point.clone();
      }
      if (!punto || medir.value !== "distancia") return;
      if (!primerPunto) {
        primerPunto = punto;
        ayuda.textContent = "Marcá el segundo punto";
      } else if (primerPunto.distanceToSquared(punto) > 1e-10) {
        herramientas.distancia.list.add(new Line(primerPunto, punto));
        primerPunto = undefined;
        ayuda.textContent = "Marcá dos puntos";
      }
    } finally {
      buscando = false;
    }
  });
  const alMundo = a => modelo.object.localToWorld(new Vector3(...a.punto));
  comentarios.conectar({
    tipo:lienzo.dataset.marcas, superficie,
    activar(activo) {
      if (activo) {
        medir.value = "";
        medir.onchange();
      }
      seleccionar.enabled = !activo && !medir.value;
    },
    proyectar(a) {
      const punto = alMundo(a);
      const plano = planos.get(corte.value);
      if (plano && plano.three.distanceToPoint(punto) < -1e-5) return null;
      if (planta) {
        const distancia = planta.plane.distanceToPoint(punto);
        if (distancia < -1e-5 || distancia > planta.range + 1e-5) return null;
      }
      const {x,y,z} = punto.project(mundo.camera.three);
      if (Math.abs(z) > 1 || Math.abs(x) > 1 || Math.abs(y) > 1) return null;
      return {x:(1+x)*superficie.clientWidth/2, y:(1-y)*superficie.clientHeight/2};
    },
    ir(a) {
      const punto = alMundo(a);
      void mundo.camera.controls.moveTo(punto.x, punto.y, punto.z, true);
    },
  });
  // La cámara de planta y los planos de corte también cambian sin mover el puntero.
  let previa;
  mundo.renderer.onAfterUpdate.add(() => {
    const camara = mundo.camera.three;
    const plano = planos.get(corte.value)?.three ?? planta?.plane;
    const estado = [...camara.matrixWorld.elements, ...camara.projectionMatrix.elements,
      superficie.clientWidth, superficie.clientHeight, plano?.constant, plano?.normal.x,
      plano?.normal.y, plano?.normal.z, planta?.range];
    if (!previa || estado.some((n, i) => previa[i] !== n)) comentarios.redibujar();
    previa = estado;
  });
  estado.hidden = true;
  return { pisos, mostrarPlantas };
}
