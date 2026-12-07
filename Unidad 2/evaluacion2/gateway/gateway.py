"""
API Gateway de OfiExpress.

Unico punto de entrada publico del backend. Responsabilidades:
  - Distinguir rutas publicas (catalogo, login, registro) de rutas de cliente y
    de operador, segun la tabla RUTAS (rol x verbo x ruta).
  - Validar el token del cliente por introspeccion contra el Auth Service.
  - Obtener los secretos desde el administrador de secretos con su propio token.
  - Firmar cada llamada interna con el secreto del servicio destino
    (X-Gateway-Secret) y propagar la identidad verificada; descarta cualquier
    cabecera de identidad que venga del navegador.
  - Asignar a cada solicitud un X-Request-ID que viaja a todos los servicios y
    vuelve al navegador, para relacionar la accion con los logs y la base de datos.

Levantar:
    uvicorn gateway:app --host 0.0.0.0 --port 8000
"""
import os
import re
import uuid

import httpx
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, EmailStr

app = FastAPI(
    title="API Gateway OfiExpress",
    description="Enrutamiento y control de acceso al backend de la papeleria OfiExpress.",
)

# CORS: el navegador solo deja que la pagina del frontend llame al gateway
# si el gateway autoriza ese origen. Solo se permite el frontend local.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://127.0.0.1",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

security = HTTPBearer(auto_error=False)

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://127.0.0.1:8100")
VAULT_ADDR = os.getenv("VAULT_ADDR", "http://127.0.0.1:8200")
VAULT_TOKEN = os.getenv("VAULT_TOKEN_GATEWAY", "")

# Destino interno de cada subsistema privado.
SERVICIOS = {
    "inventory": os.getenv("INVENTORY_URL", "http://127.0.0.1:9000"),
    "orders": os.getenv("ORDERS_URL", "http://127.0.0.1:9100"),
    "clients": os.getenv("CLIENTS_URL", "http://127.0.0.1:9200"),
    "payments": os.getenv("PAYMENTS_URL", "http://127.0.0.1:9300"),
}
GRAPHQL_URL = os.getenv("GRAPHQL_URL", "http://127.0.0.1:8090")

# Matriz de permisos: (metodo, servicio, prefijo) -> nivel de acceso.
# publico   = sin token (visitante)
# cliente   = token valido de cualquier rol
# operador  = token valido con rol operador
# Lo que no esta en la tabla NO se publica (404): por ejemplo reservar stock,
# liberar stock o crear pagos, que solo hacen los servicios internos.
RUTAS = [
    ("GET", "inventory", "productos", "publico"),    # catalogo publico
    ("POST", "inventory", "productos", "operador"),  # alta de producto
    ("PUT", "inventory", "productos", "operador"),
    ("DELETE", "inventory", "productos", "operador"),
    ("GET", "clients", "perfil", "cliente"),
    ("GET", "orders", "pedidos", "cliente"),
    ("POST", "orders", "pedidos", "cliente"),
    ("GET", "payments", "pagos", "cliente"),
]

PATRON_RID = re.compile(r"^[A-Za-z0-9-]{6,64}$")


@app.middleware("http")
async def asignar_request_id(request: Request, call_next):
    """Usa el X-Request-ID del frontend si es valido; si no, crea uno nuevo."""
    rid = request.headers.get("X-Request-ID", "")
    if not PATRON_RID.match(rid):
        rid = "REQ-" + uuid.uuid4().hex[:10].upper()
    request.state.rid = rid
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


def log(rid, mensaje):
    print(f"[GATEWAY] [{rid}] {mensaje}", flush=True)


