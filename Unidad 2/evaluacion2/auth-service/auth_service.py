"""
Auth Service de OfiExpress.

Autentica usuarios, emite tokens opacos de corta vida y los valida por
introspeccion. Solo responde a quien presente el secreto compartido con el
gateway (cabecera X-Gateway-Auth-Secret), de modo que el navegador nunca puede
llamar directamente a este servicio.

Cambios de la mejora:
  - Usuarios en MongoDB (ofiexpress_identity), ya no en un diccionario.
  - Las claves se guardan con hash scrypt y sal aleatoria por usuario;
    nunca se guarda ni se compara la clave en texto plano.
  - Las sesiones tambien quedan en MongoDB: sobreviven a un reinicio.
  - El secreto del gateway se pide al administrador de secretos al arrancar.

Levantar:
    uvicorn auth_service:app --host 127.0.0.1 --port 8100
"""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import os
import secrets

import httpx
from fastapi import FastAPI, HTTPException, Header
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DB_NAME = "ofiexpress_identity"
VAULT_ADDR = os.getenv("VAULT_ADDR", "http://127.0.0.1:8200")
VAULT_TOKEN = os.getenv("VAULT_TOKEN_AUTH", "")

TOKEN_LIFETIME_MINUTES = 15

client = None
usuarios = None
sesiones = None
AUTH_INTROSPECTION_SECRET = None


def hash_clave(clave: str, sal: bytes | None = None) -> str:
    """Hash scrypt (adaptativo, con costo de CPU y memoria) con sal aleatoria."""
    if sal is None:
        sal = os.urandom(16)
    h = hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=1)
    return f"scrypt${sal.hex()}${h.hex()}"


def verificar_clave(clave: str, guardado: str) -> bool:
    try:
        _, sal_hex, _ = guardado.split("$")
    except ValueError:
        return False
    return secrets.compare_digest(hash_clave(clave, bytes.fromhex(sal_hex)), guardado)


async def cargar_secretos():
    """Pide al administrador de secretos el secreto compartido con el gateway."""
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.get(f"{VAULT_ADDR}/v1/secret/data/auth", headers={"X-Vault-Token": VAULT_TOKEN})
    if r.status_code != 200:
        raise RuntimeError(f"El administrador de secretos respondio {r.status_code}")
    print("[AUTH] Secreto del gateway obtenido desde el administrador de secretos", flush=True)
    return r.json()["data"]["data"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, usuarios, sesiones, AUTH_INTROSPECTION_SECRET
    AUTH_INTROSPECTION_SECRET = (await cargar_secretos())["auth_introspection_secret"]
    client = AsyncIOMotorClient(MONGODB_URI)
    usuarios = client[DB_NAME]["usuarios"]
    sesiones = client[DB_NAME]["sesiones"]
    await usuarios.create_index("username", unique=True)
    await sesiones.create_index("token", unique=True)
    yield
    client.close()


app = FastAPI(
    title="Auth Service OfiExpress",
    description="Autenticacion de usuarios e introspeccion de tokens de sesion.",
    lifespan=lifespan,
)


class LoginRequest(BaseModel):
    username: str
    password: str


class RegistroRequest(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6, description="Minimo 6 caracteres")


class IntrospectionRequest(BaseModel):
    token: str


def verificar_gateway(x_gateway_auth_secret: str, rid: str):
    """Rechaza cualquier llamada que no provenga del gateway autorizado."""
    if not secrets.compare_digest(x_gateway_auth_secret, AUTH_INTROSPECTION_SECRET):
        print(f"[AUTH] [{rid}] Llamada rechazada, no trae el secreto del gateway", flush=True)
        raise HTTPException(status_code=403, detail="Gateway no autorizado")


@app.post("/login")
async def login(request: LoginRequest, x_gateway_auth_secret: str = Header(default=""),
                x_request_id: str = Header(default="-")):
    verificar_gateway(x_gateway_auth_secret, x_request_id)
    user = await usuarios.find_one({"username": request.username})
    if user is None or not verificar_clave(request.password, user["password_hash"]):
        # Mismo mensaje para usuario inexistente o clave incorrecta.
        print(f"[AUTH] [{x_request_id}] Autenticacion fallida para '{request.username}'", flush=True)
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")
    access_token = secrets.token_urlsafe(32)
    expira = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_LIFETIME_MINUTES)
    await sesiones.insert_one({
        "token": access_token,
        "user_id": user["user_id"],
        "username": user["username"],
        "roles": user["roles"],
        "expires_at": expira,
    })
    print(f"[AUTH] [{x_request_id}] Autenticacion correcta de '{user['username']}' (hash scrypt verificado), "
          f"token emitido por {TOKEN_LIFETIME_MINUTES} min", flush=True)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": TOKEN_LIFETIME_MINUTES * 60,
    }


@app.post("/registro", status_code=201)
async def registro(request: RegistroRequest, x_gateway_auth_secret: str = Header(default=""),
                   x_request_id: str = Header(default="-")):
    """Crea una identidad nueva. El rol siempre es 'cliente': no se acepta desde el navegador."""
    verificar_gateway(x_gateway_auth_secret, x_request_id)
    if await usuarios.find_one({"username": request.username}):
        raise HTTPException(status_code=409, detail="El usuario ya existe")
    user_id = "USR-" + secrets.token_hex(4).upper()
    await usuarios.insert_one({
        "username": request.username,
        "password_hash": hash_clave(request.password),
        "user_id": user_id,
        "roles": ["cliente"],
    })
    print(f"[AUTH] [{x_request_id}] MongoDB ofiexpress_identity.usuarios: creado '{request.username}' "
          f"({user_id}) con clave en hash scrypt", flush=True)
    return {"user_id": user_id, "username": request.username, "roles": ["cliente"]}


@app.post("/introspect")
async def introspect(request: IntrospectionRequest, x_gateway_auth_secret: str = Header(default=""),
                     x_request_id: str = Header(default="-")):
    verificar_gateway(x_gateway_auth_secret, x_request_id)
    session = await sesiones.find_one({"token": request.token})
    if session is None:
        print(f"[AUTH] [{x_request_id}] Autorizacion pedida por el gateway: token desconocido, inactivo", flush=True)
        return {"active": False}
    expira = session["expires_at"].replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expira:
        await sesiones.delete_one({"token": request.token})
        print(f"[AUTH] [{x_request_id}] Autorizacion pedida por el gateway: token expirado, inactivo", flush=True)
        return {"active": False}
    print(f"[AUTH] [{x_request_id}] Autorizacion pedida por el gateway: token activo de "
          f"'{session['username']}', roles {session['roles']}", flush=True)
    return {
        "active": True,
        "user_id": session["user_id"],
        "username": session["username"],
        "roles": session["roles"],
        "expires_at": expira.isoformat(),
    }


@app.post("/logout")
async def logout(request: IntrospectionRequest, x_gateway_auth_secret: str = Header(default=""),
                 x_request_id: str = Header(default="-")):
    verificar_gateway(x_gateway_auth_secret, x_request_id)
    await sesiones.delete_one({"token": request.token})
    print(f"[AUTH] [{x_request_id}] Sesion cerrada, token revocado", flush=True)
    return {"message": "Sesion finalizada"}


@app.get("/health")
def health():
    return {"status": "OK", "service": "auth-service"}
