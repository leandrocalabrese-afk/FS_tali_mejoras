# Farmer Selling API v2 - Informe Funcional

## 1. Descripción General

**Farmer Selling** es un sistema de pronóstico de ventas de granos que utiliza modelos de Machine Learning (Prophet + Lasso) para predecir el comportamiento de venta de productores agrícolas en Argentina.

### Cultivos Soportados
- 🌱 Soja
- 🌽 Maíz
- 🌾 Trigo
- 🌻 Girasol
- 🌿 Cebada

---

## 2. Funcionalidades Principales

### 2.1 Pronóstico de Ventas
El sistema genera pronósticos mensuales de venta para cada cultivo, considerando:
- **Datos históricos** de ventas (fuente: MAGyP/DJVE)
- **Precios futuros** (fuente: Matba-Rofex)
- **Variables macroeconómicas** (tipo de cambio, inflación, etc.)
- **Eventos estacionales** (cosecha, siembra, sequías)

### 2.2 Endpoints Disponibles

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/` | GET | Bienvenida y lista de endpoints |
| `/modelos/soja` | GET | Ejecutar pronóstico de Soja |
| `/modelos/maiz` | GET | Ejecutar pronóstico de Maíz |
| `/modelos/trigo` | GET | Ejecutar pronóstico de Trigo |
| `/modelos/girasol` | GET | Ejecutar pronóstico de Girasol |
| `/modelos/cebada` | GET | Ejecutar pronóstico de Cebada |
| `/monitor` | GET | Estado completo del sistema |
| `/monitor/html` | GET | Dashboard visual de monitoreo |
| `/docs` | GET | Documentación interactiva (Swagger) |

### 2.3 Formato de Salida

Cada pronóstico genera:
1. **JSON Response**: Datos estructurados para consumo por Qlik u otros sistemas
2. **Excel Output**: Archivo `output_{Cultivo}.xlsx` en carpeta `outputs/`
3. **Snapshot Histórico**: Copia fechada en `outputs/history/` para trazabilidad

---

## 3. Flujo de Uso

### 3.1 Ejecución Manual (Navegador)
1. Abrir `http://localhost:8000/docs`
2. Seleccionar el endpoint del cultivo deseado
3. Click en "Try it out" → "Execute"
4. Ver resultado JSON o ir a carpeta `outputs/`

### 3.2 Ejecución Automática (Script)
```bash
cd api_v2
python run_all_forecasts.py
```
Este script ejecuta todos los cultivos secuencialmente.

### 3.3 Integración con Qlik
Qlik puede consumir directamente:
- Los endpoints JSON de la API
- Los archivos Excel generados en `outputs/`

---

## 4. Monitoreo y Alertas

### 4.1 Dashboard de Monitoreo
Acceder a `http://localhost:8000/monitor/html` para ver:
- Estado general del sistema
- Frescura de datos de entrada
- Drift de pronósticos
- Estado de dependencias

### 4.2 Alertas Configurables
En `config/config.txt`:
- `alert_input_delay_days=45` → Alerta si datos tienen más de 45 días
- `alert_forecast_drift_pct=0.20` → Alerta si pronóstico varía más de 20%

---

## 5. Usuarios y Permisos

El sistema está diseñado para:
- **Analistas de Negocio**: Interpretar pronósticos en Qlik
- **Equipo de Research**: Ajustar parámetros del modelo
- **IT/DevOps**: Monitorear estado del sistema

---

## 6. Contacto y Soporte

Para modificaciones al modelo o nuevos requerimientos, contactar al equipo de Analytics/Research.

---

*Documento generado automáticamente - Farmer Selling API v2.0*
