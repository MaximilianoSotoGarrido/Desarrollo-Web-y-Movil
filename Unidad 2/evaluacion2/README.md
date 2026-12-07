# Backend OfiExpress, Evaluación 2 (Unidad 2)

Backend del caso 37, papelería **OfiExpress**. Está formado por un API Gateway, un Auth Service, un administrador de secretos, un GraphQL Gateway y cuatro microservicios privados (inventory, orders, clients y payments), además de mensajería STOMP. El frontend de `Unidad 1/Semana 2` llama solamente al API Gateway.

La matriz de mejoras de la recuperación está en [docs/matriz_mejoras.md](docs/matriz_mejoras.md).

## Requisitos

Se necesita Python 3.11 o superior, Node.js 18 o superior y MongoDB corriendo en `mongodb://localhost:27017`. Para la mensajería también se necesita un broker STOMP, por ejemplo ActiveMQ, en `127.0.0.1:61613`.

## Instalación

Desde la carpeta `Unidad 2/evaluacion2`:

```bash
pip install -r requirements.txt

cd graphql-gateway
npm.cmd install
cd ..

python generar_env.py
```

El último comando crea el archivo `.env` con secretos nuevos y aleatorios. Ese archivo no se sube a GitHub. Para cambiar los secretos se borra `.env`, se vuelve a ejecutar `generar_env.py` y se reinician los servicios.

## Servicios y puertos

**API Gateway:** puerto 8000, es el único que se expone al navegador.  
**Administrador de secretos:** puerto 8200, interno.  
**Auth Service:** puerto 8100, interno.  
**inventory:** puerto 9000, interno.  
**orders:** puerto 9100, interno.  
**clients:** puerto 9200, interno.  
**payments:** puerto 9300, interno.  
**GraphQL Gateway:** puerto 8090, interno.

Los servicios internos solo escuchan en `127.0.0.1` y rechazan cualquier llamada que no traiga su secreto.

## Cómo levantar el sistema

La forma más simple en Windows es ejecutar, desde la carpeta `evaluacion2`:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1
```

Este script carga el `.env` y abre una ventana por servicio. Primero levanta el administrador de secretos, porque los demás servicios le piden sus secretos al arrancar, y al final levanta el API Gateway.

También se puede levantar cada servicio en su propia terminal, cargando antes las variables del `.env`:

```bash
cd secret-manager && python -m uvicorn secret_manager:app --host 127.0.0.1 --port 8200
cd auth-service && python -m uvicorn auth_service:app --host 127.0.0.1 --port 8100
cd inventory && python -m uvicorn inventory:app --host 127.0.0.1 --port 9000
cd orders && python -m uvicorn orders:app --host 127.0.0.1 --port 9100
cd clients && python -m uvicorn clients:app --host 127.0.0.1 --port 9200
cd payments && python -m uvicorn payments:app --host 127.0.0.1 --port 9300
cd graphql-gateway && node server.js
cd gateway && python -m uvicorn gateway:app --host 0.0.0.0 --port 8000
```

Si falta una variable o el administrador de secretos no responde, el servicio no arranca, porque no hay secretos de respaldo escritos en el código.

Con todo levantado se cargan los datos de prueba. Este mismo comando sirve para volver al estado inicial:

```bash
python seed.py
```

## Usuarios de prueba

**ana:** clave 1234, rol cliente.  
**pedro:** clave 5678, rol cliente.  
**carla:** clave oper123, rol operador.

Las claves se guardan en MongoDB solo como hash scrypt con una sal distinta por usuario. Los clientes nuevos se registran en `POST /api/auth/registro` y siempre quedan con rol cliente.

## Permisos por rol

Los permisos están definidos en la tabla `RUTAS` de `gateway/gateway.py`. Cualquier ruta que no esté en esa tabla no se publica y responde 404.

**Visitante (sin sesión):** puede ver el catálogo, iniciar sesión y registrarse.  
**Cliente:** además puede ver su perfil, crear pedidos, ver sus pedidos y sus pagos, usar GraphQL y cerrar sesión. Si intenta ver un pedido o un pago de otra persona recibe 404, y si intenta crear, editar o eliminar productos recibe 403.  
**Operador:** puede hacer lo mismo que un cliente y además crear, editar y eliminar productos.  
**Solo servicios internos:** reservar y liberar stock y crear pagos. El navegador no tiene acceso a estas rutas, que solo usa orders.

## Secretos por servicio

Cada servicio tiene su propio token y el administrador de secretos solo le entrega lo que necesita.

**gateway:** recibe el secreto del Auth Service y el de cada servicio privado, para firmar cada llamada con el secreto del destino.  
**auth, inventory y clients:** reciben solo su propio secreto, para verificar quién los llama.  
**orders:** recibe su secreto y los de inventory y payments, porque los llama al crear un pedido.  
**payments:** recibe su secreto y la clave de la pasarela de pago.  
**graphql:** recibe su secreto y los de inventory, orders y payments, porque junta datos de los tres.

Si un servicio pide un secreto que no le corresponde, recibe 403.

## Seguimiento de una solicitud

El gateway le asigna a cada solicitud un identificador (`X-Request-ID`), lo devuelve al navegador y lo envía a todos los servicios. Cada línea de registro muestra ese identificador, y el pedido y el pago lo guardan en el campo `request_id`. Así se puede seguir una compra desde el navegador hasta la base de datos.

## GraphQL

Tiene tres consultas: `catalogo`, `misPedidos` y `resumen`. Cada pedido trae el nombre de sus productos desde inventory y el estado de su pago desde payments, por lo que una sola consulta junta datos de tres servicios. La profundidad máxima permitida es 3, y si payments falla el pago aparece vacío junto con un mensaje de error.

## Pruebas

Con los servicios levantados y `python seed.py` recién ejecutado:

```bash
python tests/pruebas.py
python tests/prueba_fallo.py
python tests/prueba_fallo.py --recuperacion
python tests/prueba_persistencia.py
```

La primera ejecuta las pruebas de integración. La segunda se ejecuta con la ventana de payments cerrada y la tercera después de volver a abrirla. La última se ejecuta después de reiniciar auth, orders y payments, sin volver a ejecutar `seed.py`.

Cada ejecución queda guardada en `tests/resultados` con su fecha, hora y versión del código.

## Mensajería STOMP

Con un broker STOMP activo, en dos terminales:

```bash
python stomp/consumidor.py
python stomp/productor.py --formato json --id 1001 --cliente "Ana Rivas" --monto 3780
```

## Limitaciones

La pasarela de pago es simulada, por lo que no se probó con un proveedor real. Todo corre en el equipo local sin conexión cifrada, y el administrador de secretos imita a Vault pero no es HashiCorp Vault. Además, si clients falla justo después de crear el usuario en el registro, el usuario queda creado sin perfil.
