"""
Administrador de secretos de OfiExpress.

Emula la API KV v2 de HashiCorp Vault que se uso en clases (ruta
/v1/secret/data/<nombre> y cabecera X-Vault-Token). Se implementa como un
servicio propio para que la entrega sea reproducible sin instalar Vault; en
produccion se reemplaza por HashiCorp Vault sin cambiar el contrato.

Cada servicio tiene su propio token y solo puede leer SU secreto (minimo
privilegio). Los valores vienen del archivo .env generado por generar_env.py;
no hay valores escritos en el codigo.

Levantar:
    uvicorn secret_manager:app --host 127.0.0.1 --port 8200
"""
import os
import secrets as _s

from fastapi import FastAPI, Header, HTTPException


def requerido(nombre):
    """Lee una variable obligatoria; si falta, el servicio no arranca."""
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable {nombre}. Ejecute generar_env.py y run_all.ps1")
    return valor


app = FastAPI(
    title="Administrador de secretos OfiExpress",
    description="Entrega a cada servicio solo el secreto que le corresponde (compatible con Vault KV v2)."
)

AUTH = requerido("AUTH_INTROSPECTION_SECRET")
INVENTORY = requerido("INVENTORY_SECRET")
ORDERS = requerido("ORDERS_SECRET")
CLIENTS = requerido("CLIENTS_SECRET")
PAYMENTS = requerido("PAYMENTS_SECRET")
GRAPHQL = requerido("GRAPHQL_SECRET")

# Bodega de secretos: cada ruta tiene lo que necesita ese servicio.
#   - secreto propio: para verificar quien lo llama
#   - secretos de otros: para firmar las llamadas que el servicio hace
SECRETOS = {
    "gateway": {
        "auth_introspection_secret": AUTH,
        "inventory_secret": INVENTORY,
        "orders_secret": ORDERS,
        "clients_secret": CLIENTS,
        "payments_secret": PAYMENTS,
        "graphql_secret": GRAPHQL,
    },
    "auth": {"auth_introspection_secret": AUTH},
    "inventory": {"inventory_secret": INVENTORY},
    "orders": {"orders_secret": ORDERS, "inventory_secret": INVENTORY, "payments_secret": PAYMENTS},
    "clients": {"clients_secret": CLIENTS},
    "payments": {"payments_secret": PAYMENTS,
                 "payment_provider_api_key": requerido("PAYMENT_PROVIDER_API_KEY")},
    "graphql": {"graphql_secret": GRAPHQL, "inventory_secret": INVENTORY,
                "orders_secret": ORDERS, "payments_secret": PAYMENTS},
}

# Politica: token de cada servicio -> unica ruta que puede leer.
POLITICAS = {
    requerido("VAULT_TOKEN_GATEWAY"): "gateway",
    requerido("VAULT_TOKEN_AUTH"): "auth",
    requerido("VAULT_TOKEN_INVENTORY"): "inventory",
    requerido("VAULT_TOKEN_ORDERS"): "orders",
    requerido("VAULT_TOKEN_CLIENTS"): "clients",
    requerido("VAULT_TOKEN_PAYMENTS"): "payments",
    requerido("VAULT_TOKEN_GRAPHQL"): "graphql",
}


def ruta_permitida(token: str):
    for valido, ruta in POLITICAS.items():
        if _s.compare_digest(token, valido):
            return ruta
    return None


@app.get("/v1/secret/data/{nombre}")
def leer_secreto(nombre: str, x_vault_token: str = Header(default="")):
    """Devuelve el secreto solo si el token corresponde a ese servicio."""
    permitida = ruta_permitida(x_vault_token)
    if permitida is None:
        print(f"[SECRET-MANAGER] Token invalido, se niega el secreto '{nombre}'", flush=True)
        raise HTTPException(status_code=403, detail="Token de secretos invalido")
    if permitida != nombre:
        print(f"[SECRET-MANAGER] El servicio '{permitida}' pidio el secreto '{nombre}', no tiene permiso", flush=True)
        raise HTTPException(status_code=403, detail="Este token no puede leer ese secreto")
    if nombre not in SECRETOS:
        raise HTTPException(status_code=404, detail="Secreto no encontrado")
    print(f"[SECRET-MANAGER] Token valido, se entrega el secreto '{nombre}'", flush=True)
    # Estructura identica a Vault KV v2: data.data contiene el mapa de secretos.
    return {"data": {"data": SECRETOS[nombre]}}


@app.get("/health")
def health():
    return {"status": "OK", "service": "secret-manager"}
