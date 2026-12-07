"""
Servicio privado inventory de OfiExpress.

Autoridad sobre el catalogo y la disponibilidad de utiles de oficina y
escolares. Solo acepta llamadas firmadas con SU secreto (cabecera
X-Gateway-Secret), y ese secreto lo tienen solo el gateway, orders y graphql
segun la politica del administrador de secretos. Persiste en su propia base de
datos (ofiexpress_inventory), que ningun otro servicio modifica.

Levantar:
    uvicorn inventory:app --host 127.0.0.1 --port 9000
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
DB_NAME = "ofiexpress_inventory"
VAULT_ADDR = os.getenv("VAULT_ADDR", "http://127.0.0.1:8200")
VAULT_TOKEN = os.getenv("VAULT_TOKEN_INVENTORY", "")

client: Any = None
coll: Any = None
SECRETO: str = ""


async def cargar_secretos():
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.get(f"{VAULT_ADDR}/v1/secret/data/inventory", headers={"X-Vault-Token": VAULT_TOKEN})
    if r.status_code != 200:
        raise RuntimeError(f"El administrador de secretos respondio {r.status_code}")
    print("[INVENTORY] Secreto propio obtenido desde el administrador de secretos", flush=True)
    return r.json()["data"]["data"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client, coll, SECRETO
    SECRETO = (await cargar_secretos())["inventory_secret"]
    client = AsyncIOMotorClient(MONGODB_URI)
    coll = client[DB_NAME]["productos"]
    await coll.create_index("sku", unique=True)
    yield
    client.close()


app = FastAPI(title="inventory OfiExpress", description="Catalogo y disponibilidad de productos.", lifespan=lifespan)


def log(rid, mensaje):
    print(f"[INVENTORY] [{rid}] {mensaje}", flush=True)


def verify_gateway(x_gateway_secret: str = Header(default=""), x_service_name: str = Header(default="?"),
                   x_request_id: str = Header(default="-")):
    if not _s.compare_digest(x_gateway_secret, SECRETO):
        log(x_request_id, "Firma ausente o invalida, llamada rechazada con 403")
        raise HTTPException(status_code=403, detail="Solicitud no autorizada, falta firma del gateway")
    log(x_request_id, f"Firma valida, llamada permitida (origen: {x_service_name})")


class ProductoIn(BaseModel):
    sku: str = Field(min_length=3, description="Codigo de producto, ej: SKU-001")
    nombre: str = Field(min_length=1)
    precio: int = Field(gt=0, description="Precio unitario en CLP")
    stock: int = Field(ge=0, description="Unidades disponibles")
    categoria: str = Field(default="general")


class ReservaIn(BaseModel):
    sku: str
    cantidad: int = Field(gt=0)


def doc_to_public(doc):
    return {"sku": doc["sku"], "nombre": doc["nombre"], "precio": doc["precio"],
            "stock": doc["stock"], "categoria": doc.get("categoria", "general"),
            "descripcion": doc.get("descripcion", ""), "icono": doc.get("icono", "fa-cube")}


@app.get("/health", dependencies=[Depends(verify_gateway)])
def health():
    return {"status": "OK", "service": "inventory"}


@app.get("/productos", dependencies=[Depends(verify_gateway)])
async def listar_productos(x_request_id: str = Header(default="-")):
    """Catalogo publico: solo campos permitidos del catalogo."""
    items = [doc_to_public(d) async for d in coll.find({})]
    log(x_request_id, f"MongoDB ofiexpress_inventory.productos: consulta del catalogo, {len(items)} productos")
    return {"productos": items}


@app.get("/productos/{sku}", dependencies=[Depends(verify_gateway)])
async def obtener_producto(sku: str):
    doc = await coll.find_one({"sku": sku})
    if not doc:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return doc_to_public(doc)


@app.post("/productos", status_code=201, dependencies=[Depends(verify_gateway)])
async def crear_producto(producto: ProductoIn, x_request_id: str = Header(default="-")):
    if await coll.find_one({"sku": producto.sku}):
        raise HTTPException(status_code=409, detail="El SKU ya existe")
    await coll.insert_one(producto.model_dump())
    log(x_request_id, f"MongoDB ofiexpress_inventory.productos: insertado {producto.sku}")
    return doc_to_public(producto.model_dump())


@app.put("/productos/{sku}", dependencies=[Depends(verify_gateway)])
async def actualizar_producto(sku: str, producto: ProductoIn, x_request_id: str = Header(default="-")):
    res = await coll.update_one({"sku": sku}, {"$set": producto.model_dump()})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    log(x_request_id, f"MongoDB ofiexpress_inventory.productos: actualizado {sku}")
    return doc_to_public(producto.model_dump())


@app.delete("/productos/{sku}", status_code=204, dependencies=[Depends(verify_gateway)])
async def eliminar_producto(sku: str, x_request_id: str = Header(default="-")):
    res = await coll.delete_one({"sku": sku})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    log(x_request_id, f"MongoDB ofiexpress_inventory.productos: eliminado {sku}")
    return None


@app.post("/reservar", dependencies=[Depends(verify_gateway)])
async def reservar_stock(reserva: ReservaIn, x_request_id: str = Header(default="-")):
    """Descuenta stock solo si alcanza, y lo invoca unicamente el servicio orders."""
    doc = await coll.find_one({"sku": reserva.sku})
    if not doc:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    # Descuento atomico solo si hay stock suficiente (no queda stock negativo).
    res = await coll.update_one(
        {"sku": reserva.sku, "stock": {"$gte": reserva.cantidad}},
        {"$inc": {"stock": -reserva.cantidad}},
    )
    if res.modified_count == 0:
        log(x_request_id, f"MongoDB ofiexpress_inventory.productos: stock insuficiente para {reserva.sku}")
        raise HTTPException(status_code=409, detail="Stock insuficiente")
    log(x_request_id, f"MongoDB ofiexpress_inventory.productos: stock de {reserva.sku} descontado en {reserva.cantidad}")
    return {"sku": reserva.sku, "reservado": reserva.cantidad, "precio_unitario": doc["precio"]}


@app.post("/liberar", dependencies=[Depends(verify_gateway)])
async def liberar_stock(reserva: ReservaIn, x_request_id: str = Header(default="-")):
    """Devuelve el stock reservado cuando un pedido no se pudo completar."""
    res = await coll.update_one({"sku": reserva.sku}, {"$inc": {"stock": reserva.cantidad}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    log(x_request_id, f"MongoDB ofiexpress_inventory.productos: stock de {reserva.sku} devuelto en {reserva.cantidad} (compensacion)")
    return {"sku": reserva.sku, "liberado": reserva.cantidad}
