const ficha = document.getElementById("form-produccion");
const elegirProducto = document.getElementById("producto-lote");
const registroReal = document.getElementById("lineas");
const salida = document.getElementById("aviso-produccion");
const nuevo = document.getElementById("nuevo");
const producida = document.getElementById("producida");
const fecha = document.getElementById("fecha-lote");
const bloque = document.getElementById("receta-captura");
const campos = document.getElementById("datos-produccion");
let recetas = [];
let captura = [];
let intento = 0;

function cerrarFicha() {
    intento++;
    ficha.reset();
    ficha.hidden = true;
    bloque.hidden = true;
    nuevo.hidden = false;
    nuevo.disabled = false;
    campos.disabled = false;
    salida.textContent = "";
    registroReal.replaceChildren();
    recetas = [];
    captura = [];
}


nuevo.addEventListener("click", async function () {
    const solicitud = ++intento;
    nuevo.disabled = true;
    salida.textContent = "Cargando productos y recetas…";
    try {
        const [productos, detalles] = await Promise.all([consultarAPI("/api/productos"), consultarAPI("/api/recetas")]);
        if (solicitud !== intento) return;
        recetas = detalles;
        elegirProducto.replaceChildren(new Option("Selecciona un producto", ""));
        for (const p of productos) {
            if (p.estado === "Activo") elegirProducto.add(new Option(p.nombre, p.id_producto));
        }
        const hoy = new Date();
        fecha.value = [hoy.getFullYear(), String(hoy.getMonth()+1).padStart(2,"0"), String(hoy.getDate()).padStart(2,"0")].join("-");
        ficha.hidden = false;
        nuevo.hidden = true;
        salida.textContent = "";
        elegirProducto.focus();
    } catch (error) {
        if (solicitud === intento) salida.textContent = error.message;
    } finally {
        if (solicitud === intento) nuevo.disabled = false;
    }
});

function actualizarPrevisto() {
    for (const linea of captura) {
        const hayProduccion = producida.value !== "" && producida.validity.valid;
        const esperado = Number((Number(producida.value) * Number(linea.receta.cantidad_por_unidad)).toFixed(2));
        linea.previsto.textContent = hayProduccion ? esperado.toFixed(2) : "—";
        linea.diferencia.textContent = hayProduccion && linea.real.value !== "" && linea.real.validity.valid
            ? (Number(linea.real.value) - esperado).toFixed(2) : "—";
    }
}
producida.addEventListener("input", actualizarPrevisto);
elegirProducto.addEventListener("change", function () {
    registroReal.replaceChildren();
    captura = [];
    for (const receta of recetas.filter(r => String(r.id_producto) === elegirProducto.value)) {
        const fila = registroReal.insertRow();
        fila.insertCell().textContent = receta.ingrediente;
        fila.insertCell().textContent = receta.unidad_medida;
        const previsto = fila.insertCell();
        const real = document.createElement("input");
        real.type = "number";
        real.step = ".01";
        real.min = "0";
        real.max = "99999999.99";
        real.required = true;
        real.setAttribute("aria-label", "Consumo real de " + receta.ingrediente);
        fila.insertCell().appendChild(real);
        captura.push({receta, real, previsto, diferencia: fila.insertCell()});
    }
    bloque.hidden = captura.length === 0;
    salida.textContent = elegirProducto.value && bloque.hidden ? "Este producto aún no tiene receta registrada." : "";
    actualizarPrevisto();
});
registroReal.addEventListener("input", actualizarPrevisto);

ficha.addEventListener("submit", async function (evento) {
    evento.preventDefault();
    if (campos.disabled || captura.length === 0) return;
    const solicitud = intento;
    const datos = {
        id_producto: Number(elegirProducto.value),
        fecha_produccion: fecha.value,
        cantidad_planificada: document.getElementById("plan").value,
        cantidad_producida: producida.value,
        consumos: captura.map(linea => ({
            id_ingrediente: linea.receta.id_ingrediente,
            cantidad_por_unidad: linea.receta.cantidad_por_unidad,
            cantidad_consumida: linea.real.value
        }))
    };
    campos.disabled = true;
    salida.textContent = "Guardando…";
    try {
        const respuesta = await fetch("/api/produccion", {
            method:"POST", headers:{"Content-Type":"application/json", Authorization:"Bearer "+sessionStorage.getItem(claveSesion)},
            body:JSON.stringify(datos)
        });
        if (respuesta.status === 401 || respuesta.status === 422) { salir(); return; }
        const resultado = await respuesta.json();
        if (solicitud !== intento) return;
        if (!respuesta.ok) {
            salida.textContent = respuesta.status === 401 ? "La sesión venció. Vuelve a ingresar."
                : resultado.error || "No se pudo registrar la producción.";
            return;
        }
        cerrarFicha();
        salida.textContent = "Lote " + resultado.id_lote + " registrado con sus consumos.";
        location.assign("lotes.html?id=" + encodeURIComponent(resultado.id_lote));
    } catch {
        if (solicitud === intento) salida.textContent = "No se pudo confirmar el registro. Revisa Consultar lotes antes de repetir.";
    } finally {
        if (solicitud === intento) campos.disabled = false;
    }
});

if (sessionStorage.getItem(claveSesion)) nuevo.click();
