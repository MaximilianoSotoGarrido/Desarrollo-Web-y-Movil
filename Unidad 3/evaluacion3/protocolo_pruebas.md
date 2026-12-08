# Protocolo de pruebas de integración, versión 1

**Caso:** 37, papelería OfiExpress  
**Integrante:** Maximiliano Soto Garrido, Sección 1, equipo XPL19  
**Versión del código probada:** commit 2c56414 (rama evaluacion3)  
**Fecha del protocolo:** 2026-12-08, escrito antes de ejecutar las pruebas

Este protocolo define qué resultado se espera de cada prueba antes de ejecutarla. Si después cambia un criterio, se registra el cambio y su motivo en el informe.

## Alcance

**Flujos que se validan desde el frontend:**

**F01 Consultar catálogo:** visitante, página Productos, API Gateway e inventory.  
**F02 Iniciar sesión:** cliente, ventana Acceder, API Gateway y Auth Service.  
**F03 Comprar productos:** cliente, página Productos, API Gateway, Auth Service, orders, inventory y payments.  
**F04 Ver mis pedidos con su pago:** cliente, página Mi cuenta, API Gateway, Auth Service y GraphQL Gateway, que junta orders, inventory y payments.  
**F05 Ver mi perfil:** cliente, página Mi cuenta, API Gateway y clients.  
**F06 Cerrar sesión:** cliente, página Mi cuenta, API Gateway y Auth Service.

**Flujos que se validan solo por API, porque no tienen pantalla:** registro de clientes y administración de productos por el operador. Se prueban con tests/pruebas.py y quedan declarados como límite.

**Recorridos críticos elegidos:** F01 porque es la lectura que ve todo visitante, F03 porque cambia stock, pedidos y pagos, y F04 porque es el acceso protegido que junta datos de tres servicios.

## Criterios de aceptación

**CA01 (F01):** la página muestra los 6 productos que entrega inventory con su precio.  
**CA02 (F01):** si inventory no responde, la página muestra un mensaje de error con un botón para reintentar y no queda en blanco.  
**CA03 (F02):** con clave incorrecta se muestra un mensaje de error y no se guarda sesión.  
**CA04 (F03):** sin sesión, el pedido se rechaza con un mensaje y los productos del pedido se mantienen.  
**CA05 (F03):** con sesión, el pedido de 2 cuadernos queda pagado por $3.780, se guarda en MongoDB con el mismo código de seguimiento que muestra la página y el stock baja de 50 a 48.  
**CA06 (F03):** si se piden más unidades que el stock, el pedido se rechaza con un mensaje y el stock no cambia.  
**CA07 (F03):** si payments no responde, la página muestra un error, el stock no cambia y no se guarda el pedido.  
**CA08 (F03):** al reintentar el mismo pedido cuando payments vuelve, se crea un solo pedido y un solo pago.  
**CA09 (F04):** la página Mi cuenta muestra los pedidos del cliente con el nombre de cada producto y el estado de su pago, datos que vienen de tres servicios en una sola consulta GraphQL.  
**CA10 (F04):** sin sesión, Mi cuenta muestra un aviso y no muestra datos.  
**CA11 (F04):** otro cliente no ve los pedidos de ana.  
**CA12 (F04):** si payments no responde, los pedidos se muestran con "Pago no disponible" y un aviso de información incompleta.  
**CA13 (F05):** Mi cuenta muestra el nombre, correo y dirección del cliente con sesión.  
**CA14 (F06):** al cerrar sesión, el token queda revocado y la página vuelve al aviso de sesión.  
**CA15 (todos):** los recorridos críticos funcionan igual en escritorio (1280 x 800) y en móvil emulado (375 x 812).

## Pruebas

Cada prueba indica su criterio, la preparación y cómo se verifica. La verificación siempre combina lo que muestra la página con los registros del backend (buscados por el código de seguimiento) o con una lectura de MongoDB.

**P01 (CA01):** abrir Productos como visitante. Verificación: texto de la página y registro de inventory.  
**P02 (CA02):** detener inventory y abrir Productos. Verificación: mensaje de error en la página y respuesta 502 en el registro del gateway. Restauración: levantar inventory.  
**P03 (CA03):** iniciar sesión con ana y clave incorrecta. Verificación: mensaje en la página y registro de Auth.  
**P04 (CA04):** agregar 2 cuadernos y confirmar sin sesión. Verificación: mensaje, pedido conservado y respuesta 401 en el gateway.  
**P05 (CA05):** iniciar sesión con ana y confirmar 2 cuadernos. Verificación: mensaje de éxito, registros de gateway, Auth, orders, inventory y payments con el mismo código, pedido y stock en MongoDB.  
**P06 (CA06):** pedir 21 calculadoras (stock 20). Verificación: mensaje y stock en MongoDB.  
**P07 (CA07):** detener payments y confirmar 1 set de lápices. Verificación: mensaje, registros de orders e inventory y MongoDB sin pedido.  
**P08 (CA08):** levantar payments y presionar de nuevo Confirmar. Verificación: mensaje de éxito y MongoDB con 1 pedido y 1 pago para esa clave.  
**P09 (CA09):** abrir Mi cuenta con ana. Verificación: pedidos y pagos en la página y registros de GraphQL, orders, inventory y payments.  
**P10 (CA10):** abrir Mi cuenta sin sesión. Verificación: aviso en la página.  
**P11 (CA11):** iniciar sesión con pedro y abrir Mi cuenta. Verificación: lista sin pedidos de ana.  
**P12 (CA12):** detener payments y abrir Mi cuenta con ana. Verificación: "Pago no disponible" y aviso. Restauración: levantar payments.  
**P13 (CA13):** abrir Mi cuenta con ana. Verificación: datos del perfil y registro de clients.  
**P14 (CA14):** cerrar sesión en Mi cuenta. Verificación: aviso en la página y registro de Auth con el token revocado.  
**P15 (CA15):** repetir P01, P05 y P09 en móvil emulado desde un estado inicial nuevo.  
**P16 (regresión del backend):** ejecutar tests/pruebas.py, que además cubre acceso directo a servicios privados, roles, pagos ajenos, límite de profundidad de GraphQL y registro.

## Ejecuciones previstas

**RUN01:** escritorio, desde estado inicial (python seed.py), pruebas P01 a P14.  
**RUN02:** móvil emulado, desde un estado inicial nuevo, prueba P15.  
**RUN03:** regresión del backend, prueba P16.

Una prueba se clasifica como aprobada, fallida, bloqueada o no ejecutada. Las pruebas de rechazo se consideran aprobadas cuando el sistema rechaza correctamente. Si una prueba da resultados distintos entre ejecuciones, se informa como intermitente.
