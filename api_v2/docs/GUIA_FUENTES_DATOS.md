# Guía de Configuración de Fuentes de Datos

## Resumen

El sistema Farmer Selling API v2 puede leer datos de **dos fuentes**:

| Modo | Fuente | Uso |
|------|--------|-----|
| **CSV** | Carpeta `data/` | Desarrollo local |
| **QVD** | Red QlikSense | Producción |

---

## Cómo Cambiar la Fuente de Datos

### Paso 1: Editar config/config.txt

```ini
# DESARROLLO (CSVs locales)
data_source=csv

# PRODUCCIÓN (QVDs en red)
# data_source=qvd
```

Para producción, cambiar a:
```ini
# DESARROLLO (CSVs locales)
# data_source=csv

# PRODUCCIÓN (QVDs en red)
data_source=qvd
```

### Paso 2: Reiniciar la API

```bash
# Windows
api.bat

# O directamente
python api.py
```

---

## Archivos de Datos por Modo

### Modo CSV (data_source=csv)

Los archivos se leen de `api_v2/data/`:

| Archivo | Descripción |
|---------|-------------|
| `regresores_cultivos.csv` | Datos históricos de producción y ventas |
| `regresores_externos.csv` | Variables macroeconómicas |
| `magyp.csv` | Datos MAGyP/DJVE |
| `crea_cultivos.csv` | Clusters CREA cultivos |
| `crea_externos.csv` | Clusters CREA externos |
| `bcra-rem.csv` | Expectativas REM |
| `Farmer Selling - Holidays.xlsx` | Parámetros del modelo |

### Modo QVD (data_source=qvd)

Los archivos se leen directamente de la red:

| QVD | Ruta |
|-----|------|
| Matba-Rofex | `//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/5/QVD/DATA_INDICADOR5_00_MatbaRofex_DETALLES.QVD` |
| MAGyP/DJVE | `//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/1/QVD/DATA_INDICADOR01_00_DJVEComprasGranos_DETALLE.QVD` |
| Holidays | `//arsassrvapp5004/QlikSense/USER FILES/FARMER SELLING/Farmer Selling - Holidays.xlsx` |

---

## Diagrama de Flujo

```
┌─────────────────────────────────────────────────────────────┐
│                    config/config.txt                         │
│                    data_source = ?                           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
              ┌───────────────┴───────────────┐
              │                               │
              ▼                               ▼
    ┌─────────────────┐             ┌─────────────────┐
    │   data_source   │             │   data_source   │
    │     = csv       │             │     = qvd       │
    └─────────────────┘             └─────────────────┘
              │                               │
              ▼                               ▼
    ┌─────────────────┐             ┌─────────────────┐
    │  Leer de:       │             │  Leer de:       │
    │  api_v2/data/   │             │  Red QlikSense  │
    │  (CSVs locales) │             │  (QVDs)         │
    └─────────────────┘             └─────────────────┘
              │                               │
              └───────────────┬───────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │   MODELO        │
                    │   Prophet/Lasso │
                    └─────────────────┘
```

---

## Requisitos por Modo

### Modo CSV
- ✅ No requiere conectividad de red
- ✅ Ideal para desarrollo y pruebas
- ⚠️ Los datos deben actualizarse manualmente

### Modo QVD
- ⚠️ Requiere acceso a red `//qliksense.ar.viterra.online`
- ⚠️ Requiere acceso a red `//arsassrvapp5004`
- ⚠️ Requiere librería `qvd-reader` instalada
- ✅ Datos siempre actualizados

---

## Cómo Exportar CSVs desde QVD (Para Desarrollo)

Si necesitas actualizar los CSVs locales:

1. Conectarse al servidor con acceso a QVDs
2. Ejecutar el siguiente script Python:

```python
from qvd import qvd_reader
import pandas as pd

# Exportar Rofex
df = qvd_reader.read('//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/5/QVD/DATA_INDICADOR5_00_MatbaRofex_DETALLES.QVD')
df.to_csv('data/rofex_export.csv', sep=';', index=False)

# Exportar MAGyP
df = qvd_reader.read('//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/1/QVD/DATA_INDICADOR01_00_DJVEComprasGranos_DETALLE.QVD')
df.to_csv('data/magyp.csv', sep=';', index=False)
```

3. Copiar los CSVs a tu máquina de desarrollo

---

## Verificar Configuración Actual

Desde la API:
```
GET http://localhost:8000/monitor
```

O ejecutar:
```bash
cd api_v2/source
python -c "from funciones import get_data_source, is_qvd_mode; print(f'Modo: {get_data_source()} (QVD={is_qvd_mode()})')"
```

---

## Troubleshooting

### Error: "No such file or directory" en QVD
- Verificar conectividad de red a QlikSense
- Verificar que las rutas en config.txt sean correctas
- Probar acceder a las rutas desde el explorador de Windows

### Error: "qvd_reader not found"
- Instalar: `pip install qvd`

### Los datos están desactualizados
- En modo CSV: Actualizar los CSVs manualmente
- En modo QVD: Los datos se actualizan automáticamente desde Qlik

---

*Documento de configuración - Farmer Selling API v2.0*
