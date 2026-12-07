"""
Pruebas de integracion de OfiExpress contra el API Gateway.

Cubre: catalogo publico, autenticacion, hash de claves, registro, pedido con
idempotencia, precio manipulado, propiedad de pedidos y pagos, rutas internas
no publicadas, roles, stock, acceso directo a servicios privados, politica del
administrador de secretos, agregacion GraphQL con limite de profundidad y
cierre de sesion. Cada resultado se guarda en tests/resultados/<RUN>.txt.

Requisitos: todos los servicios levantados (run_all.ps1) y `python seed.py`.
Ejecutar desde la carpeta evaluacion2:
    python tests/pruebas.py
"""
import uuid

import httpx

from comun import GW, Registro, leer_env, mongo


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def main():
    reg = Registro("pruebas de integracion")
    cli = httpx.Client(timeout=10)
    db = mongo()
    env = leer_env()

    def login(usuario, clave):
        return cli.post(f"{GW}/api/auth/login", json={"username": usuario, "password": clave})

    # --- Catalogo y X-Request-ID
    r = cli.get(f"{GW}/api/inventory/productos")
    reg.check("P01", "catalogo publico sin token", r.status_code == 200 and len(r.json()["productos"]) == 6,
              f"status={r.status_code}")
    reg.check("P02", "el gateway devuelve X-Request-ID", r.headers.get("X-Request-ID", "").startswith("REQ-"),
              f"X-Request-ID={r.headers.get('X-Request-ID')}")

    # --- Autenticacion
    r = cli.get(f"{GW}/api/orders/pedidos")
    reg.check("P03", "ruta protegida sin token rechazada", r.status_code == 401, f"status={r.status_code}")
    r = cli.get(f"{GW}/api/orders/pedidos", headers=bearer("token-inventado-123"))
    reg.check("P04", "token inventado rechazado", r.status_code == 401, f"status={r.status_code}")
    r = login("ana", "1234")
    reg.check("P05", "login correcto (ana)", r.status_code == 200, f"status={r.status_code}")
    token_ana = r.json().get("access_token", "")
    r = login("ana", "clave-mala")
    reg.check("P06", "login con clave incorrecta rechazado", r.status_code == 401, f"status={r.status_code}")
    u = db["ofiexpress_identity"]["usuarios"].find_one({"username": "ana"})
    reg.check("P07", "clave guardada como hash scrypt (no texto plano)",
              u is not None and u["password_hash"].startswith("scrypt$") and "password" not in u
              and "1234" not in u["password_hash"],
              "MongoDB ofiexpress_identity.usuarios: campo password_hash con formato scrypt$sal$hash")

    r = cli.get(f"{GW}/api/clients/perfil", headers=bearer(token_ana))
    reg.check("P08", "perfil propio con token", r.status_code == 200 and r.json()["user_id"] == "USR-001",
              f"status={r.status_code}")

    # --- Registro por el gateway (Auth + clients)
    nuevo_user = "cli" + uuid.uuid4().hex[:6]
    datos = {"username": nuevo_user, "password": "clave-segura", "nombre": "Cliente Prueba",
             "email": f"{nuevo_user}@correo.cl", "direccion": "Calle Falsa 123", "roles": ["operador"]}
    r = cli.post(f"{GW}/api/auth/registro", json=datos)
    reg.check("P09", "registro de cliente nuevo", r.status_code == 201, f"status={r.status_code}")
    r = cli.post(f"{GW}/api/auth/registro", json=datos)
    reg.check("P10", "registro con usuario repetido rechazado", r.status_code == 409, f"status={r.status_code}")
    tok_nuevo = login(nuevo_user, "clave-segura").json().get("access_token", "")
    r = cli.get(f"{GW}/api/clients/perfil", headers=bearer(tok_nuevo))
    reg.check("P11a", "el cliente nuevo inicia sesion y ve su perfil", r.status_code == 200, f"status={r.status_code}")
    r = cli.post(f"{GW}/api/inventory/productos", headers=bearer(tok_nuevo),
                 json={"sku": "SKU-950", "nombre": "X", "precio": 100, "stock": 1})
    reg.check("P11b", "enviar roles=operador en el registro no da permisos de operador", r.status_code == 403,
              f"status={r.status_code}")

    # --- Pedido, precio oficial e idempotencia
    pedido = {"items": [{"sku": "SKU-001", "cantidad": 2}], "idempotency_key": "ana-key-0001"}
    r = cli.post(f"{GW}/api/orders/pedidos", json=pedido, headers=bearer(token_ana))
    body = r.json()
    reg.check("P12", "crear pedido: total y estado correctos",
              r.status_code == 200 and body.get("total") == 3780 and body.get("estado") == "pagado",
              f"status={r.status_code} order_id={body.get('order_id')} total={body.get('total')}")
    order_id = body.get("order_id")
    rid_pedido = r.headers.get("X-Request-ID")
    doc = db["ofiexpress_orders"]["pedidos"].find_one({"order_id": order_id})
    reg.check("P13", "el pedido queda en MongoDB con el mismo X-Request-ID de la respuesta",
              doc is not None and doc.get("request_id") == rid_pedido,
              f"X-Request-ID={rid_pedido} request_id_en_bd={doc.get('request_id') if doc else None}")

    manipulado = {"items": [{"sku": "SKU-002", "cantidad": 1, "precio_unitario": 1}], "total": 1,
                  "idempotency_key": "ana-key-precio"}
    r = cli.post(f"{GW}/api/orders/pedidos", json=manipulado, headers=bearer(token_ana))
    reg.check("P14", "precio enviado por el navegador se ignora (total oficial 4290)",
              r.status_code == 200 and r.json().get("total") == 4290, f"total={r.json().get('total')}")

    r2 = cli.post(f"{GW}/api/orders/pedidos", json=pedido, headers=bearer(token_ana))
    reg.check("P15", "reintento idempotente: mismo order_id, no se crea otro pedido",
              r2.status_code == 200 and r2.json().get("order_id") == order_id and r2.json().get("reintento") is True,
              f"reintento={r2.json().get('reintento')}")
    n_ped = db["ofiexpress_orders"]["pedidos"].count_documents({"user_id": "USR-001", "idempotency_key": "ana-key-0001"})
    n_pag = db["ofiexpress_payments"]["pagos"].count_documents({"order_id": order_id})
    reg.check("P16", "pago no duplicado por reintento (1 pedido y 1 pago en MongoDB)", n_ped == 1 and n_pag == 1,
              f"pedidos={n_ped} pagos={n_pag}")

    # --- Propiedad de pedidos y pagos
    r = cli.get(f"{GW}/api/orders/pedidos/{order_id}", headers=bearer(token_ana))
    reg.check("P17", "consulta de pedido propio", r.status_code == 200, f"status={r.status_code}")
    token_pedro = login("pedro", "5678").json()["access_token"]
    r = cli.get(f"{GW}/api/orders/pedidos/{order_id}", headers=bearer(token_pedro))
    reg.check("P18", "pedido ajeno no se revela (404)", r.status_code == 404, f"status={r.status_code}")
    r = cli.get(f"{GW}/api/payments/pagos/{order_id}", headers=bearer(token_ana))
    reg.check("P19", "consulta de pago propio", r.status_code == 200 and r.json().get("monto") == 3780,
              f"status={r.status_code}")
    r = cli.get(f"{GW}/api/payments/pagos/{order_id}", headers=bearer(token_pedro))
    reg.check("P20", "pago ajeno no se revela (404)", r.status_code == 404, f"status={r.status_code}")

    # --- Rutas internas no publicadas y roles (verbo x rol)
    r = cli.post(f"{GW}/api/payments/pagos", json={"order_id": order_id, "user_id": "USR-001", "monto": 1},
                 headers=bearer(token_ana))
    reg.check("P21", "el navegador no puede crear pagos (ruta no publicada, 404)", r.status_code == 404,
              f"status={r.status_code}")
    r = cli.post(f"{GW}/api/inventory/reservar", json={"sku": "SKU-001", "cantidad": 5}, headers=bearer(token_ana))
    reg.check("P22", "el navegador no puede reservar stock sin pedido (404)", r.status_code == 404,
              f"status={r.status_code}")
    nuevo = {"sku": "SKU-900", "nombre": "Set Marcadores", "precio": 3500, "stock": 10, "categoria": "escritura"}
    r = cli.post(f"{GW}/api/inventory/productos", json=nuevo, headers=bearer(token_ana))
    reg.check("P23", "cliente NO puede crear producto (403)", r.status_code == 403, f"status={r.status_code}")
    r = cli.delete(f"{GW}/api/inventory/productos/SKU-001", headers=bearer(token_ana))
    reg.check("P24", "cliente NO puede eliminar producto (403)", r.status_code == 403, f"status={r.status_code}")
    token_carla = login("carla", "oper123").json()["access_token"]
    r = cli.post(f"{GW}/api/inventory/productos", json=nuevo, headers=bearer(token_carla))
    reg.check("P25", "operador SI puede crear producto (201)", r.status_code == 201, f"status={r.status_code}")

    # --- Stock
    inv = db["ofiexpress_inventory"]["productos"]
    antes = inv.find_one({"sku": "SKU-006"})["stock"]
    r = cli.post(f"{GW}/api/orders/pedidos",
                 json={"items": [{"sku": "SKU-006", "cantidad": 99999}], "idempotency_key": "ana-key-stock"},
                 headers=bearer(token_ana))
    despues = inv.find_one({"sku": "SKU-006"})["stock"]
    reg.check("P26", "pedido sin stock rechazado (409) y stock sin cambios", r.status_code == 409 and antes == despues,
              f"status={r.status_code} stock antes={antes} despues={despues}")
    stock_001 = inv.find_one({"sku": "SKU-001"})["stock"]
    reg.check("P27", "stock de SKU-001 descontado una sola vez (50 - 2 = 48)", stock_001 == 48, f"stock={stock_001}")

    # --- Acceso directo a servicios privados (sin pasar por el gateway)
    r = cli.get("http://127.0.0.1:9000/productos")
    reg.check("P28", "inventory directo sin firma rechazado (403)", r.status_code == 403, f"status={r.status_code}")
    r = cli.get("http://127.0.0.1:9100/pedidos",
                headers={"X-Gateway-Secret": "secreto-falso", "X-Authenticated-Client": "USR-001"})
    reg.check("P29", "orders directo con firma falsa e identidad inventada rechazado (403)", r.status_code == 403,
              f"status={r.status_code}")
    r = cli.post("http://127.0.0.1:8100/login", json={"username": "ana", "password": "1234"})
    reg.check("P30", "auth directo sin secreto del gateway rechazado (403)", r.status_code == 403,
              f"status={r.status_code}")
    r = cli.post("http://127.0.0.1:8090/graphql", json={"query": "{ misPedidos { order_id } }"},
                 headers={"X-Authenticated-Client": "USR-001"})
    reg.check("P31", "graphql directo con identidad inventada rechazado (403)", r.status_code == 403,
              f"status={r.status_code}")

    # --- Politica del administrador de secretos
    r = cli.get("http://127.0.0.1:8200/v1/secret/data/gateway", headers={"X-Vault-Token": "token-falso"})
    reg.check("P32", "secret manager rechaza token inventado (403)", r.status_code == 403, f"status={r.status_code}")
    r = cli.get("http://127.0.0.1:8200/v1/secret/data/gateway",
                headers={"X-Vault-Token": env.get("VAULT_TOKEN_INVENTORY", "")})
    reg.check("P33", "el token de inventory no puede leer el secreto del gateway (403)", r.status_code == 403,
              f"status={r.status_code}")

    # --- GraphQL
    q = {"query": "{ resumen { productos { sku } pedidos { order_id items { nombre } pago { estado monto } } } }"}
    r = cli.post(f"{GW}/api/graphql", json=q, headers=bearer(token_ana))
    datos = (r.json().get("data") or {}).get("resumen") or {}
    pedidos = datos.get("pedidos", [])
    p = next((x for x in pedidos if x["order_id"] == order_id), {})
    ok = (r.status_code == 200 and len(datos.get("productos", [])) >= 6 and p.get("pago", {}).get("estado") == "aprobado"
          and p.get("items", [{}])[0].get("nombre") == "Cuaderno Universitario")
    reg.check("P34", "GraphQL agrega inventory + orders + payments en una consulta", ok,
              f"status={r.status_code} pedidos={len(pedidos)} pago={p.get('pago')}")
    r = cli.post(f"{GW}/api/graphql", json=q)
    reg.check("P35", "GraphQL sin token rechazado (401)", r.status_code == 401, f"status={r.status_code}")
    profunda = {"query": "{ resumen { pedidos { items { producto { nombre } } } } }"}
    r = cli.post(f"{GW}/api/graphql", json=profunda, headers=bearer(token_ana))
    errores = str(r.json().get("errors", ""))
    reg.check("P36", "GraphQL rechaza consulta que excede la profundidad maxima (3)",
              r.status_code == 400 and "exceeds maximum operation depth" in errores, f"status={r.status_code}")
    r = cli.post(f"{GW}/api/graphql", json={"query": "{ misPedidos { order_id } }"}, headers=bearer(token_pedro))
    ids_pedro = [x["order_id"] for x in (r.json().get("data") or {}).get("misPedidos", [])]
    reg.check("P37", "GraphQL respeta la propiedad: pedro no ve pedidos de ana", order_id not in ids_pedro,
              f"pedidos de pedro={len(ids_pedro)}")

    # --- Cierre de sesion
    r = cli.post(f"{GW}/api/auth/logout", headers=bearer(token_pedro))
    r2 = cli.get(f"{GW}/api/orders/pedidos", headers=bearer(token_pedro))
    reg.check("P38", "despues de cerrar sesion el token ya no sirve (401)", r.status_code == 200 and r2.status_code == 401,
              f"logout={r.status_code} uso_posterior={r2.status_code}")

    cli.close()
    db.close()
    reg.cerrar({"order_id_ana": order_id, "total": 3780, "request_id": rid_pedido})


if __name__ == "__main__":
    main()
