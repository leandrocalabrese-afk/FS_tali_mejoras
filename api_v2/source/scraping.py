from fastapi import APIRouter
from fastapi import Response
from fastapi import HTTPException
import datetime
from datetime import date
from dateutil.relativedelta import *
import pandas as pd
from pandas.tseries.offsets import MonthEnd
import json
from typing import Union

import warnings
warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')


from funciones import crea, cosecha, actualiza_regresores_cultivos, df_api, actualiza_regresores_externos,df_api_externos
from funciones import ultima
from funciones import inicio, mes_icea, fecha_rem_csv, cosecha_ajuste, download_file_from_google_drive
from funciones import dir_data


scraping_router = APIRouter()


# ## Funciones de la API

# #### Fuente CREA cultivos
def get_precio_soja():
    cosecha_so = cosecha_ajuste('Soja')
  
    #ultimos precios
    soja = crea('Soja','PRECIO SOJA')

    soja['cultivo'] = 'SOJA'
    soja.sort_values('fecha')
    soja['cosecha'] = soja.apply(lambda x: cosecha(x.fecha,cosecha_so),axis = 1)
    soja.reset_index(inplace=True, drop = True)

    soja.fillna(method = 'ffill',inplace = True)

    if len(soja)>0:
        actualiza_regresores_cultivos(soja,'crea_cultivos')
 
def get_precio_maiz():
    cosecha_mz = cosecha_ajuste('Maiz')

    #ultimos precios
    maiz = crea('Maíz','PRECIO MAIZ')
    
    maiz['cultivo'] = 'MAIZ'
    maiz.sort_values('fecha')
    maiz['cosecha'] = maiz.apply(lambda x: cosecha(x.fecha,cosecha_mz),axis = 1)
    maiz.reset_index(inplace=True, drop = True)

    maiz.fillna(method = 'ffill',inplace = True)

    if len(maiz)>0:
        actualiza_regresores_cultivos(maiz,'crea_cultivos')
    

def get_precio_trigo():
    cosecha_tr = cosecha_ajuste('Trigo')
    
    #ultimos precios
    trigo = crea('Trigo','PRECIO TRIGO')

    trigo['cultivo'] = 'TRIGO'
    trigo.sort_values('fecha')
    trigo['cosecha'] = trigo.apply(lambda x: cosecha(x.fecha,cosecha_tr),axis = 1)
    trigo.reset_index(inplace=True, drop = True)

    trigo.fillna(method = 'ffill',inplace = True)
    
    if len(trigo)>0:
        actualiza_regresores_cultivos(trigo,'crea_cultivos')
    
def get_precio_girasol():
    #serie girasol. No cotiza futuros
    cosecha_gi = cosecha_ajuste('Girasol')
    
    #ultimos precios
    girasol = crea('Girasol','PRECIO GIRASOL')

    girasol['cultivo'] = 'GIRASOL'
    girasol.sort_values('fecha')
    girasol['cosecha'] = girasol.apply(lambda x: cosecha(x.fecha,cosecha_gi),axis = 1)

    girasol.reset_index(inplace=True, drop = True)

    girasol.fillna(method = 'ffill',inplace = True)
    
    if len(girasol)>0:
        actualiza_regresores_cultivos(girasol,'crea_cultivos')
    

@scraping_router.get("/scraping/crea-cultivos/", response_class = Response)
def get_crea_cultivos(api_desde: Union[date, None] = None, api_hasta: Union[date,None] = None):
    get_precio_soja()
    get_precio_maiz()
    get_precio_trigo()
    get_precio_girasol()
    
    crea = df_api(['PRECIO SOJA','PRECIO MAIZ','PRECIO TRIGO','PRECIO GIRASOL'],'crea_cultivos')
    
    #generacion del json
    if api_desde or api_hasta:
        return '{"crea_cultivos":'+crea.query('Fecha >= "'+api_desde.strftime('%Y-%m-%d')+'" and Fecha <= "'+api_hasta.strftime('%Y-%m-%d')+'"').to_json(orient = 'records', force_ascii=False)+"}"
    else:
        return '{"crea_cultivos":'+crea.to_json(orient = 'records', force_ascii=False)+"}"



