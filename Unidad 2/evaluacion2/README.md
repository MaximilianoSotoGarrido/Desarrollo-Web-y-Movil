# Backend OfiExpress — Evaluación 2 (Unidad 2)

Backend seguro del caso 37 (Papelería **OfiExpress**): API Gateway, Auth Service,
administrador de secretos, GraphQL Gateway y cuatro microservicios privados
(`inventory`, `orders`, `clients`, `payments`), más mensajería asíncrona STOMP.
El frontend de `Unidad 1/Semana 2` llama solo al API Gateway, que tiene CORS
habilitado únicamente para el origen local del frontend.

La matriz de mejoras de la recuperación está en [docs/matriz_mejoras.md](docs/matriz_mejoras.md).

## Requisitos

- Python 3.11+
- Node.js 18+ (para el GraphQL Gateway)
- MongoDB Community corriendo en `mongodb://localhost:27017`
- (Opcional) Un broker STOMP, p. ej. ActiveMQ, en `127.0.0.1:61613` para la mensajería

## Instalación

```bash
# Desde esta carpeta (Unidad 2/evaluacion2)
pip install -r requirements.txt

cd graphql-gateway
npm.cmd install          # en Windows use npm.cmd (npm.ps1 suele estar bloqueado)
cd ..

# Genera el .env con secretos aleatorios nuevos (una vez por instalación)
python generar_env.py
```

El archivo `.env` no se sube al repositorio. Para rotar los secretos se borra `.env`,
se vuelve a ejecutar `generar_env.py` y se reinician los servicios.

## Puertos y servicios

| Servicio            | Carpeta           | Puerto | Acceso                         |
|---------------------|-------------------|--------|--------------------------------|
| Administrador de secretos | `secret-manager`  | 8200   | Interno (token por servicio) |
| Auth Service        | `auth-service`    | 8100   | Interno (secreto del gateway)  |
| inventory           | `inventory`       | 9000   | Interno (secreto de inventory) |
| orders              | `orders`          | 9100   | Interno (secreto de orders)    |
| clients             | `clients`         | 9200   | Interno (secreto de clients)   |
| payments            | `payments`        | 9300   | Interno (secreto de payments)  |
| GraphQL Gateway     | `graphql-gateway` | 8090   | Interno (secreto de graphql)   |
| **API Gateway**     | `gateway`         | 8000   | **Público (único expuesto)**   |

Solo el API Gateway (`:8000`) se expone al navegador. El resto escucha en `127.0.0.1`.

## Orden de arranque

### Opción A — todo de una vez (Windows)

