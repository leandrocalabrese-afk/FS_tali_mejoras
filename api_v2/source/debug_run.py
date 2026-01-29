import traceback
import sys

# Redirect stderr to a file for full traceback
sys.stderr = open('error_log.txt', 'w')

try:
    from modelo import modelo_soja
    import asyncio
    asyncio.run(modelo_soja())
except Exception as e:
    traceback.print_exc()
finally:
    sys.stderr.close()
    
# Print the error log
with open('error_log.txt', 'r') as f:
    print(f.read())
