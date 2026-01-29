"""
Configuración de Fuentes de Datos - Farmer Selling API v2
==========================================================
Este módulo centraliza la configuración de fuentes de datos.
Permite cambiar entre CSV (desarrollo) y QVD (producción) fácilmente.
"""

import os
from typing import Dict, Any

# Directorio donde está este archivo
DIR_SOURCE = os.path.dirname(os.path.abspath(__file__))
DIR_PROYECTO = os.path.dirname(DIR_SOURCE)


def load_config() -> Dict[str, str]:
    """
    Carga la configuración desde config/config.txt
    
    Returns:
        Diccionario con todas las configuraciones
    """
    config = {}
    config_path = os.path.join(DIR_PROYECTO, 'config', 'config.txt')
    
    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    config[key.strip()] = value.strip()
    
    # Defaults
    config.setdefault('data_source', 'csv')
    config.setdefault('server', '//arsassrvapp5004')
    
    return config


def get_data_source() -> str:
    """
    Retorna la fuente de datos configurada ('csv' o 'qvd')
    """
    return load_config().get('data_source', 'csv')


def is_qvd_mode() -> bool:
    """
    Retorna True si está en modo QVD (producción)
    """
    return get_data_source().lower() == 'qvd'


def is_csv_mode() -> bool:
    """
    Retorna True si está en modo CSV (desarrollo)
    """
    return get_data_source().lower() == 'csv'


def get_qvd_path(qvd_type: str) -> str:
    """
    Retorna la ruta del QVD según el tipo.
    
    Args:
        qvd_type: 'rofex' o 'magyp'
    
    Returns:
        Ruta completa al archivo QVD
    """
    config = load_config()
    
    paths = {
        'rofex': config.get(
            'qvd_rofex', 
            '//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/5/QVD/DATA_INDICADOR5_00_MatbaRofex_DETALLES.QVD'
        ),
        'magyp': config.get(
            'qvd_magyp',
            '//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/1/QVD/DATA_INDICADOR01_00_DJVEComprasGranos_DETALLE.QVD'
        )
    }
    
    return paths.get(qvd_type, '')


def get_csv_path(csv_name: str) -> str:
    """
    Retorna la ruta del CSV desde la carpeta data/.
    
    Args:
        csv_name: Nombre del archivo (con o sin .csv)
    
    Returns:
        Ruta completa al archivo CSV
    """
    if not csv_name.endswith('.csv'):
        csv_name += '.csv'
    
    return os.path.join(DIR_PROYECTO, 'data', csv_name)


def get_holidays_path() -> str:
    """
    Retorna la ruta al archivo de Holidays según configuración.
    """
    config = load_config()
    
    # Modo producción: Red
    if is_qvd_mode():
        network_path = config.get(
            'holidays_network',
            '//arsassrvapp5004/QlikSense/USER FILES/FARMER SELLING/Farmer Selling - Holidays.xlsx'
        )
        if os.path.exists(network_path):
            return network_path
    
    # Fallback: Local real
    local_real = os.path.join(DIR_PROYECTO, 'data', 'Farmer Selling - Holidays.xlsx')
    if os.path.exists(local_real):
        return local_real
    
    # Fallback: Dummy
    return os.path.join(DIR_PROYECTO, 'data', 'dummy_holidays.xlsx')


# ============ INFO PARA LOGGING ============

def print_config_info():
    """Imprime información de configuración actual"""
    config = load_config()
    
    print("=" * 50)
    print("  FARMER SELLING - CONFIGURACIÓN")
    print("=" * 50)
    print(f"  Modo: {'QVD (Producción)' if is_qvd_mode() else 'CSV (Desarrollo)'}")
    print(f"  Data Source: {config.get('data_source')}")
    print(f"  Servidor: {config.get('server')}")
    
    if is_qvd_mode():
        print(f"  QVD Rofex: {config.get('qvd_rofex', 'default')}")
        print(f"  QVD MAGyP: {config.get('qvd_magyp', 'default')}")
    else:
        print(f"  CSV Path: {os.path.join(DIR_PROYECTO, 'data')}")
    
    print("=" * 50)


if __name__ == "__main__":
    print_config_info()
