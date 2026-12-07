"""
Prueba de fallo y recuperacion: payments no disponible.

Paso 1 (con la ventana de payments CERRADA):
    python tests/prueba_fallo.py
  Se espera: el pedido responde 502, el stock NO queda descontado y NO se guarda
  un pedido a medias (orders compensa liberando el stock).

Paso 2 (vuelva a levantar payments y ejecute):
    python tests/prueba_fallo.py --recuperacion
  Se espera: el mismo pedido (misma clave de idempotencia) ahora se crea bien.
"""
import sys

import httpx

from comun import GW, Registro, mongo

CLAVE = "ana-key-fallo-pagos"
SKU = "SKU-003"


def main():
    recuperacion = "--recuperacion" in sys.argv
    reg = Registro("recuperacion de payments" if recuperacion else "fallo de payments")
    cli = httpx.Client(timeout=15)
    db = mongo()
    inv = db["ofiexpress_inventory"]["productos"]
    pedidos = db["ofiexpress_orders"]["pedidos"]

    token = cli.post(f"{GW}/api/auth/login", json={"username": "ana", "password": "1234"}).json()["access_token"]
    antes = inv.find_one({"sku": SKU})["stock"]
    r = cli.post(f"{GW}/api/orders/pedidos", json={"items": [{"sku": SKU, "cantidad": 1}], "idempotency_key": CLAVE},
                 headers={"Authorization": f"Bearer {token}"})
    despues = inv.find_one({"sku": SKU})["stock"]
    guardado = pedidos.count_documents({"user_id": "USR-001", "idempotency_key": CLAVE})
    rid = r.headers.get("X-Request-ID")

    if not recuperacion:
        reg.check("F01", "con payments caido el pedido responde 502 con mensaje entendible",
                  r.status_code == 502, f"status={r.status_code} detalle={r.json().get('detail')} X-Request-ID={rid}")
        reg.check("F02", "el stock reservado se devuelve (compensacion)", antes == despues,
                  f"stock {SKU} antes={antes} despues={despues}")
        reg.check("F03", "no queda un pedido a medias en MongoDB", guardado == 0, f"pedidos con la clave={guardado}")
    else:
        reg.check("F04", "con payments arriba el mismo pedido se crea (200, pagado)",
                  r.status_code == 200 and r.json().get("estado") == "pagado",
                  f"status={r.status_code} order_id={r.json().get('order_id')} X-Request-ID={rid}")
        reg.check("F05", "el stock se descuenta una vez", despues == antes - 1 or r.json().get("reintento"),
                  f"stock {SKU} antes={antes} despues={despues}")
        reg.check("F06", "existe exactamente un pedido con la clave", guardado == 1, f"pedidos con la clave={guardado}")

    cli.close()
    db.close()
    reg.cerrar()


if __name__ == "__main__":
    main()
