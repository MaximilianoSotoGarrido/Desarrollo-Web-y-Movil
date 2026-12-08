# Informe Evaluación 3: integración frontend y backend con evidencias

**Integrante:** Maximiliano Soto Garrido, único integrante  
**Sección y equipo:** Sección 1, equipo XPL19  
**Caso:** 37, papelería OfiExpress  
**Repositorio:** MaximilianoSotoGarrido/Desarrollo-Web-y-Movil, rama evaluacion3  
**Versión final evaluada:** commit b5ddde3  
**Fecha de las ejecuciones:** 2026-12-08, zona horaria de Chile (UTC menos 3 horas)

## 1. Caso y alcance

OfiExpress vende útiles de oficina y escolares. El objetivo de esta evaluación es demostrar qué recorridos del cliente funcionan de punta a punta, desde la página web hasta los servicios del backend y la base de datos, y con qué evidencia se sostiene cada conclusión.

Se validaron 6 flujos desde el frontend: consultar catálogo, iniciar sesión, comprar productos, ver mis pedidos con su pago, ver mi perfil y cerrar sesión. Otros 2 flujos no tienen pantalla y se validaron solo por API: el registro de clientes y la administración de productos por el operador.

Los 3 recorridos críticos son consultar catálogo, porque es la lectura que ve todo visitante, comprar productos, porque cambia stock, pedidos y pagos, y ver mis pedidos con su pago, porque es un acceso protegido que junta datos de 3 servicios.

## 2. Línea base (estado inicial)

**Backend al inicio:** versión 151e0e3 de la rama main, con la mejora de la Evaluación 2 ya aplicada (claves con hash, secretos por servicio, propiedad de pedidos y pagos, compensación ante fallos y código de seguimiento X-Request-ID).

**Frontend al inicio:** la página Productos ya llamaba al API Gateway para el catálogo, el inicio de sesión y la creación de pedidos. Faltaba ver los pedidos propios, el estado del pago, el perfil, cerrar sesión, mostrar el código de seguimiento y manejar la sesión expirada. No había ninguna pantalla que usara GraphQL.

**Problemas conocidos al inicio:** ninguna pantalla mostraba información de payments ni de clients, y un error del gateway no dejaba un código con el cual buscar la solicitud en los registros.

## 3. Entorno y reproducción

**Sistema:** Windows 11, Python 3.14, Node.js 24, MongoDB 9 local, Apache de XAMPP para el frontend.  
**Frontend:** carpeta Unidad 1/Semana 2, copiada en C:\xampp\htdocs\Semana 2 y abierta en http://localhost/semana%202/productos.php.  
**Backend:** carpeta Unidad 2/evaluacion2. Se instala con pip install -r requirements.txt y npm.cmd install en graphql-gateway, y se configura con python generar_env.py, que crea secretos nuevos sin dejarlos en el código.  
**Inicio:** powershell -ExecutionPolicy Bypass -File .\run_all.ps1, que levanta los 8 servicios en orden.  
**Datos de prueba y restauración:** python seed.py deja el estado inicial: 6 productos (el cuaderno con stock 50 y la calculadora con 20), los usuarios ana y pedro con rol cliente, carla con rol operador, y sin pedidos ni pagos.  
**Navegador:** panel de navegador Chromium, en escritorio con ventana de 1280 x 800 y en móvil emulado con 375 x 812.

**Clasificación de componentes:**

**Reales:** API Gateway, Auth Service, inventory, orders, clients, payments, GraphQL Gateway y MongoDB.  
**Simulado propio:** el administrador de secretos imita la API de HashiCorp Vault sin ser Vault.  
**Doble de prueba:** la pasarela de pago dentro de payments aprueba si la credencial existe y el monto es válido. Las conclusiones de pago se limitan a ese contrato simulado.  
**Analítica y gRPC:** la solución de la Unidad 2 no los usa en los flujos del cliente. La mensajería STOMP existe como productor y consumidor separados y no forma parte de estos recorridos, por lo que queda fuera del alcance.

**Recorrido de una solicitud:** la página llama al API Gateway con un código de seguimiento. El gateway pide sus secretos al administrador de secretos y, si la ruta es protegida, pide al Auth Service que valide el token. Luego firma la llamada con el secreto del servicio destino. Ese servicio verifica la firma, lee o escribe en su base de MongoDB y, si corresponde, llama a otros servicios con el mismo código. Para ver los pedidos, el gateway envía la consulta al GraphQL Gateway, que junta orders, inventory y payments.

