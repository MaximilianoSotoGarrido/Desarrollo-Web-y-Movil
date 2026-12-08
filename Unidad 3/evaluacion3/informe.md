# Informe Evaluación 3: integración frontend y backend con validación basada en evidencias

**Integrante:** Maximiliano Soto Garrido, único integrante  
**Sección y equipo:** Sección 1, equipo XPL19  
**Caso:** 37, papelería OfiExpress  
**Rama y versión final:** evaluacion3, commit b5ddde3  
**Docente:** Ernesto Vivanco

## 1. Caso y alcance

OfiExpress es una papelería que vende útiles de oficina y escolares (caso 37). Esta evaluación integra el frontend responsivo con el backend seguro construido en la Unidad 2 y demuestra, con evidencias, qué recorridos funcionan de punta a punta, bajo qué condiciones y con qué límites.

Se validaron 6 flujos desde el frontend: consultar catálogo, iniciar sesión, comprar productos, ver mis pedidos con su pago, ver mi perfil y cerrar sesión. Otros 2 flujos no tienen pantalla y se validaron solo por API: el registro de clientes y la administración de productos por el operador.

Los 3 recorridos críticos elegidos son consultar catálogo, porque es la lectura que ve todo visitante, comprar productos, porque cambia stock, pedidos y pagos, y ver mis pedidos con su pago, porque es un acceso protegido que junta datos de 3 servicios. Entre los 3 cubren lectura, cambio persistente de estado y acceso protegido, y pasan por inventory, orders, clients y payments.

### Inventario de flujos


**Tabla 1 “Inventario de flujos del caso”**

| Flujo | Requisito y objetivo | Rol y pantalla | Servicios | Datos afectados | Criticidad | Estado inicial | Criterios |
|---|---|---|---|---|---|---|---|
| F01 | R01 Consultar catálogo: ver productos y precios | Visitante, Productos | Gateway e inventory | Lectura de productos | Alta, es la entrada de toda compra | Integrado | CA01 y CA02 |
| F02 | R02 Iniciar sesión: obtener un token | Cliente, ventana Acceder | Gateway y Auth Service | Crea una sesión | Alta, sin sesión no hay compra | Integrado | CA03 |
| F03 | R03 Comprar productos: confirmar un pedido pagado | Cliente, Productos | Gateway, Auth, orders, inventory y payments | Stock, pedido y pago | Muy alta, afecta dinero y stock | Integrado sin código de seguimiento | CA04 a CA08 |
| F04 | R04 Ver mis pedidos con su pago | Cliente, Mi cuenta | Gateway, Auth y GraphQL (orders, inventory y payments) | Solo lectura | Alta, expone datos personales y de pago | No integrado | CA09 a CA12 |
| F05 | R05 Ver mi perfil | Cliente, Mi cuenta | Gateway y clients | Lectura del perfil | Media | No integrado | CA13 |
| F06 | R06 Cerrar sesión | Cliente, Mi cuenta | Gateway y Auth Service | Elimina la sesión | Media | No integrado | CA14 |
| F07 | R07 Registrarse | Visitante, sin pantalla | Gateway, Auth y clients | Crea usuario y perfil | Media | Solo API | Regresión |
| F08 | R08 Administrar productos | Operador, sin pantalla | Gateway e inventory | Crea, edita y elimina productos | Media | Solo API | Regresión |

*Fuente: elaboración propia.*

La única dependencia externa es la pasarela de pago del flujo F03, que en este proyecto es un doble de prueba. El criterio CA15 cubre la versión móvil de los 3 recorridos críticos.

### Componentes condicionales

La solución de la Unidad 2 no usa analítica ni gRPC en los flujos del cliente. La mensajería STOMP existe como un productor y un consumidor separados y no forma parte de estos recorridos. Por eso se mantienen fuera del alcance de esta evaluación y se declaran como límite, sin conclusiones sobre ellos.

## 2. Línea base y entorno

### Estado inicial

