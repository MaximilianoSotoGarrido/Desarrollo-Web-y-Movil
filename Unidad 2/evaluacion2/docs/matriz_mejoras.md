# Matriz de mejoras — Recuperación Evaluación 2

| Campo | Valor |
|-------|-------|
| Equipo | S1 – XPL19 |
| Caso | 37 – OfiExpress (papelería) |
| Integrantes | **[COMPLETAR]** |
| Nota original | 4,6 (60,50/100) |
| Rama / commit evaluado | `mejora-backend` / **[COMPLETAR commit final]** |
| Video | **[COMPLETAR enlace]** |

## Diagnóstico inicial

Niveles de la Evaluación 2: C1=3, C2=2, C3=3, C4=2, C5=2, C6=2, C7.1=2, C7.2=4, C8=2, C9=3.

La retroalimentación pedía: matriz de permisos; probar rechazo de accesos directos, pedidos
ajenos, pagos repetidos y recuperación de dependencias; documentar el gestor de secretos con
un recorrido real; ampliar GraphQL. Al revisar el código se encontró además:

1. Claves de usuario en texto plano dentro de un diccionario del Auth Service (se perdían al reiniciar).
2. Secretos con valor de respaldo escrito en el código de los 7 servicios y un único secreto
   compartido por todos (si se filtraba uno, se podía llamar a cualquier servicio).
3. `GET /api/payments/pagos/{id}` no revisaba el dueño: un cliente podía ver el pago de otro.
4. El gateway publicaba `POST /api/inventory/reservar` a clientes: se podía descontar stock sin pedido.
5. El registro de clientes era público y aceptaba el `user_id` desde el navegador.
6. El GraphQL Gateway no verificaba ninguna firma: llamándolo directo se podía inventar la identidad.
7. Si payments respondía con error, orders dejaba el stock reservado.
8. No había forma de relacionar una acción con los logs de cada servicio y con el dato guardado.

Prioridad: primero seguridad (1–6) porque permiten leer o modificar datos ajenos; luego
consistencia (7) y por último evidencia (8 y pruebas).

## Mejoras

| Criterio | Brecha original | Mejora | Evidencia | Resultado | Minuto |
|----------|-----------------|--------|-----------|-----------|--------|
| C4 | Claves en texto plano y usuarios en memoria | Usuarios en MongoDB `ofiexpress_identity` con hash scrypt y sal por usuario; sesiones también en MongoDB | P07 (lectura en MongoDB), P05/P06, R01 | `password_hash` con formato `scrypt$sal$hash`; login válido 200 e inválido 401; login funciona después de reiniciar | [ ] |
| C4/C5 | Registro público con `user_id` elegido por el navegador | `POST /api/auth/registro`: Auth crea la identidad (rol siempre cliente) y el gateway crea el perfil con ese id | P09, P10, P11a, P11b | 201; repetido 409; enviar `roles: operador` no da permisos (403) | [ ] |
| C5 | Secretos de respaldo en el código y un secreto compartido | `generar_env.py` crea secretos aleatorios por instalación; un token y un secreto por servicio; cada servicio pide su secreto al arrancar | P32, P33, logs `[SECRET-MANAGER]` | Token inventado 403; token de inventory no lee el secreto del gateway (403); sin `.env` el servicio no arranca | [ ] |
| C5 | GraphQL sin verificación de firma | Middleware en `server.js` que exige el secreto de graphql | P31 | Llamada directa con identidad inventada: 403 | [ ] |
| C5 | Servicios privados llamables directo | Cada servicio valida el secreto propio (no uno compartido) | P28, P29, P30 | inventory, orders y auth directos: 403 | [ ] |
| C4/C8 | Pago visible para cualquier cliente | payments guarda `user_id` y filtra por titular | P19, P20 | Pago propio 200; ajeno 404 | [ ] |
| C4/C8 | `reservar` y crear pagos publicados al navegador | Se quitan de la matriz de rutas del gateway; solo orders los usa | P21, P22 | 404 desde el navegador | [ ] |
| C4 | Sin matriz de permisos | Tabla rol × verbo × ruta en README y en `RUTAS` del gateway | P23, P24, P25, README | Cliente crea/elimina producto 403; operador 201 | [ ] |
| C8 | Stock reservado si payments falla | orders libera el stock y no guarda el pedido si payments no responde o responde error | F01, F02, F03, F04–F06 | 502 con mensaje; stock igual; sin pedido a medias; al volver payments el mismo pedido se crea una vez | [ ] |
| C8 | Pagos repetidos sin prueba | Idempotencia en orders (clave) y en payments (`order_id`), comprobada en MongoDB | P15, P16 | Reintento devuelve el mismo pedido; 1 pedido y 1 pago | [ ] |
| C8 | Precio desde el navegador sin prueba | El total se calcula con el precio de inventory | P14 | Se envió precio 1 y total 1; total guardado 4290 | [ ] |
| C3 | Persistencia tras reinicio sin prueba | Prueba con reinicio real de auth, orders y payments | R01, R02, R03 | Usuario, pedido y pago siguen después de reiniciar | [ ] |
| C6 | GraphQL agregaba solo 2 servicios | `Pedido.pago` (payments) y `LineaPedido.nombre` (inventory); límite de profundidad 3; errores parciales | P34, P35, P36, P37 | Una consulta trae datos de 3 servicios; sin token 401; consulta profunda 400; pedro no ve pedidos de ana | [ ] |
| C9 | Sin trazabilidad entre navegador, logs y base de datos | `X-Request-ID` en gateway, propagado a todos los servicios y guardado en pedido y pago | P02, P13, logs | El mismo id aparece en la respuesta, en los logs de cada servicio y en MongoDB | [ ] |
| C9 | Pruebas sin registro de ejecución | Cada prueba guarda `tests/resultados/RUN-*.txt` con fecha, zona horaria y commit | carpeta `tests/resultados` | Resultados originales guardados | [ ] |

## Resultados de las pruebas

Ejecuciones sobre el commit `3f90923` (2026-12-07, zona -03:00, entorno local Windows), en `tests/resultados/`:

| Ejecución | Prueba | Resultado |
|-----------|--------|-----------|
| RUN-20261207-034711 | `pruebas.py` (P01–P38) | 39/39 PASS |
| RUN-20261207-034714 | `prueba_fallo.py` con payments detenido (F01–F03) | 3/3 PASS |
| RUN-20261207-034727 | `prueba_fallo.py --recuperacion` (F04–F06) | 3/3 PASS |
| RUN-20261207-034739 | `prueba_persistencia.py` tras reiniciar auth, orders y payments (R01–R03) | 3/3 PASS |

Estas ejecuciones las hizo el mismo equipo que implementó los cambios. Para el video se
recomienda repetirlas en vivo.

## Limitaciones pendientes

- La pasarela de pago sigue siendo un doble de prueba (sin proveedor real).
- Sin TLS (entorno local en 127.0.0.1).
- El administrador de secretos emula Vault; no se probó con HashiCorp Vault real.
- No se midió rendimiento en esta mejora (C7 no se intervino).
- Diagramas UML (C2) no actualizados en esta iteración.
