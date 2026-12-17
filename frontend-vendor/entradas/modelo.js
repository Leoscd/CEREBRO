import { Clipper, Components, FragmentsManager, Hider, IfcLoader, OrthoPerspectiveCamera, Raycasters,
  SimpleScene, Worlds } from "@thatopen/components";
import { AreaMeasurement, Highlighter, LengthMeasurement, Line, RendererWith2D } from "@thatopen/components-front";
import { Color, Vector2, Vector3 } from "three";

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

export async function abrirIfc(contenedor) {
  const obtener = id => contenedor.querySelector("#" + id);
  const estado = obtener("estado-modelo");
  const superficie = contenedor.querySelector(".superficie-modelo");
  const lienzo = contenedor.querySelector(".lienzo-ifc");
  const color = nombre => new Color(getComputedStyle(superficie).getPropertyValue(nombre).trim());
  const componentes = new Components();
  const mundo = componentes.get(Worlds).create();
  mundo.scene = new SimpleScene(componentes);
  mundo.renderer = new RendererWith2D(componentes, lienzo);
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
  piso.onchange = async () => {
    piso.disabled = true;
    try {
      await seleccionar.clear("select");
      const elegido = pisos.find(dato => dato.id === Number(piso.value));
      if (piso.value && elegido) await aislar.isolate({ [modelo.modelId]: new Set(elegido.ids) });
      else await aislar.set(true);
      await fragmentos.core.update(true);
    } finally {
      piso.disabled = false;
    }
  };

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
    void fragmentos.core.update(true);
  };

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
    if (!medir.value || buscando || (punteroInicial && cursor.distanceTo(punteroInicial) > 5)) return;
    if (medir.value === "area") {
      await herramientas.area.create();
      return;
    }
    const { left, top, width, height } = mundo.renderer.three.domElement.getBoundingClientRect();
    const posicion = new Vector2((cursor.x - left) / width * 2 - 1, 1 - (cursor.y - top) / height * 2);
    buscando = true;
    try {
      const impacto = await rayos.castRay({ position: posicion });
      if (!impacto?.point || medir.value !== "distancia") return;
      const punto = impacto.point.clone();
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
  estado.hidden = true;
  return { componentes, mundo, fragmentos, modelo, pisos };
}