async def get_gateway_secrets(rid):
    """Obtiene los secretos del gateway desde el administrador de secretos."""
    url = f"{VAULT_ADDR}/v1/secret/data/gateway"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url, headers={"X-Vault-Token": VAULT_TOKEN})
    except httpx.RequestError:
        log(rid, "Secret Manager no responde")
        raise HTTPException(status_code=503, detail="No fue posible acceder al administrador de secretos")
    if response.status_code != 200:
        log(rid, f"Secret Manager rechazo la solicitud ({response.status_code})")
        raise HTTPException(status_code=503, detail="Secreto del gateway no disponible")
    log(rid, "Secret Manager entrego los secretos del gateway")
    return response.json()["data"]["data"]


async def llamar_auth(ruta, cuerpo, secrets_gw, rid):
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            return await client.post(
                f"{AUTH_SERVICE_URL}{ruta}",
                json=cuerpo,
                headers={"X-Gateway-Auth-Secret": secrets_gw["auth_introspection_secret"],
                         "X-Request-ID": rid},
            )
    except httpx.RequestError:
        log(rid, "Auth Service no responde")
        raise HTTPException(status_code=502, detail="Auth Service no disponible")


async def introspectar(token: str, secrets_gw, rid):
    response = await llamar_auth("/introspect", {"token": token}, secrets_gw, rid)
    identidad = response.json()
    if identidad.get("active"):
        log(rid, f"Auth Service valido el token: usuario {identidad['username']}, roles {identidad['roles']}")
    else:
        log(rid, "Auth Service informo token invalido o expirado")
    return identidad


def clasificar(metodo: str, servicio: str, recurso: str):
    """Devuelve el nivel de acceso de la ruta o None si no esta publicada."""
    for m, s, prefijo, nivel in RUTAS:
        if m == metodo and s == servicio and recurso.startswith(prefijo):
            return nivel
    return None


async def construir_contexto(nivel: str, servicio: str, credentials, secrets_gw, rid):
    """Verifica identidad segun el nivel y arma las cabeceras internas para el servicio destino."""
    headers = {"X-Gateway-Secret": secrets_gw[f"{servicio}_secret"], "X-Service-Name": "gateway",
               "X-Request-ID": rid}
    if nivel == "publico":
        log(rid, "Ruta publica, no requiere token")
        return headers
    if credentials is None:
        log(rid, "Ruta protegida sin token, se rechaza con 401")
        raise HTTPException(status_code=401, detail="Bearer token requerido")
    log(rid, "Ruta protegida, se pide validacion del token al Auth Service")
    identidad = await introspectar(credentials.credentials, secrets_gw, rid)
    if not identidad.get("active", False):
        raise HTTPException(status_code=401, detail="Token invalido o expirado")
    if nivel == "operador" and "operador" not in identidad.get("roles", []):
        log(rid, f"El usuario {identidad['username']} no tiene rol operador, se rechaza con 403")
        raise HTTPException(status_code=403, detail="Requiere rol operador")
    headers["X-Authenticated-User"] = identidad["username"]
    headers["X-Authenticated-Client"] = identidad["user_id"]
    headers["X-Authenticated-Roles"] = ",".join(identidad["roles"])
    return headers


@app.get("/health")
def health():
    return {"status": "OK", "service": "api-gateway"}


@app.post("/api/auth/login")
async def login(request: Request):
    """Login publico: el gateway firma la llamada al Auth Service con su secreto."""
    rid = request.state.rid
    log(rid, "POST /api/auth/login, se envia al Auth Service")
    secrets_gw = await get_gateway_secrets(rid)
    try:
        cuerpo = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="JSON invalido")
    upstream = await llamar_auth("/login", cuerpo, secrets_gw, rid)
    log(rid, f"Respuesta del Auth Service al login: {upstream.status_code}")
    return Response(content=upstream.content, status_code=upstream.status_code,
                    media_type="application/json")