## 4. Inventario de flujos

**F01 Consultar catálogo.** Requisito R01. Objetivo: ver productos y precios. Rol: visitante. Pantalla: Productos. Servicios: gateway e inventory por HTTP. Datos: lectura de productos. Criticidad alta, porque es la entrada de toda compra. Estado inicial: integrado. Dependencia externa: ninguna. Criterios: CA01 y CA02.

**F02 Iniciar sesión.** Requisito R02. Objetivo: obtener un token. Rol: cliente. Pantalla: ventana Acceder. Servicios: gateway y Auth Service. Datos: crea una sesión. Criticidad alta, porque sin sesión no hay compra. Estado inicial: integrado. Criterio: CA03.

**F03 Comprar productos.** Requisito R03. Objetivo: confirmar un pedido pagado. Rol: cliente. Pantalla: Productos. Servicios: gateway, Auth Service, orders, inventory y payments. Datos: descuenta stock, crea pedido y pago. Criticidad muy alta, porque un fallo afecta dinero y stock. Estado inicial: integrado sin código de seguimiento. Dependencia externa: pasarela de pago simulada. Criterios: CA04 a CA08.

**F04 Ver mis pedidos con su pago.** Requisito R04. Objetivo: revisar pedidos y su pago. Rol: cliente. Pantalla: Mi cuenta. Servicios: gateway, Auth Service y GraphQL Gateway, que junta orders, inventory y payments. Datos: solo lectura. Criticidad alta, porque expone datos personales y de pago. Estado inicial: no integrado. Criterios: CA09 a CA12.

**F05 Ver mi perfil.** Requisito R05. Rol: cliente. Pantalla: Mi cuenta. Servicios: gateway y clients. Datos: lectura del perfil. Criticidad media. Estado inicial: no integrado. Criterio: CA13.

**F06 Cerrar sesión.** Requisito R06. Rol: cliente. Pantalla: Mi cuenta. Servicios: gateway y Auth Service. Datos: elimina la sesión. Criticidad media. Estado inicial: no integrado. Criterio: CA14.

**F07 Registrarse.** Requisito R07. Rol: visitante. Sin pantalla. Servicios: gateway, Auth Service y clients. Validado solo por API en la regresión.

**F08 Administrar productos.** Requisito R08. Rol: operador. Sin pantalla. Servicios: gateway e inventory. Validado solo por API en la regresión.

## 5. Criterios y protocolo

Los criterios de aceptación CA01 a CA15 y las pruebas P01 a P16 están en protocolo_pruebas.md. Ese protocolo se escribió y se guardó en git (commit 3e523b3) antes de la primera ejecución, así los criterios no se ajustaron al resultado. Después no se cambió ningún criterio.

Cada prueba se verifica combinando 3 fuentes: lo que muestra la página, los registros de cada servicio buscados por el código de seguimiento y una lectura de MongoDB hecha aparte de la pantalla.

No se fijaron objetivos de tiempo ni de carga, por lo que este informe no saca conclusiones de rendimiento.

## 6. Estrategia de integración y bitácora

Se integró por incrementos, partiendo del flujo que ya existía y agregando primero lo común a todas las pantallas.

**Incremento 1 (commit 2c56414):** se creó js/api.js, que hace todas las llamadas al gateway, agrega el token si hay sesión y envía un código de seguimiento WEB-... que el gateway propaga a todos los servicios. Se creó la página Mi cuenta con perfil, pedidos por GraphQL y cierre de sesión, y se agregó el enlace en el menú de todas las páginas. Diferencias de contrato encontradas: en GraphQL el nombre del producto y el pago pueden llegar vacíos si un servicio falla, así que la página muestra "Producto" y "Pago no disponible" en lugar de romperse. Además, un 401 con sesión guardada ahora borra la sesión del navegador, para tratar la sesión expirada. Pruebas: P01 a P14 en RUN01.

**Incremento 2 (commit b5ddde3):** corrección de las incidencias INC01 e INC02 encontradas en RUN01. Pruebas: repetición en RUN04 y regresión del backend en RUN03.

