"""
Servicio privado orders de OfiExpress.

Autoridad sobre el ciclo de vida de los pedidos. Decide el estado oficial del
pedido, reserva stock en inventory y solicita el cobro en payments. Protege sus
operaciones con idempotencia (un reintento con la misma clave no crea un segundo
pedido) y con autorizacion por pertenencia (un cliente solo ve sus pedidos).

El precio NUNCA viene del navegador: se toma del inventario al reservar.
Si payments falla, se devuelve el stock reservado (compensacion) y no se
guarda un pedido a medias.

Levantar:
    uvicorn orders:app --host 127.0.0.1 --port 9100
"""
import os
import secrets as _s
import uuid
from contextlib import asynccontextmanager
from typing import List

import httpx
from fastapi import FastAPI, Header, HTTPException, Depends
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DB_NAME = "ofiexpress_orders"
VAULT_ADDR = os.getenv("VAULT_ADDR", "http://127.0.0.1:8200")
VAULT_TOKEN = os.getenv("VAULT_TOKEN_ORDERS", "")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://127.0.0.1:9000")
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://127.0.0.1:9300")

client: AsyncIOMotorClient | None = None
coll = None
SECRETOS = {}


async def cargar_secretos():
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.get(f"{VAULT_ADDR}/v1/secret/data/orders", headers={"X-Vault-Token": VAULT_TOKEN})
    if r.status_code != 200:
        raise RuntimeError(f"El administrador de secretos respondio {r.status_code}")
    print("[ORDERS] Secretos obtenidos desde el administrador de secretos (propio, inventory y payments)", flush=True)
    return r.json()["data"]["data"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, coll, SECRETOS
    SECRETOS = await cargar_secretos()
    client = AsyncIOMotorClient(MONGODB_URI)
    coll = client[DB_NAME]["pedidos"]
    await coll.create_index([("user_id", 1), ("idempotency_key", 1)], unique=True)
    yield
    client.close()


app = FastAPI(title="orders - OfiExpress", description="Ciclo de vida de los pedidos.", lifespan=lifespan)


def log(rid, mensaje):
    print(f"[ORDERS] [{rid}] {mensaje}", flush=True)


def firma(servicio, rid):
    """Cabeceras para llamar a otro servicio privado con el secreto de ESE servicio."""
    return {"X-Gateway-Secret": SECRETOS[f"{servicio}_secret"], "X-Service-Name": "orders",
            "X-Request-ID": rid}


def verify_gateway(x_gateway_secret: str = Header(default=""), x_service_name: str = Header(default="?"),
                   x_request_id: str = Header(default="-")):
    if not _s.compare_digest(x_gateway_secret, SECRETOS["orders_secret"]):
        log(x_request_id, "Firma ausente o invalida, llamada rechazada con 403")
        raise HTTPException(status_code=403, detail="Solicitud no autorizada; falta firma del gateway")
    log(x_request_id, f"Firma valida, llamada permitida (origen: {x_service_name})")


class LineaIn(BaseModel):
    sku: str
    cantidad: int = Field(gt=0)


class PedidoIn(BaseModel):
    items: List[LineaIn] = Field(min_length=1)
    idempotency_key: str = Field(min_length=6, description="Clave para evitar pedidos duplicados")


def doc_to_pedido(doc):
    return {"order_id": doc["order_id"], "user_id": doc["user_id"], "items": doc["items"],
            "total": doc["total"], "estado": doc["estado"], "request_id": doc.get("request_id")}


async def liberar(c, reservados, rid):
    for linea in reservados:
        await c.post(f"{INVENTORY_URL}/liberar", json={"sku": linea.sku, "cantidad": linea.cantidad},
                     headers=firma("inventory", rid))


@app.get("/health", dependencies=[Depends(verify_gateway)])
def health():
    return {"status": "OK", "service": "orders"}


@app.post("/pedidos", dependencies=[Depends(verify_gateway)])
async def crear_pedido(pedido: PedidoIn, x_authenticated_client: str | None = Header(default=None),
                       x_request_id: str = Header(default="-")):
    rid = x_request_id
    if not x_authenticated_client:
        raise HTTPException(status_code=401, detail="Identidad requerida")

    # 1) Idempotencia: si ya existe (titular + clave), devuelve el pedido previo.
    previo = await coll.find_one({"user_id": x_authenticated_client, "idempotency_key": pedido.idempotency_key})
    if previo:
        log(rid, f"MongoDB ofiexpress_orders.pedidos: el pedido {previo['order_id']} ya existia, no se duplica")
        return {**doc_to_pedido(previo), "reintento": True}

    # 2) Reserva de stock en inventory con compensacion ante fallo parcial.
    reservados = []
    total = 0
    detalle = []
    async with httpx.AsyncClient(timeout=10.0) as c:
        try:
            for linea in pedido.items:
                r = await c.post(f"{INVENTORY_URL}/reservar",
                                 json={"sku": linea.sku, "cantidad": linea.cantidad},
                                 headers=firma("inventory", rid))
                if r.status_code != 200:
                    raise HTTPException(status_code=409,
                                        detail=f"No se pudo reservar {linea.sku}: {r.json().get('detail')}")
                data = r.json()
                reservados.append(linea)
                total += data["precio_unitario"] * linea.cantidad
                detalle.append({"sku": linea.sku, "cantidad": linea.cantidad,
                                "precio_unitario": data["precio_unitario"]})
        except HTTPException:
            log(rid, "Reserva fallida, se devuelve el stock ya reservado")
            await liberar(c, reservados, rid)
            raise
        except httpx.RequestError:
            log(rid, "inventory no responde, se devuelve el stock ya reservado")
            await liberar(c, reservados, rid)
            raise HTTPException(status_code=502, detail="Servicio de inventario no disponible")

        # 3) Cobro en payments (idempotente por order_id). El monto lo calcula orders.
        order_id = "ORD-" + uuid.uuid4().hex[:8].upper()
        try:
            rp = await c.post(f"{PAYMENTS_URL}/pagos",
                              json={"order_id": order_id, "user_id": x_authenticated_client, "monto": total},
                              headers=firma("payments", rid))
        except httpx.RequestError:
            rp = None
        if rp is None or rp.status_code != 200:
            log(rid, "payments no disponible, se devuelve el stock y NO se guarda el pedido")
            await liberar(c, reservados, rid)
            raise HTTPException(status_code=502, detail="Servicio de pagos no disponible, intente nuevamente")

    estado_pago = rp.json().get("estado", "rechazado")
    estado = "pagado" if estado_pago == "aprobado" else "pendiente_pago"

    # 4) Persiste el pedido con su clave de idempotencia y el id de la solicitud.
    documento = {
        "order_id": order_id,
        "user_id": x_authenticated_client,
        "idempotency_key": pedido.idempotency_key,
        "items": detalle,
        "total": total,
        "estado": estado,
        "request_id": rid,
    }
    await coll.insert_one(documento)
    log(rid, f"MongoDB ofiexpress_orders.pedidos: insertado {order_id} de {x_authenticated_client}, "
             f"total {total}, estado {estado}")
    return {**doc_to_pedido(documento), "reintento": False}


@app.get("/pedidos", dependencies=[Depends(verify_gateway)])
async def listar_pedidos(x_authenticated_client: str | None = Header(default=None),
                         x_request_id: str = Header(default="-")):
    """Lista solo los pedidos del titular autenticado."""
    if not x_authenticated_client:
        raise HTTPException(status_code=401, detail="Identidad requerida")
    items = [doc_to_pedido(d) async for d in coll.find({"user_id": x_authenticated_client})]
    log(x_request_id, f"MongoDB ofiexpress_orders.pedidos: consulta de pedidos de {x_authenticated_client}, "
                      f"{len(items)} encontrados")
    return {"pedidos": items}


@app.get("/pedidos/{order_id}", dependencies=[Depends(verify_gateway)])
async def obtener_pedido(order_id: str, x_authenticated_client: str | None = Header(default=None),
                         x_request_id: str = Header(default="-")):
    """Devuelve el pedido solo si pertenece al titular; si no, no revela el recurso ajeno."""
    if not x_authenticated_client:
        raise HTTPException(status_code=401, detail="Identidad requerida")
    doc = await coll.find_one({"order_id": order_id, "user_id": x_authenticated_client})
    if not doc:
        # Mismo 404 para inexistente y para ajeno: no confirma la existencia de pedidos de otros.
        log(x_request_id, f"Pedido {order_id} no encontrado para {x_authenticated_client} (inexistente o ajeno)")
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    log(x_request_id, f"MongoDB ofiexpress_orders.pedidos: lectura de {order_id} por su titular")
    return doc_to_pedido(doc)