@app.post("/api/auth/logout")
async def logout(request: Request, credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Cierra la sesion: el token queda revocado en el Auth Service."""
    rid = request.state.rid
    if credentials is None:
        raise HTTPException(status_code=401, detail="Bearer token requerido")
    secrets_gw = await get_gateway_secrets(rid)
    await llamar_auth("/logout", {"token": credentials.credentials}, secrets_gw, rid)
    log(rid, "Sesion cerrada a pedido del usuario")
    return {"message": "Sesion finalizada"}


class RegistroIn(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6)
    nombre: str = Field(min_length=1)
    email: EmailStr
    direccion: str = Field(min_length=1)


@app.post("/api/auth/registro", status_code=201)
async def registro(datos: RegistroIn, request: Request):
    """Registro publico: crea la identidad en Auth (rol cliente) y luego el perfil en clients."""
    rid = request.state.rid
    log(rid, f"POST /api/auth/registro de '{datos.username}'")
    secrets_gw = await get_gateway_secrets(rid)
    r = await llamar_auth("/registro", {"username": datos.username, "password": datos.password},
                          secrets_gw, rid)
    if r.status_code != 201:
        return Response(content=r.content, status_code=r.status_code, media_type="application/json")
    user_id = r.json()["user_id"]
    perfil = {"user_id": user_id, "nombre": datos.nombre, "email": datos.email, "direccion": datos.direccion}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            rc = await client.post(f"{SERVICIOS['clients']}/registro", json=perfil,
                                   headers={"X-Gateway-Secret": secrets_gw["clients_secret"],
                                            "X-Service-Name": "gateway", "X-Request-ID": rid})
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Servicio clients no disponible")
    log(rid, f"Registro completo: identidad {user_id} en Auth y perfil en clients ({rc.status_code})")
    return Response(content=rc.content, status_code=rc.status_code, media_type="application/json")


@app.api_route("/api/graphql", methods=["POST"])
async def graphql_proxy(request: Request, credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Las consultas GraphQL requieren cliente autenticado."""
    rid = request.state.rid
    log(rid, "POST /api/graphql")
    secrets_gw = await get_gateway_secrets(rid)
    headers = await construir_contexto("cliente", "graphql", credentials, secrets_gw, rid)
    body = await request.body()
    headers["content-type"] = "application/json"
    log(rid, f"Enrutando a GraphQL Gateway: {GRAPHQL_URL}/graphql")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            upstream = await client.post(f"{GRAPHQL_URL}/graphql", content=body, headers=headers)
    except httpx.RequestError:
        log(rid, "GraphQL Gateway no responde")
        raise HTTPException(status_code=502, detail="GraphQL Gateway no disponible")
    log(rid, f"Respuesta del GraphQL Gateway: {upstream.status_code}")
    return Response(content=upstream.content, status_code=upstream.status_code,
                    media_type="application/json")


@app.api_route("/api/{servicio}/{recurso:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(servicio: str, recurso: str, request: Request,
                credentials: HTTPAuthorizationCredentials = Depends(security)):
    rid = request.state.rid
    destino = SERVICIOS.get(servicio)
    if destino is None:
        raise HTTPException(status_code=404, detail="Servicio no publicado")

    nivel = clasificar(request.method, servicio, recurso)
    log(rid, f"{request.method} /api/{servicio}/{recurso}, nivel de acceso: {nivel}")
    if nivel is None:
        log(rid, "Ruta no publicada en la matriz de permisos, se rechaza con 404")
        raise HTTPException(status_code=404, detail="Ruta no publicada")

    secrets_gw = await get_gateway_secrets(rid)
    headers = await construir_contexto(nivel, servicio, credentials, secrets_gw, rid)

    content_type = request.headers.get("content-type")
    if content_type:
        headers["content-type"] = content_type
    body = await request.body()

    log(rid, f"Enrutando a {servicio}: {destino}/{recurso}")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            upstream = await client.request(
                method=request.method,
                url=f"{destino}/{recurso}",
                params=request.query_params,
                content=body,
                headers=headers,
            )
    except httpx.RequestError:
        log(rid, f"El servicio {servicio} no responde, se informa 502")
        raise HTTPException(status_code=502, detail=f"Servicio {servicio} no disponible")

    log(rid, f"Respuesta de {servicio}: {upstream.status_code}")
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type", "application/json"),
    )
