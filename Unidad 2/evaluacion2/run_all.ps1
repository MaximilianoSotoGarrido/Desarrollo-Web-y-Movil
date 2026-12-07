# Levanta todos los servicios de OfiExpress en ventanas separadas (Windows PowerShell).
# Uso (desde la carpeta evaluacion2):
#     powershell -ExecutionPolicy Bypass -File .\run_all.ps1
# Requisitos previos: MongoDB corriendo, 'pip install -r requirements.txt',
# 'npm.cmd install' dentro de graphql-gateway y 'python generar_env.py' (una vez).

$base = $PSScriptRoot
$archivoEnv = Join-Path $base ".env"

if (-not (Test-Path $archivoEnv)) {
    Write-Host "No existe .env. Ejecute primero:  python generar_env.py" -ForegroundColor Red
    exit 1
}

# Carga las variables del .env en esta sesion y las ventanas hijas las heredan.
Get-Content $archivoEnv | ForEach-Object {
    if ($_ -match '^\s*([A-Z_]+)=(.*)$') {
        Set-Item -Path "Env:$($matches[1])" -Value $matches[2]
    }
}

function Start-Servicio($titulo, $carpeta, $comando) {
    $ruta = Join-Path $base $carpeta
    $arranque = "Set-Location '$ruta'; `$host.UI.RawUI.WindowTitle='$titulo'; $comando"
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $arranque
    Start-Sleep -Milliseconds 800
}

# El administrador de secretos va primero: los demas le piden sus secretos al arrancar.
Start-Servicio "secret-manager" "secret-manager"  "python -m uvicorn secret_manager:app --host 127.0.0.1 --port 8200"
Start-Sleep -Seconds 2
Start-Servicio "auth-service"   "auth-service"    "python -m uvicorn auth_service:app --host 127.0.0.1 --port 8100"
Start-Servicio "inventory"      "inventory"       "python -m uvicorn inventory:app --host 127.0.0.1 --port 9000"
Start-Servicio "orders"         "orders"          "python -m uvicorn orders:app --host 127.0.0.1 --port 9100"
Start-Servicio "clients"        "clients"         "python -m uvicorn clients:app --host 127.0.0.1 --port 9200"
Start-Servicio "payments"       "payments"        "python -m uvicorn payments:app --host 127.0.0.1 --port 9300"
Start-Servicio "graphql"        "graphql-gateway" "node server.js"
Start-Sleep -Seconds 2
Start-Servicio "API-GATEWAY"    "gateway"         "python -m uvicorn gateway:app --host 0.0.0.0 --port 8000"

Write-Host ""
Write-Host "Servicios iniciados en ventanas separadas." -ForegroundColor Green
Write-Host "Ahora, en esta ventana:  python seed.py   y luego   python tests\pruebas.py" -ForegroundColor Yellow