Desde esta carpeta:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1
```

Carga el `.env` y abre una ventana por servicio en el orden correcto (primero el
administrador de secretos, porque los demás le piden sus secretos al arrancar).

### Opción B — una terminal por servicio

Cargue primero las variables del `.env` en cada terminal y luego, dentro de cada carpeta:

```bash
cd secret-manager && python -m uvicorn secret_manager:app --host 127.0.0.1 --port 8200   # primero
cd auth-service && python -m uvicorn auth_service:app --host 127.0.0.1 --port 8100
cd inventory && python -m uvicorn inventory:app --host 127.0.0.1 --port 9000
cd orders    && python -m uvicorn orders:app    --host 127.0.0.1 --port 9100
cd clients   && python -m uvicorn clients:app   --host 127.0.0.1 --port 9200
cd payments  && python -m uvicorn payments:app  --host 127.0.0.1 --port 9300
cd graphql-gateway && node server.js
cd gateway && python -m uvicorn gateway:app --host 0.0.0.0 --port 8000                    # último
```

Si falta una variable o el administrador de secretos no responde, el servicio no arranca
(no hay valores de respaldo escritos en el código).

Con todo arriba, cargue los datos de prueba (también sirve para volver al estado inicial):

```bash
python seed.py
```

## Usuarios de prueba (datos ficticios)

| Usuario | Clave     | Rol      | user_id |
|---------|-----------|----------|---------|
| ana     | 1234      | cliente  | USR-001 |
| pedro   | 5678      | cliente  | USR-002 |
| carla   | oper123   | operador | USR-003 |

Las claves se guardan en `ofiexpress_identity.usuarios` solo como hash scrypt con sal
aleatoria (`scrypt$sal$hash`). Los clientes nuevos se registran por `POST /api/auth/registro`
y siempre quedan con rol `cliente`.

## Matriz de permisos (rol × verbo × ruta)

Definida en `RUTAS` de `gateway/gateway.py`. Lo que no aparece en la tabla no se publica (404).

| Método | Ruta en el gateway                 | Visitante | Cliente | Operador | Servicio  |
|--------|------------------------------------|:---------:|:-------:|:--------:|-----------|
| POST   | /api/auth/login                    | ✔ | ✔ | ✔ | auth      |
| POST   | /api/auth/registro                 | ✔ | ✔ | ✔ | auth + clients |
| POST   | /api/auth/logout                   | — | ✔ | ✔ | auth      |
| GET    | /api/inventory/productos           | ✔ | ✔ | ✔ | inventory |
| POST   | /api/inventory/productos           | 401 | 403 | ✔ | inventory |
| PUT    | /api/inventory/productos/{sku}     | 401 | 403 | ✔ | inventory |
| DELETE | /api/inventory/productos/{sku}     | 401 | 403 | ✔ | inventory |
| GET    | /api/clients/perfil                | 401 | ✔ (solo el propio) | ✔ (solo el propio) | clients |
| GET    | /api/orders/pedidos                | 401 | ✔ (solo los propios) | ✔ (solo los propios) | orders |
| GET    | /api/orders/pedidos/{id}           | 401 | ✔ propio / 404 ajeno | ✔ propio / 404 ajeno | orders |
| POST   | /api/orders/pedidos                | 401 | ✔ | ✔ | orders    |
| GET    | /api/payments/pagos/{order_id}     | 401 | ✔ propio / 404 ajeno | ✔ propio / 404 ajeno | payments |
| POST   | /api/graphql                       | 401 | ✔ | ✔ | graphql   |
| POST   | /api/inventory/reservar, /liberar  | 404 | 404 | 404 | solo orders (interno) |
| POST   | /api/payments/pagos                | 404 | 404 | 404 | solo orders (interno) |

## Secretos por servicio

El administrador de secretos entrega a cada servicio solo lo que necesita, según su token:

| Servicio | Puede leer | Para qué |
|----------|-----------|----------|
| gateway  | secreto de auth y de cada servicio privado | firmar cada llamada con el secreto del destino |
| auth     | secreto de auth | verificar que lo llama el gateway |
| inventory| secreto de inventory | verificar quién lo llama |
| orders   | secretos de orders, inventory y payments | verificar llamadas y llamar a inventory y payments |
| clients  | secreto de clients | verificar quién lo llama |
| payments | secreto de payments y API key de la pasarela | verificar llamadas y cobrar |
| graphql  | secretos de graphql, inventory, orders y payments | verificar llamadas y agregar datos |

Un token no puede leer el secreto de otro servicio (403).

## Trazabilidad (X-Request-ID)

El gateway asigna un `X-Request-ID` a cada solicitud (o usa el que envía el frontend),
lo devuelve en la respuesta y lo propaga a todos los servicios. Cada línea de log lleva
ese id, por ejemplo `[ORDERS] [REQ-982E242ECC] MongoDB ofiexpress_orders.pedidos: insertado ...`,
y el pedido y el pago guardan el mismo valor en el campo `request_id`. Así se relaciona la
acción del navegador con los logs y con el registro en MongoDB.

## GraphQL

Consultas: `catalogo`, `misPedidos` y `resumen`. `Pedido.pago` se resuelve en payments y
`LineaPedido.nombre` en inventory, así una consulta agrega los tres servicios. Profundidad
máxima: 3 (`resumen > pedidos > items > nombre`). Si payments falla, `pago` llega en `null`
junto con un error en `errors`, en vez de presentarse como dato completo.

## Pruebas

Con los servicios arriba y `python seed.py` recién ejecutado:

```bash
python tests/pruebas.py                     # 39 comprobaciones (P01-P38)
python tests/prueba_fallo.py                # con la ventana de payments CERRADA
python tests/prueba_fallo.py --recuperacion # después de volver a levantar payments
python tests/prueba_persistencia.py         # después de reiniciar auth, orders y payments (sin seed)
```

Cada ejecución queda guardada en `tests/resultados/RUN-<fecha>-<hora>.txt` con fecha,
zona horaria y commit. Las pruebas leen MongoDB solo para verificar persistencia de forma
independiente de la respuesta HTTP.

## Registros de cada servicio

Cada ventana muestra líneas con su etiqueta y el id de la solicitud: `[GATEWAY]`,
`[SECRET-MANAGER]`, `[AUTH]`, `[INVENTORY]`, `[ORDERS]`, `[CLIENTS]`, `[PAYMENTS]` y
`[GRAPHQL]`. Ahí se ve la entrega de secretos, la autenticación, el enrutamiento y cada
consulta o escritura en MongoDB.

## Mensajería STOMP (integración asíncrona)

Con un broker STOMP activo, en dos terminales:

```bash
python stomp/consumidor.py
python stomp/productor.py --formato json --id 1001 --cliente "Ana Rivas" --monto 3780
```

## Limitaciones conocidas

- La pasarela de pago es un doble de prueba (`cobrar_en_pasarela`): aprueba si la credencial
  existe y el monto es válido. No demuestra integración con un proveedor real.
- Sin TLS: todo corre en `127.0.0.1` en un entorno local.
- El administrador de secretos emula la API de Vault; no es HashiCorp Vault real.
- Si clients falla justo después de crear la identidad en el registro, la identidad queda
  creada sin perfil (no hay compensación en ese paso).
