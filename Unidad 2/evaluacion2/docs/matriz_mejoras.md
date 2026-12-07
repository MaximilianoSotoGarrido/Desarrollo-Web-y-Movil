# Matriz de mejoras del backend

**Integrante:** Maximiliano Soto Garrido  
**Sección y equipo:** Sección 1, equipo XPL19  
**Caso:** 37, papelería OfiExpress  
**Nota original:** 4,6  
**Rama entregada:** mejora-backend

## Mejoras por criterio

**C1 Servicios y contratos:** Agregamos las operaciones de registro y cierre de sesión al API Gateway y dejamos documentadas en el README todas las rutas con su método, el rol que las puede usar y la respuesta que entrega.

**C2 UML y límites de microservicios:** No se modificó en esta entrega.

**C3 Sistemas y persistencia:** Los usuarios y las sesiones del Auth Service ahora se guardan en MongoDB, porque antes estaban en memoria y se perdían al reiniciar. Lo comprobamos reiniciando los servicios y verificando que el usuario, su pedido y su pago seguían existiendo.

**C4 Stakeholders y seguridad:** Las contraseñas ahora se guardan con hash scrypt y una sal distinta por usuario, en lugar de texto plano. Además, cada cliente solo puede ver sus propios pagos, ya que antes cualquiera podía consultar el pago de otro. El registro pasa por el Auth Service y siempre crea usuarios con rol cliente, así nadie puede darse permisos de operador. Lo comprobamos con pruebas de login correcto e incorrecto, consulta de pedidos y pagos ajenos, y un cliente intentando crear o eliminar productos.

**C5 API Gateway y secretos:** Quitamos los secretos que estaban escritos en el código. Ahora se generan al instalar el proyecto con generar_env.py y cada servicio tiene su propio secreto, que pide al administrador de secretos al arrancar. También cerramos las rutas internas que el navegador no debía usar, como reservar stock o crear pagos, y el GraphQL Gateway ahora rechaza llamadas que no vienen del API Gateway. Lo comprobamos llamando directamente a cada servicio privado sin la firma correcta y pidiendo secretos con un token que no corresponde.

**C6 Agregaciones GraphQL:** La consulta de resumen ahora junta información de tres servicios: los pedidos desde orders, el nombre de cada producto desde inventory y el estado del pago desde payments. Además, rechaza consultas sin sesión y consultas demasiado profundas. Lo comprobamos con una consulta completa como cliente, una sin sesión y una que supera el límite de profundidad.

**C7 Analítica y gRPC:** No se modificó en esta entrega.

**C8 Backend completo e integración:** Si el servicio de pagos falla, ahora el pedido se cancela y el stock vuelve a su cantidad original, en vez de quedar descontado. También comprobamos que un pedido repetido no se cobra dos veces y que el total siempre se calcula con el precio del inventario, aunque el navegador envíe otro precio. Lo comprobamos apagando el servicio de pagos durante una compra y volviéndolo a encender.

**C9 Pruebas y reproducibilidad:** Ampliamos las pruebas automáticas para cubrir seguridad, fallos y persistencia, y cada ejecución queda guardada en la carpeta tests/resultados con su fecha y versión. Además, cada solicitud lleva un identificador que aparece en los registros de todos los servicios y en la base de datos, lo que permite seguir una compra de principio a fin.

## Resultado de las pruebas

**Pruebas de integración:** 39 de 39 aprobadas.  
**Fallo del servicio de pagos:** 3 de 3 aprobadas.  
**Recuperación del servicio de pagos:** 3 de 3 aprobadas.  
**Persistencia después de reiniciar:** 3 de 3 aprobadas.

## Pendiente para una próxima entrega

El pago sigue siendo simulado, no hay conexión cifrada porque todo corre en el equipo local, y no se actualizaron los diagramas ni se hicieron mediciones de rendimiento.