## 7. Registro de ejecuciones

**RUN01:** escritorio 1280 x 800, versión 3e523b3 (mismo código que 2c56414 más el protocolo), desde estado inicial. Pruebas P01 a P14. Evidencias E01 a E15. Resultado: 14 de 14 aprobadas, con 2 incidencias observadas fuera de los criterios.

**RUN02:** móvil emulado 375 x 812, versión b5ddde3, desde un estado inicial nuevo. Prueba P15, que repite P01, P05 y P09. Evidencias E16 a E18 con capturas. Resultado: aprobada.

**RUN03:** regresión del backend con tests/pruebas.py, versión b5ddde3, desde estado inicial. Prueba P16. Evidencia E20. Resultado: 39 de 39 comprobaciones aprobadas.

**RUN04:** escritorio, versión b5ddde3. Repetición de P06, P07 y P08 para comprobar la corrección de INC01 e INC02. Evidencia E19. Resultado: aprobada.

Los recorridos críticos se ejecutaron 2 veces desde un estado inicial controlado: compra y mis pedidos en RUN01 y en RUN02, y catálogo en RUN01 y en RUN02. No hubo resultados intermitentes.

El detalle de cada ejecución está en la carpeta evidencias, con fecha, hora, versión, navegador, ventana, ejecutor, lo observado, los registros por código de seguimiento y la lectura de MongoDB. El índice está en evidencias/indice.md.

## 8. Resultados por prueba

**P01 catálogo:** aprobada. La página muestra los 6 productos y el registro de inventory confirma la consulta (E01).  
**P02 catálogo con inventory caído:** aprobada. Aparece "No se pudo cargar el catálogo." con Reintentar, y al levantar inventory el reintento carga los 6 productos (E02 y E03).  
**P03 clave incorrecta:** aprobada. Mensaje de error y sin token guardado (E04).  
**P04 compra sin sesión:** aprobada. El gateway responde 401 y el pedido se mantiene en el panel (E05).  
**P05 compra con sesión:** aprobada. Pedido de $3.780 pagado, guardado con el mismo código que muestra la página, y stock del cuaderno de 50 a 48 (E06).  
**P06 más unidades que el stock:** aprobada. Mensaje de stock insuficiente, stock de la calculadora sigue en 20 y no se crea pedido (E07).  
**P07 compra con payments caído:** aprobada. Mensaje de error, inventory registra el descuento y la devolución, el stock vuelve a 60 y no se guarda el pedido (E08).  
**P08 reintento con payments de vuelta:** aprobada. Se crea un solo pedido y un solo pago (E09).  
**P09 mis pedidos con su pago:** aprobada. Una consulta GraphQL trae pedidos de orders, nombres de inventory y pagos de payments (E10).  
**P10 Mi cuenta sin sesión:** aprobada. Aviso y sin datos (E14).  
**P11 pedidos ajenos:** aprobada. Pedro no ve los 2 pedidos de ana (E15).  
**P12 mis pedidos con payments caído:** aprobada. Pedidos con "Pago no disponible" y aviso de información incompleta (E12).  
**P13 perfil:** aprobada (E11).  
**P14 cerrar sesión:** aprobada. El token anterior queda rechazado con 401 (E13).  
**P15 móvil:** aprobada. Catálogo, compra y mis pedidos funcionan en 375 x 812 sin desplazamiento horizontal (E16 a E18).  
**P16 regresión del backend:** aprobada, 39 de 39 (E20). Además cubre acceso directo a servicios privados, roles de operador, pagos ajenos, registro, límite de profundidad de GraphQL y política del administrador de secretos.

## 9. Incidencias y correcciones

**INC01 Clave de reintento reutilizada.** Origen: RUN01, evidencia E08. Síntoma: después de un pedido rechazado por stock se cambió el contenido del pedido y la página siguió usando la misma clave de reintento (WEB-1796770666518). Impacto: si un envío anterior se hubiera guardado sin que llegara la respuesta, el servidor devolvería el pedido viejo aunque el carrito fuera otro. Prioridad alta, porque afecta compras. Causa confirmada: en productos.js la clave solo se borraba al tener éxito y no al cambiar el carrito. Corrección: la clave se borra al agregar, quitar o cambiar la cantidad de un producto (commit b5ddde3). Nueva ejecución: RUN04, evidencia E19, donde la clave queda vacía al cambiar el carrito y el pedido nuevo se guarda con una clave distinta. Regresión: RUN03 aprobada. Estado final: cerrada.