**Backend:** versión 151e0e3 de la rama main, con la mejora de la Evaluación 2 ya aplicada: claves con hash, secretos por servicio, propiedad de pedidos y pagos, compensación ante fallos y código de seguimiento X-Request-ID.  
**Frontend:** la página Productos ya llamaba al API Gateway para el catálogo, el inicio de sesión y la creación de pedidos. Faltaba ver los pedidos propios, el estado del pago, el perfil, cerrar sesión, mostrar el código de seguimiento y manejar la sesión expirada. Ninguna pantalla usaba GraphQL.  
**Problemas conocidos:** ninguna pantalla mostraba información de payments ni de clients, y un error del gateway no dejaba un código para buscar la solicitud en los registros.  
### Ficha del entorno

**Sistema:** Windows 11, Python 3.14, Node.js 24, MongoDB 9 local y Apache de XAMPP para el frontend.  
**Frontend:** carpeta Unidad 1/Semana 2, copiada en C:\xampp\htdocs\Semana 2 y abierta en http://localhost/semana%202/productos.php.  
**Backend:** carpeta Unidad 2/evaluacion2. Se instala con pip install -r requirements.txt y npm.cmd install en graphql-gateway, y se configura con python generar_env.py, que crea secretos nuevos sin dejarlos en el código.  
**Inicio:** powershell -ExecutionPolicy Bypass -File .\run_all.ps1 levanta los 8 servicios en orden.  
**Datos de prueba y restauración:** python seed.py deja el estado inicial: 6 productos (el cuaderno con stock 50 y la calculadora con 20), ana y pedro con rol cliente, carla con rol operador, y sin pedidos ni pagos.  
**Navegador:** panel de navegador Chromium, en escritorio con ventana de 1280 x 800 y en móvil emulado con 375 x 812.  
### Clasificación de componentes

**Reales:** API Gateway, Auth Service, inventory, orders, clients, payments, GraphQL Gateway y MongoDB.  
**Simulado propio:** el administrador de secretos imita la API de HashiCorp Vault sin ser Vault.  
**Doble de prueba:** la pasarela de pago dentro de payments aprueba si la credencial existe y el monto es válido. Las conclusiones de pago se limitan a ese contrato simulado.  
### Recorrido de las solicitudes

La página llama al API Gateway con un código de seguimiento. El gateway pide sus secretos al administrador de secretos y, si la ruta es protegida, pide al Auth Service que valide el token. Luego firma la llamada con el secreto del servicio destino, que verifica la firma, lee o escribe en su base de MongoDB y, si corresponde, llama a otros servicios con el mismo código. Para ver los pedidos, el gateway envía la consulta al GraphQL Gateway, que junta orders, inventory y payments.


**Figura 1 “Recorrido de las solicitudes de OfiExpress”**

![Figura 1 “Recorrido de las solicitudes de OfiExpress”](diagrama_recorrido.png)

*Fuente: elaboración propia a partir del código de la versión b5ddde3.*

## 3. Criterios y protocolo de pruebas

Los criterios y las pruebas están en protocolo_pruebas.md. Ese protocolo se escribió y se guardó en git (commit 3e523b3, a las 19:55) antes de la primera ejecución (19:56), así los criterios no se ajustaron al resultado. Después no se cambió ningún criterio.

Cada prueba se verifica combinando 3 fuentes: lo que muestra la página, los registros de cada servicio buscados por el código de seguimiento y una lectura de MongoDB hecha aparte de la pantalla. No se fijaron objetivos de tiempo ni de carga, por lo que no se sacan conclusiones de rendimiento.

### Criterios de aceptación

