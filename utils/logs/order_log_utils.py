from bot_config import BASE_ASSET, QUOTE_ASSET


def log_limit_buy_order_status(order):
    try: 
        """Logs important details of a Binance Limit Buy order safely."""
        # Usamos .get() para cada clave. Si no existe, no se romperá.
        side = order.get('S', 'N/A')
        order_type = order.get('o', 'N/A')
        status = order.get('X', 'N/A')
        

        orig_qty = order.get('q', '0.00')
        executed_qty = order.get('z', '0.00')
        cummulative_quote_qty = order.get('Z', '0.00')
        last_price = order.get('L')
        price = order.get('p')
        if last_price in (None, '0', '0.00000000', 0):
            limit_price = price or 'N/A'
        else:
            limit_price = last_price
        
        # Ahora imprimimos las variables que hemos obtenido de forma segura.
        print(f"Side: {side} | Type: {order_type} | Status: {status}")
        print(f"Original Quantity {BASE_ASSET}: {orig_qty}")
        print(f"Executed Quantity {BASE_ASSET}: {executed_qty}")
        print(f"Total Cost {QUOTE_ASSET}: {cummulative_quote_qty}")
        print(f"Limit Price {QUOTE_ASSET}: {limit_price}")

        print("========================================================================")

    except KeyError as e:
        print(f"Error in log_limit_buy_order_status(). La clave {e} no se encontró en el mensaje.")
        print("Mensaje de orden recibido:", order)
    except Exception as e:
        print(f"Error in log_buy_order_details(). Unexpected error: {e}")
