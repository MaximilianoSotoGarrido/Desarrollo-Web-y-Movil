// GraphQL Gateway de OfiExpress.
//
// Expone una API de consulta que AGREGA informacion de tres subsistemas
// privados (inventory, orders y payments) sin acceder a sus bases de datos:
// los consulta por sus contratos HTTP internos, firmando con el secreto de cada
// servicio y propagando la identidad verificada que entrega el API Gateway.
//
// Seguridad:
//  - Solo acepta llamadas que traen SU secreto (X-Gateway-Secret); el navegador
//    no puede llamarlo directo ni inventar la cabecera de identidad.
//  - Los secretos se piden al administrador de secretos al arrancar.
//  - Limite de profundidad de consulta (depthLimit).
//  - Si payments falla, el campo pago llega en null con un error: la respuesta
//    no se presenta como completa.
//
// Levantar:  node server.js   (escucha en el puerto 8090)

const crypto = require('crypto');
const express = require('express');
const { ApolloServer, gql } = require('apollo-server-express');
const depthLimit = require('graphql-depth-limit');

const INVENTORY_URL = process.env.INVENTORY_URL || 'http://127.0.0.1:9000';
const ORDERS_URL = process.env.ORDERS_URL || 'http://127.0.0.1:9100';
const PAYMENTS_URL = process.env.PAYMENTS_URL || 'http://127.0.0.1:9300';
const VAULT_ADDR = process.env.VAULT_ADDR || 'http://127.0.0.1:8200';
const VAULT_TOKEN = process.env.VAULT_TOKEN_GRAPHQL || '';
const PORT = process.env.PORT || 8090;
// La consulta mas profunda que usa el frontend es resumen > pedidos > items > nombre (3).
// Una consulta mas profunda, p. ej. ... > items > producto > nombre (4), se rechaza.
const PROFUNDIDAD_MAXIMA = 3;

let SECRETOS = {};

function log(rid, mensaje) {
  console.log(`[GRAPHQL] [${rid}] ${mensaje}`);
}

// Esquema: Pedido combina datos de orders, inventory (nombre del producto) y payments.
const typeDefs = gql`
  type Producto {
    sku: ID!
    nombre: String!
    precio: Int!
    stock: Int!
    categoria: String
  }

  type LineaPedido {
    sku: ID!
    nombre: String
    producto: Producto
    cantidad: Int!
    precio_unitario: Int!
  }

  type Pago {
    payment_id: ID!
    estado: String!
    monto: Int!
  }

  type Pedido {
    order_id: ID!
    total: Int!
    estado: String!
    items: [LineaPedido!]!
    pago: Pago
  }

  type ResumenCliente {
    productos: [Producto!]!
    pedidos: [Pedido!]!
  }

  type Query {
    catalogo: [Producto!]!
    misPedidos: [Pedido!]!
    resumen: ResumenCliente!
  }
`;

// Llama a un servicio privado firmando con el secreto de ESE servicio.
async function llamarServicio(servicio, url, ctx) {
  const headers = {
    'X-Gateway-Secret': SECRETOS[`${servicio}_secret`],
    'X-Service-Name': 'graphql',
    'X-Request-ID': ctx.rid,
  };
  if (ctx.identidad) headers['X-Authenticated-Client'] = ctx.identidad;
  let resp;
  try {
    resp = await fetch(url, { headers });
  } catch (e) {
    log(ctx.rid, `${servicio} no responde`);
    throw new Error(`Servicio ${servicio} no disponible`);
  }
  if (!resp.ok) {
    throw new Error(`Servicio ${servicio} respondio ${resp.status}`);
  }
  return resp.json();
}

async function obtenerCatalogo(ctx) {
  const data = await llamarServicio('inventory', `${INVENTORY_URL}/productos`, ctx);
  log(ctx.rid, `inventory entrego ${data.productos.length} productos`);
  return data.productos;
}

async function obtenerPedidos(ctx) {
  if (!ctx.identidad) throw new Error('Identidad requerida para consultar pedidos');
  const data = await llamarServicio('orders', `${ORDERS_URL}/pedidos`, ctx);
  log(ctx.rid, `orders entrego ${data.pedidos.length} pedidos de ${ctx.identidad}`);
  return data.pedidos;
}

const resolvers = {
  Query: {
    catalogo: async (_p, _a, ctx) => obtenerCatalogo(ctx),
    misPedidos: async (_p, _a, ctx) => obtenerPedidos(ctx),
    // Agregacion real: una sola consulta combina catalogo (inventory) y pedidos (orders).
    resumen: async (_p, _a, ctx) => {
      const [productos, pedidos] = await Promise.all([obtenerCatalogo(ctx), obtenerPedidos(ctx)]);
      return { productos, pedidos };
    },
  },
  Pedido: {
    // Estado del pago desde payments; si falla, null + error (respuesta parcial declarada).
    pago: async (pedido, _a, ctx) => {
      const data = await llamarServicio('payments', `${PAYMENTS_URL}/pagos/${pedido.order_id}`, ctx);
      log(ctx.rid, `payments entrego el pago de ${pedido.order_id}`);
      return data;
    },
  },
  LineaPedido: {
    // Nombre del producto desde inventory (el pedido solo guarda el sku).
    nombre: async (linea, _a, ctx) => {
      const data = await llamarServicio('inventory', `${INVENTORY_URL}/productos/${linea.sku}`, ctx);
      return data.nombre;
    },
    producto: async (linea, _a, ctx) =>
      llamarServicio('inventory', `${INVENTORY_URL}/productos/${linea.sku}`, ctx),
  },
};

async function cargarSecretos() {
  const resp = await fetch(`${VAULT_ADDR}/v1/secret/data/graphql`, {
    headers: { 'X-Vault-Token': VAULT_TOKEN },
  });
  if (!resp.ok) throw new Error(`El administrador de secretos respondio ${resp.status}`);
  const json = await resp.json();
  console.log('[GRAPHQL] Secretos obtenidos desde el administrador de secretos');
  return json.data.data;
}

// Solo deja pasar llamadas firmadas con el secreto de graphql.
function verificarFirma(req, res, next) {
  const rid = req.headers['x-request-id'] || '-';
  const recibido = Buffer.from(req.headers['x-gateway-secret'] || '');
  const esperado = Buffer.from(SECRETOS.graphql_secret);
  if (recibido.length !== esperado.length || !crypto.timingSafeEqual(recibido, esperado)) {
    log(rid, 'Firma ausente o invalida, llamada rechazada con 403');
    return res.status(403).json({ detail: 'Solicitud no autorizada; falta firma del gateway' });
  }
  log(rid, `Firma valida, consulta de ${req.headers['x-authenticated-client'] || 'visitante'}`);
  next();
}

async function main() {
  SECRETOS = await cargarSecretos();
  const app = express();
  app.use('/graphql', verificarFirma);
  const server = new ApolloServer({
    typeDefs,
    resolvers,
    validationRules: [depthLimit(PROFUNDIDAD_MAXIMA)], // limite de profundidad de consulta
    context: ({ req }) => ({
      // Identidad verificada que inyecta el API Gateway (nunca el navegador).
      identidad: req.headers['x-authenticated-client'] || null,
      rid: req.headers['x-request-id'] || '-',
    }),
  });
  await server.start();
  server.applyMiddleware({ app, path: '/graphql' });
  app.listen(PORT, '127.0.0.1', () => {
    console.log(`GraphQL Gateway en http://127.0.0.1:${PORT}${server.graphqlPath}`);
  });
}

main().catch((e) => {
  console.error('[GRAPHQL] No pudo arrancar:', e.message);
  process.exit(1);
});
