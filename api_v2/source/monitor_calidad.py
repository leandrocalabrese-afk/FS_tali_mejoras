"""
Monitor de Calidad - Farmer Selling API v2
==========================================
Sistema de monitoreo para validar inputs, outputs y detectar anomalías.
"""

import pandas as pd
import numpy as np
import os
import glob
from datetime import datetime
from typing import Dict, List, Any

# Importar configuración
try:
    from funciones import dir_data, get_holidays_file, DIR_PROYECTO
except ImportError:
    DIR_PROYECTO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    def dir_data(): 
        return os.path.join(DIR_PROYECTO, 'data/')


def load_config() -> Dict[str, str]:
    """Carga configuración desde config.txt"""
    config = {}
    config_path = os.path.join(DIR_PROYECTO, 'config', 'config.txt')
    
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    config[key.strip()] = value.strip()
    
    # Defaults
    config.setdefault('alert_input_delay_days', '45')
    config.setdefault('alert_forecast_drift_pct', '0.20')
    
    return config


def check_inputs() -> List[Dict[str, Any]]:
    """
    Valida la frescura y calidad de los datos de entrada.
    
    Returns:
        Lista de resultados de validación
    """
    config = load_config()
    max_delay = int(config.get('alert_input_delay_days', 45))
    
    reporte = []
    hoy = datetime.now()
    
    # 1. Check Regresores Cultivos (freshness)
    try:
        path = os.path.join(dir_data(), 'regresores_cultivos.csv')
        if os.path.exists(path):
            df = pd.read_csv(path, sep=';')
            df['fecha'] = pd.to_datetime(df['fecha'], errors='coerce')
            ultima_fecha = df['fecha'].max()
            dias_delay = (hoy - ultima_fecha).days
            
            status = "OK" if dias_delay < max_delay else "WARNING"
            reporte.append({
                'check': 'Input Freshness - Cultivos',
                'status': status,
                'value': str(ultima_fecha.date()),
                'detail': f"Delay: {dias_delay} días (max: {max_delay})",
                'timestamp': hoy.isoformat()
            })
        else:
            reporte.append({
                'check': 'Input Freshness - Cultivos',
                'status': 'ERROR',
                'value': None,
                'detail': 'Archivo no encontrado',
                'timestamp': hoy.isoformat()
            })
    except Exception as e:
        reporte.append({
            'check': 'Input Freshness - Cultivos',
            'status': 'ERROR',
            'value': None,
            'detail': str(e),
            'timestamp': hoy.isoformat()
        })
    
    # 2. Check Regresores Externos
    try:
        path = os.path.join(dir_data(), 'regresores_externos.csv')
        if os.path.exists(path):
            df = pd.read_csv(path, sep=';')
            df['fecha'] = pd.to_datetime(df['fecha'], errors='coerce')
            ultima_fecha = df['fecha'].max()
            dias_delay = (hoy - ultima_fecha).days
            
            status = "OK" if dias_delay < max_delay else "WARNING"
            reporte.append({
                'check': 'Input Freshness - Externos',
                'status': status,
                'value': str(ultima_fecha.date()),
                'detail': f"Delay: {dias_delay} días",
                'timestamp': hoy.isoformat()
            })
    except Exception as e:
        reporte.append({
            'check': 'Input Freshness - Externos',
            'status': 'ERROR',
            'value': None,
            'detail': str(e),
            'timestamp': hoy.isoformat()
        })
    
    # 3. Check Holidays Excel (parámetros modelo)
    try:
        holidays_path = get_holidays_file()
        if os.path.exists(holidays_path):
            mod_time = datetime.fromtimestamp(os.path.getmtime(holidays_path))
            dias = (hoy - mod_time).days
            
            reporte.append({
                'check': 'Input File - Holidays',
                'status': 'OK',
                'value': holidays_path.split('/')[-1],
                'detail': f"Última modificación: {mod_time.date()} ({dias} días)",
                'timestamp': hoy.isoformat()
            })
        else:
            reporte.append({
                'check': 'Input File - Holidays',
                'status': 'ERROR',
                'value': None,
                'detail': 'Archivo no accesible',
                'timestamp': hoy.isoformat()
            })
    except Exception as e:
        reporte.append({
            'check': 'Input File - Holidays',
            'status': 'WARNING',
            'value': None,
            'detail': str(e),
            'timestamp': hoy.isoformat()
        })
    
    # 4. Check integridad de datos (nulls, outliers)
    try:
        path = os.path.join(dir_data(), 'regresores_cultivos.csv')
        if os.path.exists(path):
            df = pd.read_csv(path, sep=';')
            null_pct = df.isnull().sum().sum() / (df.shape[0] * df.shape[1]) * 100
            
            status = "OK" if null_pct < 5 else "WARNING" if null_pct < 20 else "ERROR"
            reporte.append({
                'check': 'Data Quality - Nulls',
                'status': status,
                'value': f"{null_pct:.1f}%",
                'detail': f"Porcentaje de valores nulos en regresores_cultivos",
                'timestamp': hoy.isoformat()
            })
    except Exception as e:
        pass
    
    return reporte


