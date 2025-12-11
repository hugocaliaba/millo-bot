# Pasos para correr el bot:

## 1- Asegurarse de tener Python instalado

## 2- Crear un virtual envirionment:
```bash 
python3 -m venv venv
```
Igual para Windows desde PowerShell

## 3 Activar el virtual envirionment

En Mac:
```bash
source venv/bin/activate
```

En Windows:
```powershell
.\venv\Scripts\Activate.ps1
```

Si en Windows tira error de "cannot be loaded because running scripts is disabled on this system", primero debe ejecutarse:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

## 4- Instalar las dependencias:
```bash
pip install -r requirements.txt
```
Igual para Windows desde PowerShell

## 5- Iniciar el bot:

En Mac:
```bash
python3 main.py
```

En Windows:
```powershell
.\venv\Scripts\python.exe main.py
```

# Docker:

## Levantar los contenedores (app + redis)

```bash
docker compose up --build
```
## Levantar los contenedores detached (app + redis)

```bash
docker compose up --build -d
```
## Eliminar contenedores y limpiar redis

```bash
docker compose down -v
```
Cuidado: esto elimina todo redis y sus datos.