# Farmer Selling API v2 - Informe Técnico

## 1. Arquitectura del Sistema

### 1.1 Stack Tecnológico
| Componente | Tecnología | Versión |
|------------|------------|---------|
| Backend | Python | 3.10+ |
| API Framework | FastAPI | 0.100+ |
| Modelo ML | Prophet (Facebook) | 1.1+ |
| Regresión | Scikit-learn (Lasso) | 1.0+ |
| Data Processing | Pandas | 2.0+ |
| Servidor ASGI | Uvicorn | 0.20+ |
| Lectura QVD | qvd-reader | - |

### 1.2 Estructura de Carpetas
```
api_v2/
├── source/                 # Código fuente
│   ├── api.py             # Entry point FastAPI
│   ├── modelo.py          # Modelo Prophet + lógica principal
│   ├── funciones.py       # Funciones auxiliares (1800+ líneas)
│   ├── monitor_calidad.py # Sistema de monitoreo
│   ├── scraping.py        # Scrapers de datos externos
│   ├── stage_cultivos.py  # Procesamiento de datos cultivos
│   └── stage_externos.py  # Procesamiento regresores externos
├── data/                   # Datos de entrada (CSVs)
│   ├── regresores_cultivos.csv
│   ├── regresores_externos.csv
│   ├── magyp.csv
│   └── ...
├── outputs/               # Outputs del modelo
│   ├── output_Soja.xlsx
│   ├── history/           # Snapshots históricos
│   └── ...
├── config/                # Configuración
│   └── config.txt
├── docs/                  # Documentación
└── api.bat               # Script de inicio Windows
```

---

## 2. Flujo de Datos

### 2.1 Pipeline de Ejecución

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FARMER SELLING v2                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐      │
│  │  DATA    │    │  STAGE   │    │  MODEL   │    │  OUTPUT  │      │
│  │  SOURCES │───▶│ PROCESS  │───▶│  TRAIN   │───▶│ GENERATE │      │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘      │
│       │                                               │              │
│       ▼                                               ▼              │
│  ┌──────────┐                                   ┌──────────┐        │
│  │ • QVD    │                                   │ • JSON   │        │
│  │ • CSV    │                                   │ • Excel  │        │
│  │ • Excel  │                                   │ • History│        │
│  │ • APIs   │                                   └──────────┘        │
│  └──────────┘                                                        │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Fuentes de Datos

| Fuente | Tipo | Ubicación | Descripción |
|--------|------|-----------|-------------|
| MAGyP/DJVE | QVD/CSV | `data/magyp.csv` | Ventas históricas de granos |
| Matba-Rofex | QVD | Red QlikSense | Precios futuros |
| BCRA-REM | API | Scraping | Expectativas inflación/TC |
| Holidays | Excel | Red/Local | Parámetros del modelo |
| CREA | CSV | `data/crea_*.csv` | Clusters de comportamiento |

### 2.3 Cambio de Fuente de Datos

Para cambiar entre CSV (local) y QVD (red):

1. Editar `config/config.txt`:
```ini
# Cambiar de CSV a QVD
data_source=qvd

# O mantener CSV
data_source=csv
```

2. Asegurar acceso a rutas de red:
```ini
qvd_rofex=//qliksense.ar.viterra.online/QlikSense/DATA/...
qvd_magyp=//qliksense.ar.viterra.online/QlikSense/DATA/...
```

---

## 3. Modelo de Pronóstico

### 3.1 Arquitectura del Modelo

```
┌─────────────────────────────────────────────────────────────────┐
│                     MODELO HÍBRIDO                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────┐         ┌──────────────────┐             │
│  │   LASSO RIDGE    │         │     PROPHET      │             │
│  │   REGRESSION     │         │   TIME SERIES    │             │
│  ├──────────────────┤         ├──────────────────┤             │
│  │ • Producción     │         │ • Tendencia      │             │
│  │ • Precios        │──┐  ┌──▶│ • Estacionalidad │             │
│  │ • Variables Ext. │  │  │   │ • Regresores     │             │
│  └──────────────────┘  │  │   │ • Holidays       │             │
│           │            │  │   └──────────────────┘             │
│           ▼            │  │            │                        │
│  ┌──────────────────┐  │  │            ▼                        │
│  │ Cantidad Total   │──┘  │   ┌──────────────────┐             │
│  │ (Campaña)        │     │   │   FORECAST       │             │
│  └──────────────────┘     │   │   MENSUAL        │             │
│                           │   └──────────────────┘             │
│                           │            │                        │
│                           └────────────┘                        │
└─────────────────────────────────────────────────────────────────┘
```

