# backend/doctor.py

import os
import sys

print("--- Python-Doctor: Analizando el entorno ---")

# 1. ¿Desde dónde estamos ejecutando esto?
current_working_directory = os.getcwd()
print(f"\n[1] Directorio de trabajo actual:\n    {current_working_directory}\n")

# 2. ¿Dónde está buscando Python los módulos?
# La primera ruta de la lista es la más importante.
print("[2] Rutas de búsqueda de Python (sys.path):")
for path in sys.path:
    print(f"    - {path}")
print("\n")

# 3. ¿Qué ve Python dentro de la carpeta 'app'?
app_path = os.path.join(current_working_directory, 'app')
print(f"[3] Comprobando el contenido de la carpeta 'app' en:\n    {app_path}\n")

if not os.path.isdir(app_path):
    print("!!! PROBLEMA CRÍTICO: La carpeta 'app' no existe o no es un directorio. !!!")
else:
    print("    OK: La carpeta 'app' existe. Su contenido es:")
try:
    app_contents = os.listdir(app_path)
    if not app_contents:
        print("        - (La carpeta 'app' está vacía)")
    for item in app_contents:
        print(f"        - {item}")
    print("\n")

    # 4. Comprobación final: ¿Existe el archivo __init__.py en trading_bot?
    trading_bot_init_path = os.path.join(app_path, 'trading_bot', '__init__.py')
    print(f"[4] Comprobando si existe el archivo crucial en:\n    {trading_bot_init_path}\n")

    if os.path.isfile(trading_bot_init_path):
        print("    ¡EXCELENTE! El archivo '__init__.py' en 'trading_bot' SÍ existe.")
        print("    El problema podría ser más sutil (un typo en el nombre de la carpeta, etc.)")
    else:
        print("!!! PROBLEMA ENCONTRADO: El archivo '__init__.py' NO se encuentra dentro de 'app/trading_bot'. !!!")
        print("    Sin este archivo, Python NO PUEDE reconocer 'trading_bot' como un módulo importable.")
        print("    Asegúrate de que el archivo existe y se llama exactamente '__init__.py'.")

except Exception as e:
    print(f"    Ocurrió un error inesperado al leer la carpeta 'app': {e}")

print("\n--- Fin del diagnóstico ---")