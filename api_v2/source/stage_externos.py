from fastapi import APIRouter
from fastapi import Response

from datetime import date
import pandas as pd
import numpy as np
from pandas.tseries.offsets import MonthEnd
import datetime
from dateutil.relativedelta import *


from funciones import crea_externos, valores_rem, rem, fechas_futuras, brecha, inicia_stage_externos, dolar_real
from funciones import calcula_cat, finaliza_stage_externos, mes_icea, actualiza_regresores_externos, inicio, ultima
from funciones import dir_data

stage_externos_router = APIRouter()

# ## Funciones de la API
def ipc():
    #funcion de stage de IPC
    #se usan datos en otros stage, calcular primero
    
    #valores nuevos scraping CREA
    ipc = crea_externos('IPC').copy()

    #ipc futuros
    #siguiente semestre REM
    df = valores_rem('Variable == "Precios minoristas (IPC nivel general; INDEC)" and Periodo >= "'+ipc.fecha.max()+'" and Referencia =="var. % mensual"')
        
    df['variable']='IPC'    

    df['valor'] = 1+(df['valor']/100)    
    fechas = list(ipc['fecha'])
    df = df.query('fecha not in @fechas').copy()
    df = df.sort_values('fecha')

 
    ultimo_ipc = ipc.iloc[-1]['valor']
    df['valor'].iloc[0] = ultimo_ipc*df['valor'].iloc[0]
    df['valor'] = df['valor'].cumprod()
    
    ultima_fecha = df.iloc[-1]['fecha']
    ultimo_ipc = df.iloc[-1]['valor']

    #futuros de REM
    fechas_fut = fechas_futuras()
    fi = fechas_fut[fechas_fut['FECHA']>ultima_fecha].copy()

    rem_api = rem()
    #prox_12 = rem_api.query('Variable == "Precios minoristas (IPC nivel general; INDEC)" and Fecha =="'+rem_api['Fecha'].max()+'" and Periodo in ["Próx. 12 meses"]')['Promedio'].values[0]
    prox_12 = rem_api.query(
        'Variable == "Precios minoristas (IPC nivel general; INDEC)" and ' + 
        'Fecha =="' + rem_api['Fecha'].max() + '" and ' + 
        'Periodo.str.lower().str.replace(r"\s+", " ").str.match(r"pr[oó]x\.?\s*12\s*meses")'
        )['Promedio'].values[0]        
    
    prox_12 = prox_12/12/100

    fi['valor'] = 1+prox_12

    fi['valor'].iloc[0] = ultimo_ipc*(1+prox_12)
    fi['valor'] = fi['valor'].cumprod()
    fi.rename(columns={'FECHA':'fecha'}, inplace = True)
    fi['variable']='IPC'
    fi['fecha'] = fi['fecha'].dt.strftime("%Y-%m-%d")
    fi.sort_values('fecha',inplace = True)
    
    final = pd.concat([ipc,df,fi])
    if len(final)>0:
        actualiza_regresores_externos(final,'regresores_externos_temp')



def dolar():
    dolar = crea_externos('$/U$S')
    
    df = valores_rem('Variable == "Tipo de cambio nominal" and Referencia == "$/USD" and Periodo>"'+dolar.fecha.max()+'"')

    df['variable']='$/U$S'    

    #concatenacion datos nuevos + semestre REM
    fechas_hist = list(dolar['fecha'])
    df = df.query('fecha not in @fechas_hist')
    df = df.sort_values('fecha')
    df = pd.concat([dolar,df])

    df.drop_duplicates(subset=['fecha','variable'],keep='last',inplace=True)

    #calculo valores futuros al semestre
    ultimo_dolar = df.iloc[-1]['valor']
    ultima_fecha = df.iloc[-1]['fecha']

    rem_api = rem()
    #prox_12 = rem_api.query('Variable == "Tipo de cambio nominal" and Fecha =="'+rem_api['Fecha'].max()+'" and Periodo in ["Próx. 12 meses"]')['Promedio'].values[0]
    prox_12 = rem_api.query(
        'Variable == "Tipo de cambio nominal" and ' + 
        'Fecha =="' + rem_api['Fecha'].max() + '" and ' + 
        'Periodo.str.lower().str.replace(r"\s+", " ").str.match(r"pr[oó]x\.?\s*12\s*meses")'
        )['Promedio'].values[0]
    
    dif = (prox_12 - ultimo_dolar)/6

    fechas_fut = fechas_futuras()
    fd = fechas_fut[fechas_fut['FECHA']>ultima_fecha].copy()
    fd['valor'] = dif
    fd['valor'].iloc[0] = ultimo_dolar+dif
    
    fd['valor'] = fd['valor'].cumsum()
    
    fd.rename(columns={'FECHA':'fecha'},inplace = True)
    fd['variable'] = '$/U$S'
    fd['fecha'] = fd['fecha'].dt.strftime("%Y-%m-%d")     
        
    dolar = pd.concat([df,fd])

    #se actualiza el csv porque se utiliza en los stages siguientes
    if len(dolar)>0:
        actualiza_regresores_externos(dolar,'regresores_externos_temp')

    #otros que van con stage dolar    
    brecha()
    #brecha_cat()
    cat = calcula_cat('BRECHA','regresores_externos_temp')
    if len(cat)>0:
        actualiza_regresores_externos(cat,'regresores_externos_temp')

    dolar_real()
    #dolar_real_cat()
    cat = calcula_cat('DOLAR_REAL','regresores_externos_temp')
    if len(cat)>0:
        actualiza_regresores_externos(cat,'regresores_externos_temp')


