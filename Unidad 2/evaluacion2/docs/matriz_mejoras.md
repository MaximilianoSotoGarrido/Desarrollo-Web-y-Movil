# Matriz de mejoras del backend

**Integrante:** Maximiliano Soto Garrido  
**Sección y equipo:** Sección 1, equipo XPL19  
**Caso:** 37, papelería OfiExpress  
**Nota original:** 4,6  
**Rama entregada:** main, commit bc76bec

## Mejoras por criterio

Los minutos corresponden al video de demostración.

| Criterio | Brecha original | Mejora | Evidencia | Resultado | Minuto |
|---|---|---|---|---|---|
| C1 | Sin registro ni cierre de sesión en el API Gateway | Rutas de registro y logout, documentadas en el README | Salida de pruebas.py (P38) | Logout 200; el token deja de servir (401) | 02:15 |
| C3 | Usuarios y sesiones del Auth Service en memoria | Persistencia en MongoDB | Código del Auth Service y colección usuarios en Compass | Usuarios guardados en MongoDB | 00:40 / 02:21 |
| C4 | Contraseñas en texto plano | Hash scrypt con una sal distinta por usuario | Función hash_clave y campo password_hash de ana en Compass | La clave se guarda como hash | 00:40 / 02:21 |
| C4 | Cualquier cliente podía ver el pago de otro | consultar_pago filtra por titular | Código de payments y prueba P20 | HTTP 404 | 01:28 / 03:50 |
| C5 | Secretos escritos en el código y compartidos | Un secreto por servicio (POLITICAS y generar_env.py) | Código del administrador de secretos y prueba P33 | HTTP 403 | 00:57 / 02:15 |
| C5 | Rutas internas expuestas al navegador | Tabla RUTAS y firma obligatoria en servicios privados | Código del gateway y prueba P28 | HTTP 403 | 01:17 / 04:03 |
| C6 | GraphQL sin agregación real ni protección | Firma del API Gateway y resumen con orders, inventory y payments | Función verificarFirma y prueba P34 | Pedidos con nombre de producto y estado de pago | 01:46 / 04:18 |
| C8 | Si fallaba el pago, el stock quedaba descontado | Compensación con la función liberar | Código de orders y prueba_fallo.py con payments cerrado | HTTP 502; stock sin cambios; sin pedido a medias | 01:37 / 03:10 |
| C9 | Pocas pruebas y sin forma de seguir una solicitud | Pruebas guardadas en tests/resultados y X-Request-ID | pruebas.py y X-Request-ID en registros y en Compass | 39/39 PASS; la compra se sigue de principio a fin | 02:15 / 02:40 |

C2 (UML y límites de microservicios) y C7 (analítica y gRPC) no se modificaron en esta entrega.

La persistencia después de reiniciar, el rechazo de compras sin stock, el cobro único de un pedido repetido y el precio tomado desde inventory se comprueban en las pruebas automáticas, cuyos resultados están en tests/resultados.

## Resultado de las pruebas

**Pruebas de integración:** 39 de 39 aprobadas.  
**Fallo del servicio de pagos:** 3 de 3 aprobadas.  
**Recuperación del servicio de pagos:** 3 de 3 aprobadas.  
**Persistencia después de reiniciar:** 3 de 3 aprobadas.

## Pendiente para una próxima entrega

El pago sigue siendo simulado, no hay conexión cifrada porque todo corre en el equipo local, y no se actualizaron los diagramas ni se hicieron mediciones de rendimiento.
