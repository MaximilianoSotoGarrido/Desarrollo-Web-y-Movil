"""
Genera el archivo .env con secretos nuevos para este despliegue.

Los secretos NO se escriben en el codigo: cada vez que se instala el proyecto se
generan valores aleatorios distintos. El archivo .env queda excluido del
repositorio (.gitignore).

Ejecutar una vez, desde la carpeta evaluacion2:
    python generar_env.py
"""
import os
import secrets

RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def nuevo():
    return secrets.token_urlsafe(24)


def main():
    if os.path.exists(RUTA):
        print(".env ya existe; borrelo si quiere generar secretos nuevos (rotacion).")
        return

    valores = {
        "MONGODB_URI": "mongodb://localhost:27017",
        "VAULT_ADDR": "http://127.0.0.1:8200",
        # Un token de acceso al administrador de secretos por cada servicio.
        "VAULT_TOKEN_GATEWAY": nuevo(),
        "VAULT_TOKEN_AUTH": nuevo(),
        "VAULT_TOKEN_INVENTORY": nuevo(),
        "VAULT_TOKEN_ORDERS": nuevo(),
        "VAULT_TOKEN_CLIENTS": nuevo(),
        "VAULT_TOKEN_PAYMENTS": nuevo(),
        "VAULT_TOKEN_GRAPHQL": nuevo(),
        # Secretos que guarda el administrador de secretos.
        "AUTH_INTROSPECTION_SECRET": nuevo(),
        "INVENTORY_SECRET": nuevo(),
        "ORDERS_SECRET": nuevo(),
        "CLIENTS_SECRET": nuevo(),
        "PAYMENTS_SECRET": nuevo(),
        "GRAPHQL_SECRET": nuevo(),
        "PAYMENT_PROVIDER_API_KEY": nuevo(),
    }
    with open(RUTA, "w", encoding="utf-8") as f:
        f.write("# Generado por generar_env.py. No subir a GitHub.\n")
        for clave, valor in valores.items():
            f.write(f"{clave}={valor}\n")
    print(f".env creado con {len(valores)} variables.")


if __name__ == "__main__":
    main()