**CA01 (F01):** la página muestra los 6 productos que entrega inventory con su precio.  
**CA02 (F01):** si inventory no responde, la página muestra un error con un botón para reintentar y no queda en blanco.  
**CA03 (F02):** con clave incorrecta se muestra un error y no se guarda sesión.  
**CA04 (F03):** sin sesión, el pedido se rechaza con un mensaje y los productos del pedido se mantienen.  
**CA05 (F03):** con sesión, el pedido de 2 cuadernos queda pagado por $3.780, se guarda con el mismo código de seguimiento que muestra la página y el stock baja de 50 a 48.  
**CA06 (F03):** si se piden más unidades que el stock, el pedido se rechaza y el stock no cambia.  
**CA07 (F03):** si payments no responde, la página muestra un error, el stock no cambia y no se guarda el pedido.  
**CA08 (F03):** al reintentar cuando payments vuelve, se crea un solo pedido y un solo pago.  
**CA09 (F04):** Mi cuenta muestra los pedidos con el nombre de cada producto y el estado de su pago, en una sola consulta GraphQL a 3 servicios.  
**CA10 (F04):** sin sesión, Mi cuenta muestra un aviso y no muestra datos.  
**CA11 (F04):** otro cliente no ve los pedidos de ana.  
**CA12 (F04):** si payments no responde, los pedidos se muestran con “Pago no disponible” y un aviso de información incompleta.  
**CA13 (F05):** Mi cuenta muestra nombre, correo y dirección del cliente con sesión.  
**CA14 (F06):** al cerrar sesión, el token queda revocado y la página vuelve al aviso.  
**CA15 (F01, F03 y F04):** los recorridos críticos funcionan igual en escritorio (1280 x 800) y en móvil emulado (375 x 812).  
### Fichas de prueba


**Tabla 2 “Fichas de las pruebas planificadas”**

| Prueba | Criterio | Precondiciones | Procedimiento | Resultado esperado | Verificación | Restauración |
|---|---|---|---|---|---|---|
| P01 | CA01 | Estado inicial, todos los servicios arriba, visitante | Abrir Productos | 6 productos con precio | Página y registro de inventory | No cambia datos |
| P02 | CA02 | Inventory detenido | Abrir Productos y luego Reintentar con inventory arriba | Error con Reintentar y luego 6 productos | Página y 502 en el gateway | Levantar inventory |
| P03 | CA03 | Visitante | Acceder con ana y clave incorrecta | Error y sin token | Página y registro de Auth | No cambia datos |
| P04 | CA04 | Sin sesión, catálogo cargado | Agregar 2 cuadernos y confirmar | 401 y pedido conservado | Página y gateway | No cambia datos |
| P05 | CA05 | Pedido de P04 en el panel, cuaderno con stock 50 | Acceder con ana y 1234 y confirmar | Pagado por $3.780, stock 48 | Página, 5 servicios y MongoDB | python seed.py |
| P06 | CA06 | Sesión de ana, calculadora con stock 20 | Pedir 21 calculadoras | Rechazo y stock 20 | Página y MongoDB | No cambia datos |
| P07 | CA07 | Sesión de ana, payments detenido | Confirmar 1 set de lápices | Error, stock igual, sin pedido | Página, orders, inventory y MongoDB | Levantar payments |
| P08 | CA08 | P07 recién ejecutada, payments arriba | Confirmar de nuevo | 1 pedido y 1 pago | Página y MongoDB | python seed.py |
| P09 | CA09 | Sesión de ana con pedidos | Abrir Mi cuenta | Pedidos con nombre y pago | Página y registros de GraphQL y 3 servicios | No cambia datos |
| P10 | CA10 | Sin sesión | Abrir Mi cuenta | Aviso sin datos | Página | No cambia datos |
| P11 | CA11 | Pedro sin pedidos, ana con pedidos | Acceder con pedro y abrir Mi cuenta | Sin pedidos de ana | Página, orders y MongoDB | No cambia datos |
| P12 | CA12 | Sesión de ana, payments detenido | Actualizar Mis pedidos | Pago no disponible y aviso | Página y registro de GraphQL | Levantar payments |
| P13 | CA13 | Sesión de ana | Abrir Mi cuenta | Nombre, correo y dirección | Página, clients y MongoDB | No cambia datos |
| P14 | CA14 | Sesión de ana | Cerrar sesión y reutilizar el token anterior | Aviso y 401 con el token anterior | Página, Auth y MongoDB | Iniciar sesión de nuevo |
| P15 | CA15 | Móvil emulado, estado inicial nuevo | Repetir P01, P05 y P09 | Igual que en escritorio, sin desplazamiento horizontal | Página, capturas, registros y MongoDB | python seed.py |
| P16 | Regresión | Estado inicial, todos los servicios | Ejecutar tests/pruebas.py | 39 comprobaciones aprobadas | Archivo de resultados | python seed.py |

