from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from scraping import scraping_router
from stage_externos import stage_externos_router
from stage_cultivos import stage_cultivos_router
from modelo import girasol_router, soja_router, maiz_router, trigo_router, cebada_router
from monitor_calidad import run_full_check, check_inputs, check_outputs, check_system

import os
import uvicorn
from datetime import datetime

app = FastAPI(
    title="Farmer Selling API v2",
    description="API de Pronóstico de Ventas de Granos - Viterra Argentina",
    version="2.0.0"
)

@app.get("/")
async def welcome() -> dict:
    return {
        "message": "Bienvenido a la API Farmer Selling de Viterra",
        "version": "2.0.0",
        "endpoints": {
            "modelos": "/modelos/{cultivo} - Ejecutar pronóstico",
            "monitor": "/monitor - Estado del sistema",
            "docs": "/docs - Documentación interactiva"
        }
    }


# ============ MONITOR ENDPOINTS ============

@app.get("/monitor", tags=["Monitor"])
async def monitor_full():
    """
    Ejecuta todas las validaciones de calidad y retorna resumen completo.
    
    Incluye:
    - Validación de inputs (frescura de datos, nulls)
    - Validación de outputs (drift de pronósticos)
    - Estado del sistema (dependencias, paths)
    """
    return run_full_check()


@app.get("/monitor/inputs", tags=["Monitor"])
async def monitor_inputs():
    """Valida solo los datos de entrada (regresores, holidays)"""
    return {
        "timestamp": datetime.now().isoformat(),
        "checks": check_inputs()
    }


@app.get("/monitor/outputs", tags=["Monitor"])
async def monitor_outputs():
    """Valida solo los outputs y detecta drift en pronósticos"""
    return {
        "timestamp": datetime.now().isoformat(),
        "checks": check_outputs()
    }


@app.get("/monitor/system", tags=["Monitor"])
async def monitor_system():
    """Verifica estado del sistema (dependencias, paths)"""
    return {
        "timestamp": datetime.now().isoformat(),
        "checks": check_system()
    }


@app.get("/monitor/html", response_class=HTMLResponse, tags=["Monitor"])
async def monitor_dashboard():
    """Dashboard HTML con estado del sistema"""
    results = run_full_check()
    
    # Generar HTML
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>FS Monitor - Dashboard</title>
        <style>
            body {{ font-family: 'Segoe UI', sans-serif; background: #1a1a2e; color: #eee; padding: 20px; }}
            .container {{ max-width: 1200px; margin: 0 auto; }}
            h1 {{ color: #00d4aa; }}
            .card {{ background: #16213e; border-radius: 10px; padding: 20px; margin: 15px 0; }}
            .status-ok {{ color: #00d4aa; }}
            .status-warning {{ color: #ffa500; }}
            .status-error {{ color: #ff4757; }}
            .status-info {{ color: #54a0ff; }}
            table {{ width: 100%; border-collapse: collapse; }}
            th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #2a2a4a; }}
            th {{ color: #00d4aa; }}
            .summary {{ display: flex; gap: 20px; flex-wrap: wrap; }}
            .summary-item {{ background: #0f3460; padding: 20px 30px; border-radius: 10px; text-align: center; }}
            .summary-item h2 {{ margin: 0; font-size: 2em; }}
            .summary-item p {{ margin: 5px 0 0 0; opacity: 0.7; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🌾 Farmer Selling - Monitor de Calidad</h1>
            <p>Última actualización: {results['timestamp']}</p>
            
            <div class="summary">
                <div class="summary-item">
                    <h2 class="{'status-ok' if results['summary']['overall_status'] == 'HEALTHY' else 'status-warning' if results['summary']['overall_status'] == 'WARNING' else 'status-error'}">{results['summary']['overall_status']}</h2>
                    <p>Estado General</p>
                </div>
                <div class="summary-item">
                    <h2 class="status-ok">{results['summary']['ok']}</h2>
                    <p>✅ OK</p>
                </div>
                <div class="summary-item">
                    <h2 class="status-warning">{results['summary']['warnings']}</h2>
                    <p>⚠️ Warnings</p>
                </div>
                <div class="summary-item">
                    <h2 class="status-error">{results['summary']['errors']}</h2>
                    <p>❌ Errors</p>
                </div>
            </div>
            
            <div class="card">
                <h2>📥 Inputs</h2>
                <table>
                    <tr><th>Check</th><th>Status</th><th>Value</th><th>Detail</th></tr>
                    {''.join(f"<tr><td>{c['check']}</td><td class='status-{c['status'].lower()}'>{c['status']}</td><td>{c.get('value', '-')}</td><td>{c.get('detail', '-')}</td></tr>" for c in results['inputs'])}
                </table>
            </div>
            
            <div class="card">
                <h2>📤 Outputs</h2>
                <table>
                    <tr><th>Check</th><th>Status</th><th>Value</th><th>Detail</th></tr>
                    {''.join(f"<tr><td>{c['check']}</td><td class='status-{c['status'].lower() if c['status'] != 'ALERTA' else 'warning'}'>{c['status']}</td><td>{c.get('value', '-')}</td><td>{c.get('detail', '-')}</td></tr>" for c in results['outputs'])}
                </table>
            </div>
            
            <div class="card">
                <h2>⚙️ Sistema</h2>
                <table>
                    <tr><th>Check</th><th>Status</th><th>Value</th></tr>
                    {''.join(f"<tr><td>{c['check']}</td><td class='status-{c['status'].lower()}'>{c['status']}</td><td>{c.get('value', '-')}</td></tr>" for c in results['system'])}
                </table>
            </div>
        </div>
    </body>
    </html>
    """
    return html


# ============ MODEL ROUTERS ============

app.include_router(scraping_router)
app.include_router(stage_externos_router)
app.include_router(stage_cultivos_router)
app.include_router(girasol_router)
app.include_router(soja_router)
app.include_router(maiz_router)
app.include_router(trigo_router)
app.include_router(cebada_router)

cwd = os.getcwd()
print(f'inside python cwd is: {cwd}')

if __name__ == "__main__":
    if os.environ.get('COMPUTERNAME') == 'ARSASSRVAPDBI01':
        # Servidor producción
        uvicorn.run("api:app", host="0.0.0.0", port=8002, log_level="info", reload=True)
    else:       
        # Desarrollo local
        uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
