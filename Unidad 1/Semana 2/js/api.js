// Funciones comunes para llamar al API Gateway de OfiExpress (Caso 37)
// Todas las páginas usan este archivo, así las llamadas se hacen siempre igual.

const API_GATEWAY = "http://localhost:8000";

// Código de seguimiento de cada solicitud. El gateway lo pasa a todos los
// servicios, así una acción de la página se puede buscar en sus registros.
const nuevoIdSolicitud = () =>
  `WEB-${Date.now().toString(36).toUpperCase()}-${Math.floor(Math.random() * 1000)}`;

// Borra la sesión guardada en el navegador (al salir o cuando el token ya no sirve)
const cerrarSesionLocal = () => {
  sessionStorage.removeItem("token");
  sessionStorage.removeItem("usuario");
};

// Llama al gateway con el token (si hay sesión) y el código de seguimiento
const llamarGateway = async (ruta, metodo = "GET", cuerpo = null) => {
  const idSolicitud = nuevoIdSolicitud();
  const cabeceras = { "X-Request-ID": idSolicitud };
  if (cuerpo) {
    cabeceras["Content-Type"] = "application/json";
  }
  const token = sessionStorage.getItem("token");
  if (token) {
    cabeceras["Authorization"] = `Bearer ${token}`;
  }

  const respuesta = await fetch(`${API_GATEWAY}${ruta}`, {
    method: metodo,
    headers: cabeceras,
    body: cuerpo ? JSON.stringify(cuerpo) : null
  });

  let datos = {};
  try {
    datos = await respuesta.json();
  } catch (err) {
    datos = {};
  }

  // Si había sesión y el gateway responde 401, el token expiró o fue revocado
  if (respuesta.status === 401 && token) {
    cerrarSesionLocal();
  }

  console.log(`[${idSolicitud}] ${metodo} ${ruta} respondió ${respuesta.status}`);
  return { respuesta, datos, idSolicitud: respuesta.headers.get("X-Request-ID") || idSolicitud };
};

// Texto pequeño con el código de seguimiento, para mostrar bajo cada resultado
const textoSeguimiento = (idSolicitud) =>
  `<div class="small text-muted mt-1">Código de seguimiento: ${idSolicitud}</div>`;
