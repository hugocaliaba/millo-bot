##Funciones de utilidad, como el logging de operaciones.
## ESTO POR AHORA NOSE USA, PERO PUEDE SER ÚTIL MÁS ADELANTE.
import json

def log_order_details(order, filename="orders_log.txt"):
    """Guarda los detalles de una orden en un archivo."""
    try:
        with open(filename, "a") as f:
            f.write(json.dumps(order, indent=4))
            f.write("\n" + "="*50 + "\n")
        print(f"Detalles de la orden guardados en {filename}")
    except Exception as e:
        print(f"Error al guardar los detalles de la orden: {e}")