### 3.2 Parámetros del Modelo

Configurables en `FS - Calibrador del Modelo.xlsx`:

| Parámetro | Descripción | Default |
|-----------|-------------|---------|
| `seasonality_mode` | Tipo de estacionalidad | multiplicative |
| `changepoint_prior_scale` | Flexibilidad de tendencia | 0.05 |
| `seasonality_prior_scale` | Fuerza de estacionalidad | 10 |
| `yearly_fourier_order` | Complejidad ciclo anual | 10 |

### 3.3 Regresores Utilizados

**Continuos:**
- Precio del cultivo
- Tipo de cambio
- ICEA (Índice Costo)
- Retenciones

**Categóricos (Holidays):**
- Eventos de cosecha
- Sequías
- Cambios regulatorios

---

## 4. API REST

### 4.1 Endpoints

```yaml
GET /:
  description: Bienvenida
  response: JSON con info de endpoints

GET /modelos/{cultivo}:
  description: Ejecuta pronóstico
  params:
    cultivo: [soja, maiz, trigo, girasol, cebada]
  response: Array JSON con forecast

GET /monitor:
  description: Estado del sistema (JSON)
  
GET /monitor/html:
  description: Dashboard visual

GET /monitor/inputs:
  description: Solo validación de inputs

GET /monitor/outputs:
  description: Solo validación de outputs

GET /docs:
  description: Swagger UI automático
```

### 4.2 Respuesta de Pronóstico

```json
{
  "soja": [
    {
      "version": "2026-01-29 14:29- CL0 - Soja: Escenario",
      "Producto": "Soja",
      "ds": "2026-04-30",
      "Mes OC": 2.0,
      "Cosecha": 2026,
      "Crop": "Old Crop",
      "Fuente": "Prophet",
      "variable": "yhat",
      "valor": 4532.15,
      "Clasificacion": "Pronostico"
    }
  ]
}
```

---

## 5. Monitoreo de Calidad

### 5.1 Checks Implementados

| Check | Tipo | Umbral | Acción |
|-------|------|--------|--------|
| Input Freshness | Input | 45 días | WARNING si excede |
| Data Nulls | Input | 5% | WARNING si excede |
| Forecast Drift | Output | 20% | ALERTA si excede |
| Dependencias | Sistema | - | ERROR si falta |

### 5.2 Snapshots Históricos

Cada ejecución guarda una copia en `outputs/history/`:
```
output_Soja_2026-01-29.xlsx
output_Soja_2026-01-30.xlsx
...
```

Esto permite:
- Auditar cambios en pronósticos
- Detectar drift
- Rollback si es necesario

---

## 6. Despliegue

### 6.1 Desarrollo Local
```bash
cd api_v2/source
python api.py
# Servidor en http://localhost:8000
```

### 6.2 Servidor Producción
```bash
# Ejecutar api.bat en el servidor
# o
python api.py  # Detecta COMPUTERNAME y usa puerto 8002
```

### 6.3 Variables de Entorno
| Variable | Descripción |
|----------|-------------|
| `COMPUTERNAME` | Detecta servidor producción |

---

## 7. Solución de Problemas

### 7.1 Errores Comunes

| Error | Causa | Solución |
|-------|-------|----------|
| `UndefinedVariableError` | query() con numpy types | Usar .isin() en vez de query() |
| `FileNotFoundError` | Ruta de red no accesible | Verificar acceso a `//arsassrvapp5004` |
| `KeyError: 'Columna'` | Estructura de Excel cambió | Revisar `Farmer Selling - Holidays.xlsx` |

### 7.2 Logs
Los logs se imprimen en consola. Para debug detallado:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

---

## 8. Mantenimiento

### 8.1 Actualización de Datos
1. Ejecutar scrapers: `GET /scraping/rem`, `/scraping/magyp`
2. Re-ejecutar modelos: `GET /modelos/{cultivo}`

### 8.2 Recalibración del Modelo
1. Editar `FS - Calibrador del Modelo.xlsx`
2. Reiniciar API
3. Ejecutar pronósticos

---

*Documento técnico - Farmer Selling API v2.0*
*Última actualización: 2026-01-29*