# CREA externos

def get_dolar():
    #dolar oficial y MEP
    dolar = crea('Dólar oficial','$/U$S')
    if len(dolar)>0:
        actualiza_regresores_externos(dolar,'crea_externos')
    
    mep = crea('Dólar MEP','U$S MEP')
    if len(mep)>0:
        actualiza_regresores_externos(mep,'crea_externos')

def get_ipc():
    #IPC
    ipc = crea('IPC Empalme','IPC')
    if len(ipc)>0:
        actualiza_regresores_externos(ipc,'crea_externos')


@scraping_router.get("/scraping/crea-externos/", response_class = Response)
def get_crea_externos(api_desde: Union[date, None] = None, api_hasta: Union[date,None] = None):
    get_dolar()
    get_ipc()
    
    crea = df_api(['$/U$S','U$S MEP','IPC'],'crea_externos')
    
    #generacion del json
    if api_desde or api_hasta:
        return '{"crea_externos":'+crea.query('Fecha >= "'+api_desde.strftime('%Y-%m-%d')+'" and Fecha <= "'+api_hasta.strftime('%Y-%m-%d')+'"').to_json(orient = 'records', force_ascii=False)+"}"
    else:
        return '{"crea_externos":'+crea.to_json(orient = 'records', force_ascii=False)+"}"





@scraping_router.get("/scraping/icea/", response_class = Response)
def get_icea(api_desde: Union[date, None] = None, api_hasta: Union[date,None] = None):
    try:
        icea = pd.read_csv('https://redcrea.org.ar/csv/icea.csv')
    except:
        #error al intentar bajar el archivo de ICEA
        raise HTTPException(status_code=424, detail="Error de acceso: https://redcrea.org.ar/csv/icea.csv")  
        
    df_icea = icea[['indice','fecha','situacion_de_su_empresa']].query('indice == "Agropecuario"')
    df_icea.rename(columns = {'fecha':'FECHA','situacion_de_su_empresa':'SUBIND_SIT_EMPRESA'},inplace=True)
    df_icea['FECHA'] = (pd.to_datetime(df_icea['FECHA'], format='%b-%y') + pd.offsets.MonthEnd(0)).dt.strftime('%Y-%m-%d')
    df_icea.drop(columns='indice', inplace=True)
    
    #desde: mes anterior al corriente
    desde = inicio()
    hasta = ultima('ICEA','crea_icea')

    #ICEA es cuatrimestral, se ajustan las fechas para incluir meses que pueden estar en el medio del cuat
    if hasta>desde:            
        filtro = df_icea[df_icea['FECHA'] < desde]['FECHA'].max()
        df_icea = df_icea.query('FECHA >= "'+filtro+'"')
    else:
        filtro = df_icea[df_icea['FECHA'] < hasta]['FECHA'].max()
        df_icea = df_icea.query('FECHA >= "'+filtro+'"')    

    filtro = datetime.datetime.strptime(filtro,'%Y-%m-%d')
    f_ini = mes_icea(datetime.datetime(year=filtro.year,month=filtro.month, day=filtro.day))
    f_fin = df_icea[['FECHA']].max().values[0]
    f_icea = pd.date_range(start = f_ini, end = datetime.datetime.strptime(f_fin, '%Y-%m-%d'), freq='MS').tolist()
 
    df = pd.DataFrame(f_icea,columns=['FECHA'])
                
    df['FECHA'] = pd.to_datetime(df['FECHA']) + pd.offsets.MonthEnd(0)
    df['FECHA'] = df['FECHA'].dt.strftime("%Y-%m-%d")
        
    df = df.merge(df_icea[['FECHA','SUBIND_SIT_EMPRESA']],how = 'left', left_on = 'FECHA',right_on = 'FECHA')
    #completa meses intra cuatrimestre
    df.fillna(method = 'ffill',inplace = True)
    
    df.rename(columns={'SUBIND_SIT_EMPRESA':'valor','FECHA':'fecha'},inplace = True)
    df['variable'] = 'ICEA'    
    df.fillna(method = 'ffill',inplace = True)

    #conversion fecha a string
    #df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")

    #si hay datos nuevos se actualiza el archivo
    if len(df)>0:
        actualiza_regresores_externos(df,'crea_icea')
        
    icea_api = df_api_externos(['ICEA'],'crea_icea')

    #generacion del json
    if api_desde or api_hasta:
        return '{"icea":'+icea_api.query('Fecha >= "'+api_desde.strftime('%Y-%m-%d')+'" and Fecha <= "'+api_hasta.strftime('%Y-%m-%d')+'"').to_json(orient = 'records', force_ascii=False)+"}"
    else:
        return '{"icea":'+icea_api.to_json(orient = 'records', force_ascii=False)+"}"
    
    