def check_outputs() -> List[Dict[str, Any]]:
    """
    Valida los outputs y detecta drift en pronósticos.
    
    Returns:
        Lista de resultados de validación
    """
    config = load_config()
    max_drift = float(config.get('alert_forecast_drift_pct', 0.20))
    
    reporte = []
    hoy = datetime.now()
    
    output_dir = os.path.join(DIR_PROYECTO, 'outputs', 'history')
    
    if not os.path.exists(output_dir):
        reporte.append({
            'check': 'Output History',
            'status': 'INFO',
            'value': None,
            'detail': 'No hay historial de pronósticos aún',
            'timestamp': hoy.isoformat()
        })
        return reporte
    
    # Analizar cada cultivo
    for cultivo in ['Soja', 'Maiz', 'Trigo', 'Girasol', 'Cebada']:
        # Buscar snapshots (soporta xlsx y parquet)
        files_xlsx = sorted(glob.glob(os.path.join(output_dir, f'output_{cultivo}_*.xlsx')))
        files_parquet = sorted(glob.glob(os.path.join(output_dir, f'output_{cultivo}_*.parquet')))
        files = files_xlsx + files_parquet
        
        if len(files) == 0:
            continue
            
        if len(files) < 2:
            reporte.append({
                'check': f'Forecast Drift - {cultivo}',
                'status': 'INFO',
                'value': f"{len(files)} snapshot(s)",
                'detail': 'Historial insuficiente para comparación',
                'timestamp': hoy.isoformat()
            })
            continue
        
        try:
            # Cargar último y penúltimo
            atual_path = files[-1]
            prev_path = files[-2]
            
            if atual_path.endswith('.parquet'):
                df_curr = pd.read_parquet(atual_path)
            else:
                df_curr = pd.read_excel(atual_path)
                
            if prev_path.endswith('.parquet'):
                df_prev = pd.read_parquet(prev_path)
            else:
                df_prev = pd.read_excel(prev_path)
            
            # Calcular total forecasted
            if 'yhat' in df_curr.columns:
                # Filtrar solo pronósticos futuros (no históricos)
                df_curr_fut = df_curr[df_curr['ds'] >= pd.Timestamp.now()]
                df_prev_fut = df_prev[df_prev['ds'] >= pd.Timestamp.now() - pd.Timedelta(days=30)]
                
                if len(df_curr_fut) > 0 and len(df_prev_fut) > 0:
                    total_curr = df_curr_fut['yhat'].sum()
                    total_prev = df_prev_fut['yhat'].sum()
                    
                    if total_prev != 0:
                        diff = (total_curr - total_prev) / abs(total_prev)
                        
                        status = "OK" if abs(diff) < max_drift else "ALERTA"
                        reporte.append({
                            'check': f'Forecast Drift - {cultivo}',
                            'status': status,
                            'value': f"{diff:+.1%}",
                            'detail': f"Cambio total forecast: {total_prev:,.0f} → {total_curr:,.0f}",
                            'timestamp': hoy.isoformat()
                        })
                    
        except Exception as e:
            reporte.append({
                'check': f'Forecast Drift - {cultivo}',
                'status': 'ERROR',
                'value': None,
                'detail': str(e),
                'timestamp': hoy.isoformat()
            })
    
    # Check último output generado
    all_outputs = glob.glob(os.path.join(DIR_PROYECTO, 'outputs', 'output_*.xlsx'))
    if all_outputs:
        latest = max(all_outputs, key=os.path.getmtime)
        mod_time = datetime.fromtimestamp(os.path.getmtime(latest))
        
        reporte.append({
            'check': 'Last Output Generated',
            'status': 'OK',
            'value': os.path.basename(latest),
            'detail': f"Generado: {mod_time.strftime('%Y-%m-%d %H:%M')}",
            'timestamp': hoy.isoformat()
        })
    
    return reporte


