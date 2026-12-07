"""
Servicio privado clients de OfiExpress.

Autoridad sobre los perfiles de los clientes. No guarda contrasenas: las
credenciales viven en el Auth Service. Solo acepta llamadas firmadas con su
secreto (X-Gateway-Secret), que solo tiene el gateway. El perfil se entrega
solo al titular, identificado por la cabecera de identidad verificada que
agrega el gateway.

El registro ya no es una ruta publica directa: el gateway primero crea la
identidad en el Auth Service y luego llama aqui con el user_id que entrego
Auth. Asi el navegador no puede elegir ni suplantar un user_id.

Levantar:
    uvicorn clients:app --host 127.0.0.1 --port 9200
"""
import os
import secrets as _s
from typing import Any
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Header, HTTPException, Depends
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DB_NAME = "ofiexpress_clients"
VAULT_ADDR = os.getenv("VAULT_ADDR", "http://127.0.0.1:8200")
VAULT_TOKEN = os.getenv("VAULT_TOKEN_CLIENTS", "")

client: Any = None
coll: Any = None
SECRETO: str = ""


async def cargar_secretos():
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.get(f"{VAULT_ADDR}/v1/secret/data/clients", headers={"X-Vault-Token": VAULT_TOKEN})
    if r.status_code != 200:
        raise RuntimeError(f"El administrador de secretos respondio {r.status_code}")
    print("[CLIENTS] Secreto propio obtenido desde el administrador de secretos", flush=True)
    return r.json()["data"]["data"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, coll, SECRETO
    SECRETO = (await cargar_secretos())["clients_secret"]
    client = AsyncIOMotorClient(MONGODB_URI)
    coll = client[DB_NAME]["clientes"]
    await coll.create_index("user_id", unique=True)
    yield
    client.close()


app = FastAPI(title="clients OfiExpress", description="Perfiles de clientes de OfiExpress.", lifespan=lifespan)


def log(rid, mensaje):
    print(f"[CLIENTS] [{rid}] {mensaje}", flush=True)


def verify_gateway(x_gateway_secret: str = Header(default=""), x_service_name: str = Header(default="?"),
                   x_request_id: str = Header(default="-")):
    if not _s.compare_digest(x_gateway_secret, SECRETO):
        log(x_request_id, "Firma ausente o invalida, llamada rechazada con 403")
        raise HTTPException(status_code=403, detail="Solicitud no autorizada, falta firma del gateway")
    log(x_request_id, f"Firma valida, llamada permitida (origen: {x_service_name})")


class RegistroIn(BaseModel):
    user_id: str = Field(description="Identificador de identidad emitido por el Auth Service")
    nombre: str = Field(min_length=1)
    email: EmailStr
    direccion: str = Field(min_length=1, description="Direccion de despacho")


@app.get("/health", dependencies=[Depends(verify_gateway)])
def health():
    return {"status": "OK", "service": "clients"}


@app.post("/registro", status_code=201, dependencies=[Depends(verify_gateway)])
async def registrar(perfil: RegistroIn, x_request_id: str = Header(default="-")):
    """Crea el perfil del cliente. Lo invoca el gateway despues de crear la identidad en Auth."""
    if await coll.find_one({"user_id": perfil.user_id}):
        raise HTTPException(status_code=409, detail="El cliente ya esta registrado")
    await coll.insert_one(perfil.model_dump())
    log(x_request_id, f"MongoDB ofiexpress_clients.clientes: perfil creado para {perfil.user_id}")
    return {"user_id": perfil.user_id, "nombre": perfil.nombre, "mensaje": "Cliente registrado"}


@app.get("/perfil", dependencies=[Depends(verify_gateway)])
async def mi_perfil(x_authenticated_client: str | None = Header(default=None),
                    x_request_id: str = Header(default="-")):
    """Entrega solo el perfil del titular autenticado, sin permitir consultar otros."""
    if not x_authenticated_client:
        raise HTTPException(status_code=401, detail="Identidad requerida")
    doc = await coll.find_one({"user_id": x_authenticated_client})
    if not doc:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    log(x_request_id, f"MongoDB ofiexpress_clients.clientes: lectura del perfil de {x_authenticated_client}")
    return {"user_id": doc["user_id"], "nombre": doc["nombre"], "email": doc["email"],
            "direccion": doc["direccion"]}