@scraping_router.get("/scraping/rem/", response_class = Response)
def get_rem(api_desde: Union[date, None] = None, api_hasta: Union[date,None] = None):
    #BCRA REM
    #si el csv de rem es de hoy se devuelve directamente
    if datetime.datetime.today().date()>fecha_rem_csv().date():
        ## Parametros BCRA REM
        #rem_url = 'http://www.bcra.gob.ar/Pdfs/PublicacionesEstadisticas/Base%20de%20Resultados%20del%20REM%20web.xlsx'
        #feb 2024 nueva url
        rem_url = 'https://www.bcra.gob.ar/Pdfs/PublicacionesEstadisticas/historico-relevamiento-expectativas-mercado.xlsx'
        rem_hoja = 'Base de Datos Completa'
        rem_fila_encabezado = 1
        #variables a leer
        rem_variables = ['Tasa de interés (BADLAR)','Tipo de cambio nominal','Precios minoristas (IPC nivel general; INDEC)']
        #columnas
        rem_columnas = ['Fecha de pronóstico', 'Variable', 'Referencia', 'Período', 'Mediana','Promedio']
        ## FIN Parametros REM
    
        #Si la descarga no responde salimos con excepcion HTTP
        try:
            rem_df = pd.read_excel(rem_url,sheet_name = rem_hoja, engine = 'openpyxl', header = rem_fila_encabezado)
            #filtro de variables a utilizar
            rem_api = rem_df.query("Variable in @rem_variables")

            #filtro de columnas a utilizar
            rem_api = rem_api[rem_api.columns.intersection(rem_columnas)]

            #renombrado de colummas
            rem_api.rename(columns={'Fecha de pronóstico':'Fecha','Período':'Periodo'}, inplace=True)
            rem_api['Fecha'] = rem_api['Fecha'].dt.strftime('%Y-%m-%d')
                
            rem_api.to_csv(dir_data()+'bcra-rem.csv', sep = ';', index = False)
        except Exception as error:
            print('An exception ocurred: ', type(error).__name__,'-',error)
            #error al intentar bajar el archivo de BCRA
            #raise HTTPException(status_code=424, detail="Error de acceso: "+rem_url)  
    else:
        rem_api = pd.read_csv(dir_data()+'bcra-rem.csv', sep = ';')
        try:
            rem_api['Fecha'] = rem_api['Fecha'].dt.strftime('%Y-%m-%d')
        except:
            pass

    #generacion del json
    if api_desde or api_hasta:
        return '{"rem":'+rem_api.query('Fecha >= "'+api_desde.strftime('%Y-%m-%d')+'" and Fecha <= "'+api_hasta.strftime('%Y-%m-%d')+'"').to_json(orient = 'records', force_ascii=False)+"}"
    else:
        return '{"rem":'+rem_api.to_json(orient = 'records', force_ascii=False)+"}"