def check_system() -> Dict[str, Any]:
    """
    Verifica estado del sistema (dependencias, paths, etc).
    """
    checks = []
    hoy = datetime.now()
    
    # Check Prophet
    try:
        import prophet
        checks.append({
            'check': 'Dependency - Prophet',
            'status': 'OK',
            'value': prophet.__version__ if hasattr(prophet, '__version__') else 'installed',
            'detail': None,
            'timestamp': hoy.isoformat()
        })
    except ImportError:
        checks.append({
            'check': 'Dependency - Prophet',
            'status': 'ERROR',
            'value': None,
            'detail': 'Prophet no instalado',
            'timestamp': hoy.isoformat()
        })
    
    # Check QVD Reader
    try:
        from qvd import qvd_reader
        checks.append({
            'check': 'Dependency - QVD Reader',
            'status': 'OK',
            'value': 'installed',
            'detail': None,
            'timestamp': hoy.isoformat()
        })
    except ImportError:
        checks.append({
            'check': 'Dependency - QVD Reader',
            'status': 'WARNING',
            'value': None,
            'detail': 'QVD Reader no disponible - usando CSVs',
            'timestamp': hoy.isoformat()
        })
    
    # Check paths
    paths_to_check = [
        ('Data Directory', dir_data()),
        ('Outputs Directory', os.path.join(DIR_PROYECTO, 'outputs')),
        ('Config Directory', os.path.join(DIR_PROYECTO, 'config'))
    ]
    
    for name, path in paths_to_check:
        exists = os.path.exists(path)
        checks.append({
            'check': f'Path - {name}',
            'status': 'OK' if exists else 'ERROR',
            'value': path,
            'detail': 'Existe' if exists else 'No encontrado',
            'timestamp': hoy.isoformat()
        })
    
    return checks


def run_full_check() -> Dict[str, Any]:
    """
    Ejecuta todas las validaciones y retorna resumen completo.
    """
    results = {
        'timestamp': datetime.now().isoformat(),
        'inputs': check_inputs(),
        'outputs': check_outputs(),
        'system': check_system()
    }
    
    # Calcular resumen
    all_checks = results['inputs'] + results['outputs'] + results['system']
    
    results['summary'] = {
        'total_checks': len(all_checks),
        'ok': sum(1 for c in all_checks if c['status'] == 'OK'),
        'warnings': sum(1 for c in all_checks if c['status'] == 'WARNING'),
        'errors': sum(1 for c in all_checks if c['status'] == 'ERROR'),
        'info': sum(1 for c in all_checks if c['status'] in ['INFO', 'ALERTA']),
        'overall_status': 'HEALTHY' if all(c['status'] in ['OK', 'INFO'] for c in all_checks) else 
                         'DEGRADED' if any(c['status'] == 'ERROR' for c in all_checks) else 'WARNING'
    }
    
    return results


# CLI para pruebas
if __name__ == "__main__":
    print("=" * 60)
    print("  FARMER SELLING - MONITOR DE CALIDAD")
    print("=" * 60)
    
    results = run_full_check()
    
    print(f"\n📊 RESUMEN")
    print(f"   Estado General: {results['summary']['overall_status']}")
    print(f"   ✅ OK: {results['summary']['ok']}")
    print(f"   ⚠️ Warnings: {results['summary']['warnings']}")
    print(f"   ❌ Errors: {results['summary']['errors']}")
    
    print(f"\n📥 INPUTS")
    for check in results['inputs']:
        icon = "✅" if check['status'] == 'OK' else "⚠️" if check['status'] == 'WARNING' else "❌"
        print(f"   {icon} {check['check']}: {check.get('value', 'N/A')} - {check.get('detail', '')}")
    
    print(f"\n📤 OUTPUTS")
    for check in results['outputs']:
        icon = "✅" if check['status'] == 'OK' else "⚠️" if check['status'] in ['WARNING', 'ALERTA'] else "ℹ️" if check['status'] == 'INFO' else "❌"
        print(f"   {icon} {check['check']}: {check.get('value', 'N/A')} - {check.get('detail', '')}")
    
    print(f"\n⚙️ SISTEMA")
    for check in results['system']:
        icon = "✅" if check['status'] == 'OK' else "⚠️" if check['status'] == 'WARNING' else "❌"
        print(f"   {icon} {check['check']}: {check.get('value', 'N/A')}")
    
    print("\n" + "=" * 60)
