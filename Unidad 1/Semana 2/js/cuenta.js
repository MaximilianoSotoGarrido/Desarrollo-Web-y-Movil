// JS ES6+ - Página Mi cuenta de OfiExpress (Caso 37)
// Perfil: servicio clients por el API Gateway
// Pedidos: consulta GraphQL que junta orders, inventory (nombre del producto) y payments (estado del pago)
// Cerrar sesión: el Auth Service revoca el token

const formatoPrecio = (valor) => `$${valor.toLocaleString("es-CL")}`;

// Consulta GraphQL de los pedidos del cliente con su pago
const CONSULTA_PEDIDOS = `{
  misPedidos {
    order_id total estado
    items { nombre cantidad precio_unitario }
    pago { estado monto }
  }
}`;

// Muestra el aviso de que no hay sesión y oculta el contenido
const mostrarSinSesion = (motivo = "") => {
  document.getElementById("contenidoCuenta").classList.add("d-none");
  document.getElementById("btnCerrarSesion").classList.add("d-none");
  document.getElementById("sinSesion").classList.remove("d-none");
  document.getElementById("motivoSinSesion").innerText = motivo;
};

// ---------- 1) Perfil del cliente ----------
const cargarPerfil = async () => {
  const contenedor = document.getElementById("datosPerfil");
  contenedor.innerHTML = `<div class="text-muted"><i class="fa fa-spinner fa-spin me-2"></i>Cargando datos...</div>`;
  try {
    const { respuesta, datos, idSolicitud } = await llamarGateway("/api/clients/perfil");
    if (respuesta.status === 401) {
      mostrarSinSesion("Tu sesión expiró o fue cerrada. Inicia sesión nuevamente.");
      return;
    }
    if (!respuesta.ok) {
      contenedor.innerHTML = `<div class="alert alert-danger py-2 mb-0">No se pudieron cargar tus datos (${datos.detail || respuesta.status}).
        ${textoSeguimiento(idSolicitud)}</div>`;
      return;
    }
    contenedor.innerHTML = `
      <p class="mb-1"><strong>Nombre:</strong> ${datos.nombre}</p>
      <p class="mb-1"><strong>Correo:</strong> ${datos.email}</p>
      <p class="mb-1"><strong>Dirección:</strong> ${datos.direccion}</p>
      ${textoSeguimiento(idSolicitud)}`;
  } catch (err) {
    contenedor.innerHTML = `<div class="alert alert-danger py-2 mb-0">No se pudo conectar con el servidor.</div>`;
    console.log(`Error ${err}`);
  }
};

// ---------- 2) Pedidos con su pago (GraphQL) ----------
const mostrarPedidos = (pedidos) => {
  const contenedor = document.getElementById("listaPedidos");
  contenedor.innerHTML = "";

  if (pedidos.length === 0) {
    contenedor.innerHTML = `
      <div class="estado-ui">
        <i class="fa fa-shopping-bag"></i>
        <p class="mb-0">Todavía no tienes pedidos. <a href="productos.php">Ir al catálogo</a></p>
      </div>`;
    return;
  }

  pedidos.forEach((ped) => {
    const productos = ped.items.map((it) => `${it.cantidad} x ${it.nombre || "Producto"}`).join(", ");
    // Si payments no respondió, el pago llega vacío y se avisa en vez de mostrarlo como completo
    const pago = ped.pago
      ? `<span class="badge bg-success">Pago ${ped.pago.estado}</span>`
      : `<span class="badge bg-secondary">Pago no disponible</span>`;
    const tarjeta = document.createElement("div");
    tarjeta.className = "linea-pedido";
    tarjeta.innerHTML = `
      <div>
        <div class="fw-bold small">${ped.order_id}</div>
        <div class="text-muted small">${productos}</div>
      </div>
      <div class="text-end">
        <div class="fw-bold">${formatoPrecio(ped.total)}</div>
        <div><span class="badge bg-dark">${ped.estado}</span> ${pago}</div>
      </div>`;
    contenedor.appendChild(tarjeta);
  });
};

const cargarPedidos = async () => {
  const contenedor = document.getElementById("listaPedidos");
  contenedor.innerHTML = `<div class="text-muted"><i class="fa fa-spinner fa-spin me-2"></i>Cargando pedidos...</div>`;
  try {
    const { respuesta, datos, idSolicitud } = await llamarGateway("/api/graphql", "POST", { query: CONSULTA_PEDIDOS });
    if (respuesta.status === 401) {
      mostrarSinSesion("Tu sesión expiró o fue cerrada. Inicia sesión nuevamente.");
      return;
    }
    if (!respuesta.ok || !datos.data) {
      contenedor.innerHTML = `<div class="alert alert-danger py-2 mb-0">No se pudieron cargar tus pedidos.
        ${textoSeguimiento(idSolicitud)}</div>`;
      return;
    }
    mostrarPedidos(datos.data.misPedidos);
    // GraphQL puede responder datos y errores a la vez: se avisa que la información está incompleta
    if (datos.errors) {
      contenedor.insertAdjacentHTML("afterbegin",
        `<div class="alert alert-warning py-2">Parte de la información no está disponible en este momento.</div>`);
    }
    contenedor.insertAdjacentHTML("beforeend", textoSeguimiento(idSolicitud));
  } catch (err) {
    contenedor.innerHTML = `<div class="alert alert-danger py-2 mb-0">No se pudo conectar con el servidor.</div>`;
    console.log(`Error ${err}`);
  }
};

// ---------- 3) Cerrar sesión ----------
const cerrarSesion = async () => {
  try {
    await llamarGateway("/api/auth/logout", "POST");
  } catch (err) {
    console.log(`Error ${err}`);
  }
  cerrarSesionLocal();
  mostrarSinSesion("Cerraste tu sesión.");
};

// ---------- Inicio ----------
document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("btnCerrarSesion").addEventListener("click", cerrarSesion);
  document.getElementById("btnActualizar").addEventListener("click", cargarPedidos);

  if (!sessionStorage.getItem("token")) {
    mostrarSinSesion();
    return;
  }
  document.getElementById("contenidoCuenta").classList.remove("d-none");
  document.getElementById("btnCerrarSesion").classList.remove("d-none");
  cargarPerfil();
  cargarPedidos();
});