def icea():
    df = pd.read_csv(dir_data()+'crea_icea.csv', sep=';')
    actualiza_regresores_externos(df,'regresores_externos_temp')
    
    #icea_cat()
    cat = calcula_cat('ICEA','regresores_externos_temp')
    if len(cat)>0:
        actualiza_regresores_externos(cat,'regresores_externos_temp')


def inflacion_interanual():
    hist = pd.read_csv(dir_data()+'regresores_externos_temp.csv', sep=';').copy()

    #fecha ultima ipc inter
    ultimo = hist[hist['variable'] == 'IPC (Int. Anual)'].fecha.max()

    ia = hist[hist.variable == 'IPC'].copy()
    ia['inter'] = 0
    for i in range(len(ia)-1,11,-1):
        ia['inter'].iloc[i] = float(ia['valor'].iloc[i])/float(ia['valor'].iloc[i-12])*100

    ia = ia[ia['fecha']>=ultimo]

    ia.drop(columns='valor',inplace = True)
    ia.rename(columns = {'inter':'valor'}, inplace = True)
    ia['variable'] = 'IPC (Int. Anual)'

    if len(ia)>0:
        actualiza_regresores_externos(ia,'regresores_externos_temp')


def badlar():    
    #valores nuevos
    desde = datetime.datetime.strptime(inicio(),'%Y-%m-%d')
    hasta = datetime.datetime.strptime(ultima('BADLAR','regresores_externos_temp'),'%Y-%m-%d')

    if hasta>desde:
        df = valores_rem('Variable == "Tasa de interés (BADLAR)" and Fecha >= "'+(desde-relativedelta(months=2)).strftime('%Y-%m-%d')+'" and Referencia == "TNA; %"').copy()
    else:
        df = valores_rem('Variable == "Tasa de interés (BADLAR)" and Fecha >= "'+(hasta-relativedelta(months=2)).strftime('%Y-%m-%d')+'" and Referencia == "TNA; %"').copy()
 
    if len(df) == 0:
        return
    
    df['variable']='BADLAR'
    
    #meses siguientes
    rem_api = rem()
    ultima_tasa = df.iloc[0]['valor']
    ultima_fecha = df.iloc[0]['fecha']
 
    #correccion ene 2025, no publicaron badlar el 12/2024
    #usa la ultima proyección de tasa encontrada
    latest_badlar_date = rem_api[rem_api['Variable'] == "Tasa de interés (BADLAR)"]["Fecha"].max()

    prox_12 = rem_api.query(
   'Variable == "Tasa de interés (BADLAR)" and ' + 
   'Fecha =="' + latest_badlar_date + '" and ' + 
   'Periodo.str.lower().str.replace(r"\s+", " ").str.match(r"pr[oó]x\.?\s*12\s*meses")'
   )['Promedio'].values[0]
           
    dif = (prox_12 - ultima_tasa)/6

    fechas_fut = fechas_futuras()    
    ft = fechas_fut[fechas_fut['FECHA']>ultima_fecha].copy()
    ft['valor'] = dif
   
    ft['valor'].iloc[0] = ultima_tasa+dif
        
    ft['valor'] = ft['valor'].cumsum()
        
    ft.rename(columns={'FECHA':'fecha'},inplace = True)
    ft['variable'] = 'BADLAR'
    ft['fecha'] = ft['fecha'].dt.strftime("%Y-%m-%d")
        
    final = pd.concat([df,ft])
    if len(final)>0:
        actualiza_regresores_externos(final,'regresores_externos_temp')    
    

def tasa_real():
    hist = pd.read_csv(dir_data()+'regresores_externos_temp.csv', sep=';')

    tasa_real = hist[hist.variable == 'BADLAR']
    tasa_real.valor = tasa_real.valor.astype(float)
    
    ia = hist[hist.variable == 'IPC (Int. Anual)']
    ia.valor = ia.valor.astype(float)

    tasa_real = tasa_real.merge(ia[['fecha','valor']],how='left',on='fecha')
    tasa_real['valor_x'] = tasa_real['valor_x']/tasa_real['valor_y']
    tasa_real.drop(columns='valor_y',inplace=True)
    tasa_real.rename(columns = {'valor_x':'valor'},inplace = True)
    tasa_real['variable'] = 'TASA REAL'
    tasa_real.sort_values(by='fecha',inplace = True)
    tasa_real.reset_index(inplace = True, drop=True)
        
    if len(tasa_real)>0:
        actualiza_regresores_externos(tasa_real,'regresores_externos_temp')
    
    #tasa_real_cat()
    cat = calcula_cat('TASA REAL','regresores_externos_temp')
    if len(cat)>0:
        actualiza_regresores_externos(cat,'regresores_externos_temp')



#endpoint stage externos
@stage_externos_router.get("/stage/externos/", response_class = Response)
def get_stage_externos():
    inicia_stage_externos()
    ipc()
    dolar()
    inflacion_interanual()
    badlar()
    tasa_real()
    icea()
    finaliza_stage_externos()

    externos = pd.read_csv(dir_data()+'regresores_externos.csv', sep=';')

    return '{"stage_externos":'+externos.to_json(orient = 'records', force_ascii=False)+"}"