**INC02 Mensaje de error repetido.** Origen: RUN01, evidencia E08. Síntoma: el mensaje decía "intente nuevamente" 2 veces, porque el backend ya lo incluía y la página lo volvía a agregar. Impacto bajo, solo de claridad. Corrección: la página ahora agrega "Tu pedido se mantiene en el panel." (commit b5ddde3). Nueva ejecución: RUN04, evidencia E19. Estado final: cerrada.

**Observación sin corregir:** cuando un servicio está detenido, el mensaje de error tarda varios segundos en aparecer (entre 2 y 9 segundos según la prueba). Hipótesis no confirmada: Windows reintenta la conexión al puerto cerrado antes de informar el error. No se fijó un objetivo de tiempo, así que queda como acción pendiente y no como fallo.

## 10. Indicadores

**Cobertura del diseño:** 6 requisitos con criterios y pruebas desde el frontend de 8 en alcance, es decir 75 %. R07 y R08 solo tienen pruebas de API.  
**Ejecución del plan:** 16 pruebas distintas con resultado aprobado o fallido de 16 planificadas, es decir 100 %. Bloqueadas: 0. No ejecutadas: 0.  
**Aprobación observada:** 16 aprobadas de 16 ejecutadas, es decir 100 %. Las repeticiones de RUN02 y RUN04 se cuentan aparte y también fueron aprobadas. Una prueba se considera aprobada solo si pasa en todas sus ejecuciones.  
**Logro demostrado:** 6 requisitos demostrados de 8, es decir 75 %. R07 y R08 quedan parcialmente demostrados porque no tienen pantalla.

Estos porcentajes describen esta muestra en este entorno y no equivalen a la probabilidad de éxito en producción.

## 11. Conclusiones por flujo

**F01 Consultar catálogo:** demostrado en el entorno evaluado, en escritorio y móvil, incluida la recuperación cuando inventory vuelve. No se probó con muchos usuarios a la vez.  
**F02 Iniciar sesión:** demostrado para clave correcta e incorrecta. No se probó el vencimiento natural de 15 minutos del token, solo la revocación al cerrar sesión.  
**F03 Comprar productos:** demostrado: precio calculado en el servidor, stock sin sobreventa, compensación si payments falla y un solo pedido y pago por reintento. Límite: el pago es un doble de prueba, así que no demuestra integración con un proveedor real.  
**F04 Ver mis pedidos con su pago:** demostrado: agregación real de 3 servicios, rechazo sin sesión, sin pedidos ajenos y aviso cuando payments falla. El rechazo de consultas demasiado profundas se probó solo por API.  
**F05 Ver mi perfil y F06 Cerrar sesión:** demostrados en escritorio.  
**F07 Registrarse y F08 Administrar productos:** parcialmente demostrados, solo por API.

**Conclusión global:** en el entorno local evaluado, los recorridos de catálogo, compra y consulta de pedidos con su pago funcionan desde el frontend hasta los servicios reales y MongoDB, con permisos, agregación y manejo de fallos verificados por evidencia cruzada entre página, registros y base de datos. No se concluye nada sobre rendimiento, carga, conexión cifrada ni proveedor de pago real.

## 12. Amenazas a la validez

Los datos son pocos y ficticios. Todo corre en un solo equipo local sin TLS. El móvil es emulado en el navegador, no un teléfono físico. La pasarela de pago es un doble de prueba. Quien ejecutó las pruebas es el mismo que implementó los flujos. Las acciones en la página se dispararon desde la consola del navegador usando los mismos botones y formularios, no con clics físicos, por lo que el video complementa mostrando la ejecución manual.

## 13. Acciones pendientes

Agregar pantallas para registro y administración de productos, medir tiempos de respuesta ante servicios caídos y bajar la espera, probar el vencimiento natural del token, usar Vault real y TLS, y conectar una pasarela de pago en modo sandbox.

## 14. Contribuciones

Todo el trabajo lo realizó Maximiliano Soto Garrido, único integrante, como queda en el historial de commits de la rama evaluacion3.
