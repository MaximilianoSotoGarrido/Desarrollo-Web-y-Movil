"""
Servicio privado payments de OfiExpress.

Autoridad sobre el estado de los pagos. Coordina el cobro con la pasarela de
pago externa usando una credencial que obtiene del administrador de secretos
(nunca incrustada en el codigo ni enviada al navegador). La confirmacion del
pago es idempotente por pedido, para no cobrar dos veces ante un reintento.

El navegador no puede crear pagos: la ruta POST /pagos no esta publicada en el
gateway y solo orders tiene el secreto para llamarla. Un cliente solo puede
consultar los pagos de SUS pedidos.

Levantar:
    uvicorn payments:app --host 127.0.0.1 --port 9300
"""
import os
import secrets as _s
from typing import Any
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Header, HTTPException, Depends
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DB_NAME = "ofiexpress_payments"
VAULT_ADDR = os.getenv("VAULT_ADDR", "http://127.0.0.1:8200")
VAULT_TOKEN = os.getenv("VAULT_TOKEN_PAYMENTS", "")

client: Any = None
coll: Any = None
SECRETOS: dict = {}


async def cargar_secretos():
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.get(f"{VAULT_ADDR}/v1/secret/data/payments", headers={"X-Vault-Token": VAULT_TOKEN})
    if r.status_code != 200:
        raise RuntimeError(f"El administrador de secretos respondio {r.status_code}")
    print("[PAYMENTS] Secretos obtenidos desde el administrador de secretos (propio y pasarela)", flush=True)
    return r.json()["data"]["data"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, coll, SECRETOS
    SECRETOS = await cargar_secretos()
    client = AsyncIOMotorClient(MONGODB_URI)
    coll = client[DB_NAME]["pagos"]
    await coll.create_index("order_id", unique=True)
    yield
    client.close()


app = FastAPI(title="payments OfiExpress", description="Estados de pago y cobro externo.", lifespan=lifespan)


def log(rid, mensaje):
    print(f"[PAYMENTS] [{rid}] {mensaje}", flush=True)


def verify_gateway(x_gateway_secret: str = Header(default=""), x_service_name: str = Header(default="?"),
                   x_request_id: str = Header(default="-")):
    if not _s.compare_digest(x_gateway_secret, SECRETOS["payments_secret"]):
        log(x_request_id, "Firma ausente o invalida, llamada rechazada con 403")
        raise HTTPException(status_code=403, detail="Solicitud no autorizada, falta firma del gateway")
    log(x_request_id, f"Firma valida, llamada permitida (origen: {x_service_name})")


class PagoIn(BaseModel):
    order_id: str = Field(description="Pedido asociado al cobro")
    user_id: str = Field(description="Titular del pedido")
    monto: int = Field(gt=0, description="Monto a cobrar en CLP, calculado por orders")


def cobrar_en_pasarela(api_key: str, order_id: str, monto: int) -> dict:
    """Doble de prueba de la pasarela externa (Servipag/transferencia).

    En produccion aqui iria la llamada HTTPS real a la pasarela usando api_key.
    Para la entrega se simula una aprobacion: solo se aprueba si la credencial
    existe y el monto es valido.
    """
    aprobado = bool(api_key) and monto > 0
    return {"aprobado": aprobado, "referencia_externa": f"EXT-{order_id}"}


@app.get("/health", dependencies=[Depends(verify_gateway)])
def health():
    return {"status": "OK", "service": "payments"}


@app.post("/pagos", dependencies=[Depends(verify_gateway)])
async def procesar_pago(pago: PagoIn, x_request_id: str = Header(default="-")):
    """Procesa el cobro de un pedido. Idempotente: un order_id se cobra una vez."""
    existente = await coll.find_one({"order_id": pago.order_id})
    if existente:
        # Reintento: devuelve el resultado ya registrado sin volver a cobrar.
        log(x_request_id, f"El pedido {pago.order_id} ya tenia pago {existente['payment_id']}, no se cobra de nuevo")
        return {"order_id": existente["order_id"], "estado": existente["estado"],
                "payment_id": existente["payment_id"], "reintento": True}
    resultado = cobrar_en_pasarela(SECRETOS["payment_provider_api_key"], pago.order_id, pago.monto)
    estado = "aprobado" if resultado["aprobado"] else "rechazado"
    payment_id = f"PAY-{pago.order_id}"
    await coll.insert_one({
        "order_id": pago.order_id,
        "user_id": pago.user_id,
        "payment_id": payment_id,
        "monto": pago.monto,
        "estado": estado,
        "referencia_externa": resultado["referencia_externa"],
        "request_id": x_request_id,
    })
    log(x_request_id, f"MongoDB ofiexpress_payments.pagos: insertado {payment_id}, monto {pago.monto}, estado {estado}")
    return {"order_id": pago.order_id, "estado": estado, "payment_id": payment_id, "reintento": False}


@app.get("/pagos/{order_id}", dependencies=[Depends(verify_gateway)])
async def consultar_pago(order_id: str, x_authenticated_client: str | None = Header(default=None),
                         x_request_id: str = Header(default="-")):
    """Entrega el pago solo al titular del pedido, y para un pedido ajeno responde 404."""
    if not x_authenticated_client:
        raise HTTPException(status_code=401, detail="Identidad requerida")
    doc = await coll.find_one({"order_id": order_id, "user_id": x_authenticated_client})
    if not doc:
        log(x_request_id, f"Pago de {order_id} no encontrado para {x_authenticated_client} (inexistente o ajeno)")
        raise HTTPException(status_code=404, detail="Pago no encontrado")
    log(x_request_id, f"MongoDB ofiexpress_payments.pagos: lectura del pago de {order_id} por su titular")
    return {"order_id": doc["order_id"], "estado": doc["estado"], "payment_id": doc["payment_id"],
            "monto": doc["monto"]}
