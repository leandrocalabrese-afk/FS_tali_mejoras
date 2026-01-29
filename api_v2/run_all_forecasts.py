
import requests
import time

BASE_URL = "http://127.0.0.1:8000"

def trigger_forecast(cultivo):
    print(f"--- Iniciando Pronostico para: {cultivo.upper()} ---")
    try:
        url = f"{BASE_URL}/modelos/{cultivo}"
        start = time.time()
        # Timeout alto porque el modelo tarda en calcular
        response = requests.get(url, timeout=300) 
        
        duration = time.time() - start
        
        if response.status_code == 200:
            print(f"[EXITO] {cultivo.upper()} calculado en {duration:.2f}s")
            print(f"Respuesta (truncada): {str(response.content)[:100]}...")
        else:
            print(f"[ERROR] Fallo {cultivo}. Status: {response.status_code}")
            print(f"Detalle: {response.text}")
            
    except Exception as e:
        print(f"[CRITICAL] Error conectando a la API: {e}")
        print("Asegurate que 'api.bat' o 'python api.py' este corriendo en otra ventana!")

if __name__ == "__main__":
    cultivos = ['soja', 'maiz', 'trigo', 'girasol', 'cebada']
    
    print("Verificando API...")
    try:
        requests.get(BASE_URL, timeout=5)
        print("API detectada ONLINE.")
    except:
        print("!!! LA API NO RESPONDE !!!")
        print("Por favor inicia el servidor primero (ejecuta api.bat o 'python source/api.py')")
        exit(1)
        
    for c in cultivos:
        trigger_forecast(c)
        print("\n")
