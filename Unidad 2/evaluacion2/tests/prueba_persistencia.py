"""
Prueba de persistencia despues de reiniciar los servicios.

1) Ejecute tests/pruebas.py (deja el pedido de ana en ultima_ejecucion.json).
2) Cierre y vuelva a abrir las ventanas de orders, payments y auth-service
   (o todo con run_all.ps1). NO ejecute seed.py.
3) python tests/prueba_persistencia.py

Se espera: ana vuelve a iniciar sesion (usuario en MongoDB) y su pedido y su
pago siguen existiendo con el mismo total.
"""
import json
import os

import httpx

from comun import CARPETA_RESULTADOS, GW, Registro


def main():
    with open(os.path.join(CARPETA_RESULTADOS, "ultima_ejecucion.json"), encoding="utf-8") as f:
        previo = json.load(f)
    reg = Registro("persistencia despues de reinicio")
    reg.nota(f"Datos de la ejecucion anterior {previo['run_id']}: pedido {previo['order_id_ana']}")
    cli = httpx.Client(timeout=10)

    r = cli.post(f"{GW}/api/auth/login", json={"username": "ana", "password": "1234"})
    reg.check("R01", "el usuario sigue existiendo y puede iniciar sesion", r.status_code == 200,
              f"status={r.status_code}")
    h = {"Authorization": f"Bearer {r.json().get('access_token', '')}"}
    r = cli.get(f"{GW}/api/orders/pedidos/{previo['order_id_ana']}", headers=h)
    reg.check("R02", "el pedido sigue en orders con el mismo total",
              r.status_code == 200 and r.json().get("total") == previo["total"],
              f"status={r.status_code} total={r.json().get('total')}")
    r = cli.get(f"{GW}/api/payments/pagos/{previo['order_id_ana']}", headers=h)
    reg.check("R03", "el pago sigue en payments", r.status_code == 200 and r.json().get("estado") == "aprobado",
              f"status={r.status_code}")

    cli.close()
    reg.cerrar()


if __name__ == "__main__":
    main()