*Fuente: elaboración propia.*

## 4. Estrategia de integración

Se integró por incrementos, partiendo del flujo que ya existía y agregando primero lo común a todas las pantallas. Antes de cada incremento se revisaron los contratos que usa la página: rutas, verbos, campos y errores del gateway, y el esquema GraphQL del GraphQL Gateway.


**Tabla 3 “Bitácora de integración”**

| Incremento | Fecha y versión | Flujos | Diferencia de contrato | Cambio realizado | Prueba | Estado | Siguiente acción |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-08, commit 2c56414 | F03 a F06 | En GraphQL el nombre del producto y el pago pueden llegar vacíos si un servicio falla, y un 401 con sesión guardada indica sesión expirada | js/api.js común con token y código de seguimiento, página Mi cuenta con perfil, pedidos por GraphQL y cierre de sesión, y textos “Producto” y “Pago no disponible” cuando faltan datos | P01 a P14 (RUN01) | Aprobado con 2 incidencias | Corregir INC01 e INC02 |
| 2 | 2026-12-08, commit b5ddde3 | F03 | Ninguna | Nueva clave de reintento al cambiar el carrito y mensaje de error sin repetir | P06 a P08 (RUN04), P15 (RUN02) y P16 (RUN03) | Aprobado | Ninguna |

*Fuente: elaboración propia.*

## 5. Resultados

### Registro de ejecuciones


**Tabla 4 “Ejecuciones realizadas”**

| Ejecución | Fecha y hora | Versión | Entorno y ventana | Pruebas | Evidencias | Resultado |
|---|---|---|---|---|---|---|
| RUN01 | 2026-12-08, 19:56 a 19:59 | 3e523b3 (código de 2c56414 más el protocolo) | Local, escritorio 1280 x 800 | P01 a P14 | E01 a E15 | 14 de 14 aprobadas, 2 incidencias |
| RUN02 | 2026-12-08, 20:00 a 20:01 | b5ddde3 | Local, móvil emulado 375 x 812 | P15 | E16 a E18 y 3 capturas | Aprobada |
| RUN04 | 2026-12-08, 20:01 | b5ddde3 | Local, escritorio 1280 x 800 | P06 a P08 repetidas | E19 | Aprobada |
| RUN03 | 2026-12-08, 20:01 | b5ddde3 | Local, sin navegador | P16 | E20 | 39 de 39 aprobadas |

*Fuente: elaboración propia.*

Todas las horas son de Chile (UTC menos 3 horas) y corresponden al registro de cada evidencia. RUN02 y RUN03 partieron de un estado inicial nuevo con python seed.py. Los recorridos críticos se ejecutaron 2 veces desde un estado inicial controlado, en RUN01 y en RUN02, y no hubo resultados intermitentes.

Cada archivo de evidencia trae fecha, hora, versión, navegador, ventana, ejecutor, lo que mostró la página, los registros de los servicios con el mismo código de seguimiento y la lectura de MongoDB. El índice está en evidencias/indice.md.

### Resultados por prueba


**Tabla 5 “Resultado observado de cada prueba”**

| Prueba | Resultado | Lo observado | Evidencia |
|---|---|---|---|
| P01 | Aprobada | 6 productos en pantalla y consulta registrada en inventory | E01 |
| P02 | Aprobada | “No se pudo cargar el catálogo.” con Reintentar y luego 6 productos | E02 y E03 |
| P03 | Aprobada | Error de credenciales y sin token guardado | E04 |
| P04 | Aprobada | 401 del gateway y pedido conservado en el panel | E05 |
| P05 | Aprobada | Pedido ORD-30D42413 pagado por $3.780, mismo código en 5 servicios y en MongoDB, stock de 50 a 48 | E06 |
| P06 | Aprobada | Stock insuficiente, calculadora sigue en 20 y sin pedido | E07 |
| P07 | Aprobada | Error de pagos, stock descontado y devuelto (60), sin pedido | E08 |
| P08 | Aprobada | 1 pedido (ORD-765A19F0) y 1 pago | E09 |
| P09 | Aprobada | 2 pedidos con nombre desde inventory y pago desde payments | E10 |
| P10 | Aprobada | Aviso de sesión y sin datos | E14 |
| P11 | Aprobada | Pedro sin pedidos y sin ver los de ana | E15 |
| P12 | Aprobada | “Pago no disponible” y aviso de información incompleta | E12 |
| P13 | Aprobada | Nombre, correo y dirección de ana | E11 |
| P14 | Aprobada | Aviso tras cerrar sesión y 401 al reutilizar el token | E13 |
| P15 | Aprobada | Catálogo, compra y mis pedidos en móvil sin desplazamiento horizontal | E16 a E18 |
| P16 | Aprobada | 39 de 39 comprobaciones del backend | E20 |

*Fuente: elaboración propia.*

La regresión P16 también cubre controles que no tienen pantalla: acceso directo a servicios privados, roles de operador, pagos ajenos, registro, límite de profundidad de GraphQL y política del administrador de secretos.

## 6. Incidencias y correcciones


**Tabla 6 “Registro de incidencias”**

| Incidencia | Origen | Impacto | Causa | Corrección | Nueva ejecución | Regresión | Estado |
|---|---|---|---|---|---|---|---|
| INC01 Clave de reintento reutilizada al cambiar el carrito | RUN01, E08 | Alto: podría devolver un pedido viejo con otro carrito | Confirmada: en productos.js la clave solo se borraba al tener éxito | La clave se borra al agregar, quitar o cambiar la cantidad (commit b5ddde3) | RUN04, E19: la clave queda vacía al cambiar el carrito | RUN03 aprobada | Cerrada |
| INC02 Mensaje “intente nuevamente” repetido | RUN01, E08 | Bajo: solo claridad | Confirmada: el backend ya incluía la frase y la página la repetía | La página agrega “Tu pedido se mantiene en el panel.” (commit b5ddde3) | RUN04, E19 | RUN03 aprobada | Cerrada |

*Fuente: elaboración propia.*

Además se observó que, cuando un servicio está detenido, el mensaje de error tarda entre 2 y 9 segundos en aparecer. La hipótesis, no confirmada, es que Windows reintenta la conexión al puerto cerrado antes de informar el error. Como no se fijó un objetivo de tiempo, queda como acción pendiente y no como fallo.

## 7. Indicadores


**Tabla 7 “Indicadores de la validación”**

| Indicador | Cálculo | Resultado |
|---|---|---|
| Cobertura del diseño | Requisitos con criterios y pruebas desde el frontend (6) / requisitos en alcance (8) | 75 % |
| Ejecución del plan | Pruebas distintas con resultado aprobado o fallido (16) / pruebas planificadas (16). Bloqueadas 0, no ejecutadas 0 | 100 % |
| Aprobación observada | Pruebas distintas aprobadas (16) / pruebas distintas ejecutadas (16) | 100 % |
| Logro demostrado | Requisitos demostrados con evidencia suficiente (6) / requisitos en alcance (8) | 75 % |

*Fuente: elaboración propia.*

Una prueba se cuenta como aprobada solo si pasa en todas sus ejecuciones. Las repeticiones de RUN02 y RUN04 se cuentan aparte y también fueron aprobadas. R07 y R08 quedan parcialmente demostrados porque no tienen pantalla. Estos porcentajes describen esta muestra en este entorno y no equivalen a la probabilidad de éxito en producción.

## 8. Conclusiones y limitaciones

### Matriz de conclusiones


**Tabla 8 “Conclusiones por requisito”**

| Requisito | Afirmación | Criterios | Ejecuciones y evidencias | Resultado | Límite de validez | Riesgo pendiente | Próxima acción |
|---|---|---|---|---|---|---|---|
| R01 Catálogo | El catálogo se carga desde inventory y se recupera si inventory vuelve | CA01, CA02 y CA15 | RUN01 y RUN02, E01 a E03 y E16 | Demostrado | Pocos datos, un usuario a la vez | Carga con muchos usuarios | Medir con carga |
| R02 Sesión | La clave incorrecta no crea sesión | CA03 | RUN01, E04 | Demostrado | No se probó el vencimiento de 15 minutos | Token vencido sin aviso | Probar el vencimiento natural |
| R03 Compra | Precio del servidor, sin sobreventa, compensación ante fallo y un solo pedido por reintento | CA04 a CA08 y CA15 | RUN01, RUN02 y RUN04, E05 a E09, E17 y E19 | Demostrado con pago simulado | Pasarela simulada, entorno local | Integración con un proveedor real | Usar un sandbox de pago |
| R04 Mis pedidos | Agrega 3 servicios, exige sesión, no muestra pedidos ajenos y avisa si falla payments | CA09 a CA12 y CA15 | RUN01 y RUN02, E10, E12, E14, E15 y E18 | Demostrado | Límite de profundidad probado solo por API | Ninguno identificado | Mantener la regresión |
| R05 Perfil | Muestra solo el perfil propio | CA13 | RUN01, E11 | Demostrado en escritorio | No repetido en móvil | Ninguno identificado | Repetir en móvil |
| R06 Cerrar sesión | El token queda revocado | CA14 | RUN01, E13 | Demostrado en escritorio | No repetido en móvil | Ninguno identificado | Repetir en móvil |
| R07 Registro | Crea usuario con rol cliente | Regresión | RUN03, E20 | Parcialmente demostrado | Solo por API | Sin pantalla | Crear pantalla de registro |
| R08 Productos | Solo el operador administra productos | Regresión | RUN03, E20 | Parcialmente demostrado | Solo por API | Sin pantalla | Crear pantalla de operador |

*Fuente: elaboración propia.*

### Conclusión global

En el entorno local evaluado, los recorridos de catálogo, compra y consulta de pedidos con su pago funcionan desde el frontend hasta los servicios reales y MongoDB, con permisos, agregación y manejo de fallos verificados por evidencia cruzada entre página, registros y base de datos. No se concluye nada sobre rendimiento, carga, conexión cifrada ni proveedor de pago real.

### Amenazas a la validez

Los datos son pocos y ficticios. Todo corre en un solo equipo local sin TLS. El móvil es emulado en el navegador y no es un teléfono físico. La pasarela de pago es un doble de prueba. Quien ejecutó las pruebas es el mismo que implementó los flujos. Las acciones en la página se dispararon desde la consola del navegador usando los mismos botones y formularios, no con clics físicos, por lo que el video complementa mostrando la ejecución manual.

### Acciones pendientes

Agregar pantallas para el registro y la administración de productos, medir los tiempos de respuesta cuando un servicio está detenido y bajar esa espera, probar el vencimiento natural del token, usar Vault real y TLS, y conectar una pasarela de pago en modo sandbox.

## 9. Entregables y contribuciones

**Aplicación integrada:** código del frontend en Unidad 1/Semana 2 y del backend en Unidad 2/evaluacion2, versión final b5ddde3 de la rama evaluacion3. Los contratos están en el README del backend (rutas y permisos) y en graphql-gateway/server.js (esquema GraphQL).  
**Matriz de trazabilidad:** matriz_trazabilidad.csv, anexo editable.  
**Paquete de evidencias:** carpeta evidencias con su índice, 20 registros y 3 capturas de móvil.  
**Pruebas y reproducción:** tests/pruebas.py, prueba_fallo.py y prueba_persistencia.py del backend, el protocolo manual en protocolo_pruebas.md y el procedimiento de restauración con python seed.py.  
**Bitácora y contribuciones:** todo el trabajo lo realizó Maximiliano Soto Garrido, único integrante, como queda en el historial de commits de la rama evaluacion3.  
