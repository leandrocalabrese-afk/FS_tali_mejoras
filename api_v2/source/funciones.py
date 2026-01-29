import pandas as pd
import numpy as np
import datetime
from dateutil.relativedelta import *
from pandas.tseries.offsets import MonthEnd
import re
import requests
import os
import pyRofex

# Modelling libraries
from sklearn.model_selection import LeaveOneOut
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LinearRegression, LassoCV
from sklearn.preprocessing import StandardScaler, MinMaxScaler

from sklearn.cluster import KMeans
import itertools as it

##NUEVO
from qvd import qvd_reader


# Directorio donde está funciones.py
DIR_SOURCE = os.path.dirname(os.path.abspath(__file__))

# Directorio raíz del proyecto (un nivel arriba de source/)
DIR_PROYECTO = os.path.dirname(DIR_SOURCE)


def load_full_config():
    """Carga toda la configuración desde config/config.txt"""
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


def get_data_source():
    """Retorna 'csv' o 'qvd' según configuración"""
    return load_full_config().get('data_source', 'csv').lower()


def is_qvd_mode():
    """Retorna True si está en modo QVD (producción)"""
    return get_data_source() == 'qvd'


def servidor():
    config = load_full_config()
    return config.get('server', '//arsassrvapp5004').replace('//', '')


# Directorio data
data_dir = os.path.join(DIR_PROYECTO, 'data/')

#archivo de calibracion
calibracion = os.path.join(DIR_SOURCE, 'FS - Calibrador del Modelo.xlsx')


def dir_data():
    return data_dir


#ruta a server prod
#\\arsassrvapp5004\QlikSense\USER FILES\FARMER SELLING

#HOLIDAYS PRODUCCION

#HOLIDAYS PRODUCCION
def get_holidays_file():
    # 1. Prioridad: Archivo REAL local (copiado de producción o API v1)
    local_real = os.path.join(dir_data(), 'Farmer Selling - Holidays.xlsx')
    if os.path.exists(local_real):
        print(f"*** AVISO: Usando archivo REAL local: {local_real} ***")
        return local_real

    # 2. Intentar Red (si hay VPN/Conectividad)
    try:
        network_path = '//'+servidor()+'/QlikSense/USER FILES/FARMER SELLING/Farmer Selling - Holidays.xlsx'
        if os.path.exists(network_path):
            return network_path
    except:
        pass
    
    # 3. Fallback dummy (solo desarrollo)
    local_path = os.path.join(dir_data(), 'dummy_holidays.xlsx')
    if os.path.exists(local_path):
        print(f"*** AVISO: Usando archivo Dummy local: {local_path} ***")
        return local_path
        
    return '//'+servidor()+'/QlikSense/USER FILES/FARMER SELLING/Farmer Selling - Holidays.xlsx'

_df_lasso_cache = None
def get_df_lasso():
    global _df_lasso_cache
    if _df_lasso_cache is None:
        try:
            _df_lasso_cache = pd.read_excel(get_holidays_file(), sheet_name='Lasso', engine='openpyxl')
        except Exception as e:
            print(f"Warning: Could not read holidays file: {e}")
            # Return empty DF or raise depending on strictness, for now return None to allow API start
            return pd.DataFrame() 
    return _df_lasso_cache

#serie sojs: MAY, NOV, ENE
fut_soja = {1:['MAY',5],2:['MAY',5],3:['MAY',5],4:['MAY',5],5:['NOV',11],6:['NOV',11],7:['NOV',11],8:['NOV',11],9:['NOV',11]
            ,10:['NOV',11],11:['ENE',1],12:['ENE',1]}
#cosecha_so = {1:-1,2:-1,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}
cosecha_so = {1:-1,2:-1,3:-1,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}

#serie maiz: ABR, JUL, DIC
fut_maiz = {1:['ABR',4],2:['ABR',4],3:['ABR',4],4:['JUL',7],5:['JUL',7],6:['JUL',7],7:['DIC',12],8:['DIC',12],9:['DIC',12]
            ,10:['DIC',12],11:['DIC',12],12:['ABR',4]}
cosecha_mz = {1:-1,2:-1,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}

#serie trigo: ENE, MAR, JUL
fut_trigo = {1:['MAR',3],2:['MAR',3],3:['JUL',7],4:['JUL',7],5:['JUL',7],6:['JUL',7],7:['ENE',1],8:['ENE',1],9:['ENE',1]
            ,10:['ENE',1],11:['ENE',1],12:['ENE',1]}
cosecha_tr = {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1}

#serie girasol. No cotiza futuros
cosecha_gi = {1:-1,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}

#meses por campaña
meses_campana = {'TRIGO': [11,12,1,2,3,4,5,6,7,8,9,10],
    'SOJA': [3,4,5,6,7,8,9,10,11,12,1,2],
    'MAIZ': [3,4,5,6,7,8,9,10,11,12,1,2],
    'GIRASOL': [2,3,4,5,6,7,8,9,10,11,12,1],
    'CEBADA': [11,12,1,2,3,4,5,6,7,8,9,10]}



#timestamp con fecha, hora y minutos para marcar versiones
def calcula_version():
    return pd.to_datetime('now',utc=True).tz_convert('America/Buenos_Aires').replace(microsecond=0).strftime('%Y-%m-%d %H:%M')

#lectura de archivo de holidays
def holidays_data():
    df = pd.read_excel(get_holidays_file(), sheet_name = 'Holidays', engine='openpyxl')
    df.dropna(axis=1,how='all',inplace=True)
    
    base = pd.DataFrame({'ds':pd.Series(dtype='str'),'holiday':pd.Series(dtype = 'str')})
    final = base.copy()
    for c in df.columns:
        base['ds'] = df[c]
        base.dropna()
        base['holiday'] = c
        final = pd.concat([final,base])
        base = base[0:0]
    final = final[final['ds'].notna()]  
    return final

def cosecha(fecha,ajuste):
    m=pd.to_datetime(fecha,format='%Y-%m-%d').month
    a=pd.to_datetime(fecha,format='%Y-%m-%d').year
    a = a+ajuste[m]
    return a

   

def datos_sequia(fechas):
    #dataframe sequia a partir de holidays, agregado de fina 
    holi_sequia = holidays_data().query('holiday in ["SEQUIA GRUESA" ,"SEQUIA FINA"]', engine='python')
    #holi_sequia = holidays.query('holiday in ["SEQUIA GRUESA" ,"SEQUIA FINA"]')   
    sequia = pd.DataFrame(fechas['ds'])
    fechas_gruesa = holi_sequia[holi_sequia['holiday']=='SEQUIA GRUESA']['ds']+MonthEnd(0)
    sequia['sequia_si'] = sequia['ds'].isin(list(fechas_gruesa))
    sequia['sequia_no'] = ~sequia['ds'].isin(list(fechas_gruesa))
    sequia['sequia_si'] = sequia['sequia_si'].astype(int)
    sequia['sequia_no'] = sequia['sequia_no'].astype(int)

    fechas_fina = holi_sequia[holi_sequia['holiday']=='SEQUIA FINA']['ds']+MonthEnd(0)
    sequia['sequia_fina_si'] = sequia['ds'].isin(list(fechas_fina))
    sequia['sequia_fina_no'] = ~sequia['ds'].isin(list(fechas_fina))
    sequia['sequia_fina_si'] = sequia['sequia_fina_si'].astype(int)
    sequia['sequia_fina_no'] = sequia['sequia_fina_no'].astype(int)
    return sequia


# Función para devolver campaña a partir de la fecha
def get_season(FECHA):  
  mes = pd.to_datetime(FECHA).month  
  anio = pd.to_datetime(FECHA).year  
  
  if mes < 7:
    ini = str(anio-1)[2:]
    fin = str(anio)[2:]
  else:
    ini = str(anio)[2:]
    fin = str(anio+1)[2:]
    
  return(f'{ini}-{fin}')

get_season = np.vectorize(get_season)

# Funcion para sacar los cortes
def get_quartiles(X, seasons, last_season):
  if last_season != None:
    X = X[seasons != last_season]
  p33, p66 = X.quantile(q = [0.33, 0.66])
  return([p33, p66])


# Clasificacion
def get_cats(X, p33, p66):
  if X < p33: 
    X_cat = 'BAJO'
  elif X > p66:
    X_cat = 'ALTO'
  else:
    X_cat = 'MEDIO'
  return(X_cat)

#calcula el mes del inicio del cuatrimestre de la fecha parametro
def mes_icea(hoy):
    if hoy.month in [1,2]:
        return datetime.datetime(year=hoy.year-1,month=11,day=1)
    if hoy.month in [3,4,5,6]:
        return datetime.datetime(year=hoy.year,month=3,day=1)
    if hoy.month in [7,8,9,10]:
        return datetime.datetime(year=hoy.year,month=7,day=1)
    if hoy.month in [11,12]:
        return datetime.datetime(year=hoy.year,month=11,day=1)
        
#magyp
def calcula_old_crop(cultivo, cant_total, ajuste, lasso, hist_cultivos):
    max_cosecha = int(hist_cultivos[hist_cultivos['variable'] == 'OLD_CROP_'+cultivo]['cosecha'].max())
    df = fechasxcosecha(max_cosecha+1,cultivo,ajuste, hist_cultivos)
    df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")

    total = dato_lasso(max_cosecha+1,lasso)

    cant = cant_total[(cant_total['cultivo'] == cultivo) & (cant_total['cosecha'] == max_cosecha+1)]['valor'].astype('float').sum()
    df['valor']  = cant/total
    df['cultivo'] = cultivo
    df['variable'] = 'OLD_CROP_'+cultivo
    #elimino nan
    df = df[df['valor'].notna()]
    
    return df

#regex de numeros con separador de miles y coma decimal
pattern_nro_miles = re.compile(r"^[0-9]{1,3}(\.[0-9]{3})*(,[0-9]+)?$", re.IGNORECASE)
#regex de numeros SIN separador de miles y coma decimal
pattern_nro_coma = re.compile(r"^[0-9]{1,3}([0-9]{3})*(,[0-9]+)?$", re.IGNORECASE)
#regex de numeros SIN separador de miles y punto decimal
pattern_nro_punto = re.compile(r"^[0-9]{1,3}([0-9]{3})*(\.[0-9]+)?$", re.IGNORECASE)

def numeros(dato):
    resultado = dato
    #hay valores None, por eso el try
    try:
        m = pattern_nro_miles.match(dato)
        if m:
            resultado = dato.replace(".","")
            resultado = resultado.replace(",",".")
        
        n = pattern_nro_coma.match(dato)
        if n:
            resultado = resultado.replace(",",".")
    except:
        pass
    return resultado

#excepciones al calculo semanal de fechas
#no hay fechas mal en el ultimo periodo, queda listo si hace falta
fechas_mal = {'2005-05-25':'2005-05-24','2016-05-25':'2016-05-24','2024-05-01':'2024-05-02'}

#magyp
def control_fecha(fecha):
    mal = fechas_mal.get(fecha.strftime('%Y-%m-%d'))
    if mal:
        return mal
    else:
        return fecha.strftime('%Y-%m-%d')

#magyp
def prepara_df(df,producto,semana,cols,borrar):
    #ajuste de titulos
    df.columns = cols

    #columna con producto
    df['producto'] = producto
    #columna con semana
    df['Semana'] = semana.strftime('%Y-%m-%d')
    
    df.drop(columns = borrar,inplace = True)
    #df.columns.values[0] = 'Compras y DJVE'
    #df.columns.values[6] = 'DJVE Acumulado'
    
    return df

# Funcion para reasignar Cosecha según FECHA CONCERTACION
def fix_cosecha(fecha, cosecha, ini, fin, new_crop):
    #print(fecha, cosecha, ini, fin, new_crop)
    ini_cosecha = int(cosecha[0:2])  
    fin_cosecha = int(cosecha[-2:])
    if ini <= fecha <= fin:
        delta = 0
    elif fecha < ini:
        delta = relativedelta(fecha, ini).years - 1
    elif fecha > fin:
        delta = relativedelta(fecha, fin).years + 1
    
    cosecha2 = str(ini_cosecha + delta).zfill(2) + "-" + str(fin_cosecha + delta).zfill(2)
        
    return(cosecha2)


def fechas_futuras(cultivo = None):
    if cultivo is not None:
        mes_crop = {'SOJA': 11, 'MAIZ': 11, 'GIRASOL': 11, 'TRIGO': 7, 'CEBADA': 7}
        hoy = datetime.date.today()

        #meses de la campaña entre mes actual y fin de campaña
        busca = meses_campana[cultivo][meses_campana[cultivo].index(hoy.month):meses_campana[cultivo].index(meses_campana[cultivo][-1])+1]

        #si esta el mes de crop en el rango, es la lista de meses
        proyec = []
        if mes_crop[cultivo] in busca:
            proyec = busca
        else:
            #si no esta el mes de crop en el rango, rango + una campaña
            proyec = busca + meses_campana[cultivo]

        #generacion de la lista de fechas
        fechas_ca = [datetime.date(year = hoy.year, month = proyec[0], day = 1)]
        for m in range(0,len(proyec)-1):
            fechas_ca.append(fechas_ca[-1]+relativedelta(months=1))
        
        df = pd.DataFrame(fechas_ca,columns = ['FECHA'])
        df['FECHA'] = pd.to_datetime(df['FECHA'], format="%Y-%m-%d") + MonthEnd(0)
        #df['FECHA'] = df['FECHA'] + MonthEnd(0)    
    else:
        hoy = datetime.date.today()
        primero = hoy.replace(day=1)
        ultimo_mes = primero - relativedelta(months=1)    
        df =  pd.DataFrame(pd.date_range(start = primero, end = ultimo_mes+relativedelta(months=24), freq='MS').strftime('%Y-%m-%d').to_list(),columns=['FECHA'])
        df['FECHA'] = pd.to_datetime(df['FECHA'], format="%Y-%m-%d") + MonthEnd(0)
    
    return df



def calcula_mediana(df,cosecha,mes,variable):
    return df[(df['variable'] == variable) & (df['cosecha'] < cosecha) & (df['fecha'].dt.month == mes)]['valor'].median()

def mediana_variable(historia,cultivo,variable,fechas,ajuste):
    df = fechas.copy()
    df['cultivo'] = cultivo
    df['variable'] = variable
    df['cosecha'] = df.apply(lambda x: cosecha(x.FECHA,ajuste),axis = 1)
    df['valor'] = df.apply(lambda x: calcula_mediana(historia,x.cosecha,x.FECHA.month,variable), axis = 1)
    df.rename(columns = {'FECHA':'fecha'}, inplace = True)
    df['fecha'] = df['fecha'].dt.strftime('%Y-%m-%d')
    return df    

def futuro_anio(m,a,fut):
    if m >= fut[m][1]:
        a += 1
    return a

    
def fechasxcosecha(cosecha,cultivo,ajuste,hist_cultivos):
    f = hist_cultivos.query('cosecha == 2020 and cultivo == "'+cultivo+'"', engine='python')['fecha'].unique()
    f = pd.to_datetime(f, format='%Y-%m-%d')
    df = pd.DataFrame(f, columns = ['f'])
    df['mes'] = df['f'].dt.month
    df['dia'] = df['f'].dt.day
    df['cosecha'] = cosecha
    df['ajuste'] = df.apply(lambda x: ajuste[x['mes']],axis = 1)
    df['año'] = df['cosecha']-df['ajuste']
    df['fecha'] = df.apply(lambda x: datetime.datetime(year = x['año'], month=x.mes, day=1),axis = 1)
    df['fecha'] = df['fecha'] + MonthEnd(0)    
    df.drop(columns = ['f','mes','dia','ajuste','año'], inplace = True)
    return df

def nuevo_regresor(cultivo,variable,lasso,ajuste,hist_cultivos):
    max_cosecha = int(hist_cultivos[hist_cultivos['variable'] == variable]['cosecha'].max())

    regresor = pd.DataFrame()
    n = 1
    while True:
        valor = dato_lasso(max_cosecha+n,lasso)
        if pd.isna(valor):
            break
        df = fechasxcosecha(max_cosecha+n,cultivo,ajuste,hist_cultivos)
        df['cultivo'] = cultivo
        df['variable'] = variable
        df['valor'] = valor

        regresor = regresor.append(df)
        n += 1
    return regresor

def dato_lasso(cosecha, valor):
    df_lasso = get_df_lasso()
    return df_lasso[df_lasso['Cosecha'] == cosecha][valor].values[0]


#Datos para lasso, combinacion de carga manual desde archivo Holidays y variables calculadas
def datos_lasso(ajuste,cultivo, minag_mensual,df_ext):
    cosecha_tr = {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1}
    cosecha_so = {1:-1,2:-1,3:-1,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}

    datos_n = pd.read_excel(get_holidays_file(),sheet_name = 'Lasso', engine='openpyxl')
    #afuera los crop nulos
    datos_n = datos_n[(datos_n['Crop '+cultivo] == datos_n['Crop '+cultivo]) & (datos_n['Cosecha'] > 2005)].copy()

    #variables calculadas lasso, se usan en todos los modelos
    precio_soja = minag_mensual[(minag_mensual['variable'] == 'PRECIO SOJA')  & (minag_mensual['fecha'].dt.month == 5)  & (minag_mensual['cosecha'] > 2005)].copy()
    precio_soja['cosecha'] = precio_soja.apply(lambda x: cosecha(x.fecha,cosecha_so),axis = 1)    
    precio_soja = precio_soja[['cosecha','valor']]
    precio_soja['valor'] = precio_soja['valor'].astype(float)
    precio_soja.rename(columns = {'valor':'Precio Soja'}, inplace = True)

    precio_trigo = minag_mensual[(minag_mensual['variable'] == 'PRECIO TRIGO')  & (minag_mensual['fecha'].dt.month == 1) & (minag_mensual['cosecha'] > 2005)].copy()
    precio_trigo['cosecha'] = precio_trigo.apply(lambda x: cosecha(x.fecha,cosecha_tr),axis = 1)    
    precio_trigo = precio_trigo[['cosecha','valor']]
    precio_trigo['valor'] = precio_trigo['valor'].astype(float) 
    precio_trigo.rename(columns = {'valor':'Precio Trigo'}, inplace = True)

    #FALTA ver si se repiten valores mas frecuentes, eg ['BAJO','MEDIO'], corregir 
    icea = df_ext.query('variable == "ICEA_Cat"', engine='python').copy()
    icea['cosecha'] = icea.apply(lambda x: cosecha(x.fecha,ajuste),axis = 1)
    icea = icea.groupby(['cosecha'])['valor'].agg(pd.Series.mode).to_frame()
    icea.reset_index(inplace =  True)
    icea = icea[icea['cosecha'] > 2005]
    icea.rename(columns = {'valor':'ICEA'},inplace = True)

    df = pd.merge(pd.merge(precio_soja,precio_trigo,on='cosecha',how='left'),icea,on='cosecha',how='left')

    df['rel_TRIGO_SOJA'] = df['Precio Trigo']/df['Precio Soja']
    df.rename(columns = {'cosecha':'Cosecha'}, inplace = True)
    datos_n = pd.merge(datos_n,df,on='Cosecha',how='left')
    
    #datos de selling de scraping
    df = calcula_selling(cultivo,minag_mensual)
    if cultivo == 'Cebada':
        #cebada tratamiento especial, tomamos selling de archivo holidays hasta 2011 y se calcula el resto
        mask = datos_n['Cosecha'] >= 2012
        mask_indices = datos_n[mask].index
        df_values = df.loc[df['Cosecha'] >= 2012, 'Selling Cebada (y)'].values

        # Tomar el mínimo entre ambas longitudes
        min_len = min(len(mask_indices), len(df_values))

        # Asignar solo la porción que coincide
        datos_n.loc[mask_indices[:min_len], 'Selling Cebada (y)'] = df_values[:min_len]        
    else:
        datos_n.drop(columns = 'Selling '+cultivo+' (y)', inplace = True)
        datos_n = pd.merge(datos_n,df,on='Cosecha',how='left')

    return datos_n


#estacionalidad tardio/temprano. < 40% es tardio
def tardio(p):
    return p<0.5

def calcula_selling(cultivo,minag):
    selling = minag[(minag['variable'] == 'MAGYP') & (minag['cultivo'] == cultivo.upper())].copy()
    selling['valor'] = selling['valor'].astype(float)
    selling = selling.groupby('cosecha')['valor'].sum()
    selling = selling.to_frame().reset_index()
    selling.columns = ['Cosecha','Selling ' +cultivo+' (y)']
    return selling


def datos_holidays(holidays,holi, holi_cat_cult,holi_cat_ext,mes,minag_mensual,df_ext):
    ###############################    
    #holidays, fechas de eventos especiales
    #holidays = holidays_data()
    #holi_sequia = holidays.query('holiday in ["SEQUIA GRUESA" ,"SEQUIA FINA"]')   
    #holidays = holidays.query('holiday in @holi_maiz')
    holidays = holidays.query('holiday in '+str(holi), engine='python').copy()
    holidays['ds'] = holidays['ds']+MonthEnd(0)

    ################################
    #regresores cultivos categoricos que se manejan como holidays
    holi_cult = pd.DataFrame()
    if holi_cat_cult:
        for k in holi_cat_cult:
            for v in holi_cat_cult[k]:
                df = minag_mensual.query('variable == "'+k+'" and valor == "'+v+'"', engine='python').copy()
                df['variable'] = df['variable'] +' '+df['valor']
                holi_cult = pd.concat([holi_cult,df]) 
        holi_cult.drop(columns = ['cultivo','cosecha','valor'], inplace = True)
        holi_cult.rename(columns = {'fecha':'ds','variable':'holiday'}, inplace = True)
    
    ################################
    #regresores externos categoricos que se manejan como holidays
    holi_ext = pd.DataFrame()
    for k in holi_cat_ext:
        for v in holi_cat_ext[k]:
            df = df_ext.query('variable == "'+k+'" and valor == "'+v+'"', engine='python').copy()
            df['variable'] = df['variable'] +' '+df['valor']
            holi_ext = pd.concat([holi_ext,df])
    holi_ext.drop(columns = ['valor'], inplace = True)
    holi_ext.rename(columns = {'fecha':'ds','variable':'holiday'}, inplace = True)    
 

    ini_cos = pd.DataFrame()
    if 'INI_COSECHA_SOJA' in holi:
        fmin = datetime.date(holidays['ds'].min().year,3,holidays['ds'].min().day)
        fmax = datetime.date(holidays['ds'].max().year,3,holidays['ds'].max().day)
        ini_cos = pd.date_range(start=fmin, end = fmax, freq = '12M').to_frame(name = 'ds', index = False)
        ini_cos['holiday'] = 'INI_COSECHA_SOJA'
 
    #holidays especiales
    #las fechas en los que se da tasa alta en abril
    ta = pd.DataFrame()
    if 'TASA ALTA COSECHA' in holi:
        ta = df_ext[(df_ext['variable'] == 'TASA_REAL_Cat') & (df_ext['valor'] == 'ALTO') & (df_ext['fecha'].dt.month == mes)].copy()
        ta['holiday'] = 'TASA ALTA COSECHA'
        ta.rename(columns = {'fecha':'ds'}, inplace = True)
        ta.drop(columns = ['variable','valor'], inplace = True)

    #combinacion de holidays
    holidays = pd.concat([holidays,holi_cult,holi_ext,ini_cos,ta], ignore_index = True)
    return holidays


def datos_temp_tard(fechas,ajuste,datos_n):
    #Dataframe Maiz temprano, tardio a partir de datos manuales
    #lista completa de fechas
    temp_tard = pd.DataFrame(fechas['ds'])
    #agregado de campaña
    temp_tard['Cosecha'] = temp_tard.apply(lambda x: cosecha(x.ds,ajuste),axis = 1)

    #asignacion valor maiz temprano de archivo de carga manual, por campaña
    temp_tard = pd.merge(temp_tard,datos_n[['Cosecha','Maiz Temprano']], how = 'left', on = 'Cosecha')

    #generacion de columnas cualitativas
    temp_tard['tardio'] = temp_tard['Maiz Temprano'].apply(tardio)
    temp_tard['temprano'] = ~temp_tard['Maiz Temprano'].apply(tardio)
    #ajustes
    temp_tard.rename(columns = {'Maiz Temprano': 'MAIZ_TEMP'}, inplace = True)
    temp_tard.drop(columns = 'Cosecha', inplace = True)
    return temp_tard

def datos_lag(productos,minag_mensual,pronostico):
    #generacon de cantidad t+12, uno de los regresores continuos del cultivo
    #seleccion de datos
    lag = minag_mensual.query('cultivo == "'+productos+'" and variable in ["CANT_'+productos+'_2 (y)"]', engine='python').copy()

    #ajuste de la fecha + 1 año
    lag['fecha'] = lag['fecha']+pd.DateOffset(years=1)
    #correccion de campaña
    lag['cosecha'] = lag['cosecha']+1

    #agregado de los primeros 12 meses que salieron
    lag = pd.concat([minag_mensual.query('cultivo == "'+productos+'" and variable in ["CANT_'+productos+'_2 (y)"]', engine='python').head(12),lag])
    lag['variable'] = 'CANT_'+productos+' (T+12)'

    #agregado de los meses faltantes hasta fin de pronostico
    resto = pronostico.query('ds not in '+str(lag['fecha'].dt.date.tolist()), engine='python').copy()
    resto['fecha'] = resto['ds']-pd.DateOffset(years=1)
    resto['cosecha'] = resto['Cosecha'] - 1
    resto = resto.merge(lag[['fecha','cosecha','valor']],on = ['fecha','cosecha'])

    #limpieza y renombrado
    resto.drop(columns = ['fecha','cosecha'],inplace = True)
    resto.rename(columns = {'ds':'fecha','Cosecha':'cosecha'}, inplace = True)
    resto['cultivo'] = productos
    resto['variable'] = 'CANT_'+productos+' (T+12)'

    #concatenado resto al df previo
    lag = pd.concat([lag,resto])
    return lag

def reg_continuos(reg_continuos_cultivo,minag_mensual,lag,productos):
    lista = reg_continuos_cultivo.copy()
    #si se incluye maiz temprano en regresores se elimina, se carga por otro lado
    if 'MAIZ_TEMP' in lista:
        lista.remove('MAIZ_TEMP')

    #regresores continuos del cultivo
    continuos = minag_mensual.query('variable in '+str(lista), engine='python').copy()

    #anexo dataframe de T+12
    continuos = pd.concat([continuos,lag])

    continuos.drop(columns=['cultivo','cosecha'],inplace = True)

    continuos.drop_duplicates(subset=['fecha','variable'], keep='last', inplace = True)

    continuos = continuos.pivot(index=['fecha'], columns='variable',values='valor')
    continuos.reset_index(inplace = True)

    try:
        continuos.drop(columns = 'CANT_'+productos+'_2 (y)', inplace = True)
    except:
        pass
    
    continuos.rename(columns = {'fecha':'FECHA'},inplace=True)
    continuos['FECHA'] = pd.to_datetime(continuos['FECHA'], format='%Y-%m-%d')
    return continuos

def reg_externos(reg_continuos_ext,df_ext):
    #continuos_ext = df_ext.query('variable in '+str(reg_continuos_ext), engine='python').copy()
    continuos_ext = df_ext[df_ext['variable'].isin(reg_continuos_ext)].copy()
    continuos_ext = continuos_ext.pivot(index=['fecha'], columns='variable',values='valor')
    continuos_ext.reset_index(inplace = True)
    continuos_ext.rename(columns = {'fecha':'FECHA'},inplace=True)
    continuos_ext['FECHA'] = pd.to_datetime(continuos_ext['FECHA'], format='%Y-%m-%d')
    return continuos_ext

def datos_minag(minag_mensual,productos):
    #datos del producto
    mi = minag_mensual.query('cultivo == "'+productos+'" and variable in ["CANT_'+productos+'_2 (y)","CANT_TOTAL_'+productos+'","CANT_PROP_2_'+productos+'"]', engine='python').copy()
    mi.drop(columns=['cultivo','cosecha'],inplace = True)
    mi.drop_duplicates(subset=['fecha','variable'], keep='last', inplace = True)
    mi = mi.pivot(index=['fecha'], columns='variable',values='valor')
    mi.reset_index(inplace = True)
    mi.rename(columns = {'fecha':'ds','CANT_'+productos+'_2 (y)':'Cantidad','CANT_TOTAL_'+productos:'Cantidad_total'},inplace=True)
    mi['ds'] = pd.to_datetime(mi['ds'], format='%Y-%m-%d') 
    mi.drop(columns = 'CANT_PROP_2_'+productos, inplace = True)
    return mi



def modelo_lasso(datos_n, cosechas, cultivo):
    # Modelo LASSO
    # Pipeline
    final = Pipeline([
        ('scale', MinMaxScaler()),
        ("lasso", LassoCV())
    ])
    
    # Ajuste datos_n cuando no hay lineas de las cosechas a pronosticar
    # Find which cosechas are missing from the dataframe
    # Use numpy logic directly without query
    missing_cosechas = [c for c in cosechas if c not in datos_n['Cosecha'].values]
    
    # Only proceed if there are missing values
    if len(missing_cosechas) > 0:
        last_row = datos_n.iloc[[-1]]
        new_rows = pd.concat([last_row] * len(missing_cosechas), ignore_index=True)
        new_rows['Cosecha'] = missing_cosechas
        new_rows['Campaña'] = [f"{c-1}-{c}" for c in missing_cosechas]
        datos_n = pd.concat([datos_n, new_rows], ignore_index=True)    
        
    
    # Productos
    datos2 = datos_n.copy()
    # Filter out cosechas to forecast (Validation/Test set logic)
    # datos2 = datos2.query('Cosecha not in '+str(list(cosechas)))
    datos2 = datos2[~datos2['Cosecha'].isin(cosechas)]
    
    # Quedan las campañas historicas para calcular modelo
    campañas = datos2['Cosecha']

    # Vars
    x_vars = ["Crop "+cultivo, "Precio "+cultivo]
    
    dummy_vars = ["ENSO", "Sequia", "Brecha U$S", "ICEA"] 
    rel_vars = ['rel_TRIGO_SOJA'] 
        
    # Filter for training
    # X = datos2.query("Cosecha in @campañas").filter(items = x_vars + dummy_vars + rel_vars).copy()
    mask_train = datos2["Cosecha"].isin(campañas)
    X = datos2.loc[mask_train, x_vars + dummy_vars + rel_vars].copy()
    y = datos2.loc[mask_train, 'Selling '+cultivo+' (y)']

    # Make dummies
    X = pd.get_dummies(X, columns = dummy_vars)
        
    # Fit model
    final.fit(X, y)
    
    # Prediction 
    y_preds = final.predict(X)
    
    # Output
    datos2_full = datos2.loc[mask_train].copy()
    datos2_full.loc[:, "yhat"] = y_preds
    
    datos2_full.rename(columns =  {'Selling '+cultivo+' (y)':'y'}, inplace = True)
    
    # Prediccion campaña nueva
    # New data
    X_new = datos_n.copy()
    
    # Make dummies
    X_new = pd.get_dummies(X_new, columns = dummy_vars)
    
    # Dummies names
    dummy_vars2 = [x for x in X_new.columns if x.startswith(tuple(dummy_vars))]
    
    # Filter last season
    # X_new = X_new.query("Cosecha not in @campañas")
    mask_future = ~datos_n["Cosecha"].isin(campañas)
    X_new = X_new.loc[mask_future]
    
    # Filter variables
    X_new = X_new.filter(items = x_vars + dummy_vars2 + rel_vars)
    
    # Align columns to match training set (fix for sklearn input mismatch)
    # Add missing columns with 0
    for col in X.columns:
        if col not in X_new.columns:
            X_new[col] = 0
    # Reorder and drop extra columns
    X_new = X_new[X.columns]
        
    X_new.fillna(method='ffill', inplace=True)
    
    # Get predicctions
    if not X_new.empty:
        y_pred = final.predict(X_new)
        X_new.loc[:, "yhat"] = y_pred
    else:
        X_new["yhat"] = []

    # dataframe con predicciones
    # X_new['Cosecha'] = cosechas.tolist()
    # Handle length mismatch safely
    X_new['Cosecha'] = datos_n.loc[mask_future, 'Cosecha'].values
    
    
    X_new.rename(columns = {'Crop '+cultivo:'y'}, inplace = True)
    
    # dataframe lasso completo, historia y predicciones
    lasso = pd.concat([datos2_full, X_new])
    lasso['Crop'] = 'Selling'
    lasso['Fuente'] = 'Lasso'
    lasso['Producto'] = cultivo
    return lasso
 
###Funciones nueva version API
##############################
    
#fecha de inicio de scraping, un mes atrás del actual
#texto en formato yyyy-mm-dd
def inicio():
    return (datetime.datetime.now()-relativedelta(months=1)+MonthEnd(0)).strftime('%Y-%m-%d')

#la base de crea se procesa 3 meses atras por desfasajes en la actualizacion
def inicio_crea():
    return (datetime.datetime.now()-relativedelta(months=3)+MonthEnd(0)).strftime('%Y-%m-%d')


#ultima fecha de la variable en la base
#texto en formato yyyy-mm-dd
def ultima(variable,fuente):
    df = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
    
    #calculo de la mayor ultima fecha de historico para hacer scraping en adelante
    fecha = df[df.variable == variable]['fecha'].max()
    fecha = pd.to_datetime(fecha,format= '%Y-%m-%d')
    return fecha.strftime('%Y-%m-%d')

#lectura de scraping CREA externos
def crea_externos(variable):
    base_crea = pd.read_csv(dir_data()+'crea_externos.csv',sep=';')
    base_crea = base_crea[base_crea['variable']==variable]
    
    #datos desde hace tres meses, para cubrir desfasaje sin actualizacion de la base
    desde = inicio_crea()
    base_crea = base_crea.query('(valor != "s/c") and (fecha>="'+desde[0:7]+'")')
            
    base_crea = base_crea.astype({'valor':'float'})
    #fechas se pasan a ultimo día del mes
    base_crea['fecha'] = pd.to_datetime(base_crea['fecha'], format="%Y-%m-%d") + MonthEnd(0)
    #conversion de fecha string
    base_crea['fecha'] = base_crea['fecha'].dt.strftime('%Y-%m-%d')

    return base_crea


###ELIMINAR cuando este reemplazada por las dos de lectura de los csv de scraping
def crea(serie,nombre,completo = False):
    crea_url = 'https://couchdb3.redcrea.org.ar/app_precios/_design/consultas/_view/preciosu'
    #Datos de CREA: Dolar, U$S MEP, inflacion IPC empalme
    data = requests.get(url=crea_url).json()
    datos = pd.DataFrame(data['rows'])
    #filtro de series a utilizar
    precios = datos[datos.id == serie]
    precios.reset_index(inplace = True)
    #preparacion del dataframe respuesta
    base_crea = pd.DataFrame(columns = ['fecha','variable','valor'])
    for index, row in precios.iterrows():
        producto = row['key']
        prod = precios['value'].values[index]
        d1 = {k:v for e in prod[0] for (k,v) in e.items()}
        df = pd.DataFrame(list(d1.items()), columns = ['fecha','valor'])
        df['variable'] = producto
        base_crea = pd.concat([base_crea,df])
    
    #datos desde hace tres meses, para cubrir desfasaje sin actualizacion de la base
    if not completo:
        desde = inicio_crea()
        base_crea = base_crea.query('(valor != "s/c") and (fecha>="'+desde[0:7]+'")', engine='python')
    else:
        base_crea = base_crea.query('(valor != "s/c")', engine='python')
        
            
    base_crea = base_crea.astype({'valor':'float'})
    #fechas se pasan a ultimo día del mes
    base_crea['fecha'] = pd.to_datetime(base_crea['fecha'], format="%Y-%m-%d") + MonthEnd(0)
    #conversion de fecha string
    base_crea['fecha'] = base_crea['fecha'].dt.strftime('%Y-%m-%d')
    #renombrado de variables
    base_crea['variable'] = nombre    
    return base_crea


def auxiliares():
    df_magyp_hist = pd.read_csv(dir_data()+'magyp.csv', sep=';')
    
    #corte por mes completo
    #conversion a fecha
    df_magyp_hist['fecha'] = pd.to_datetime(df_magyp_hist['fecha'])

    #esta hecho en stage
    #ultimo mes completo
    #last_complete_month = df_magyp_hist['fecha'].max().replace(day=1) - pd.DateOffset(days=1)

    #quedan solo las del ultimo mes
    #df_filtered = df_magyp_hist[df_magyp_hist['fecha'] <= last_complete_month].copy()
    
    #df_filtered['fecha'] = df_filtered['fecha'].dt.strftime('%Y-%m-%d')
    #df_magyp_hist = df_filtered.copy()
    
    df_magyp_hist.rename(columns = {'fecha':'Fecha','cultivo':'Producto','cosecha':'Campaña','valor':'Compras a Precio'}, inplace = True)
    df_magyp_hist.drop(columns = 'variable', inplace = True)
    
    #formateo campaña a xx-xx
    df_magyp_hist["Campaña"] = df_magyp_hist["Campaña"].astype(str)
    df_magyp_hist['anterior'] = df_magyp_hist['Campaña'].astype(int) - 1
    df_magyp_hist["anterior"] = df_magyp_hist["anterior"].astype(str)
    df_magyp_hist['Campaña'] = df_magyp_hist['anterior'].astype(str).str[-2:]+'-'+df_magyp_hist['Campaña'].str[-2:]
    df_magyp_hist.drop(columns = 'anterior', inplace = True)
        
    minag = df_magyp_hist.copy()
    # Arreglar nombres columnas
    minag = minag.rename(columns = {
            "Compras a Precio": "Cantidad",
            "Campaña": "Cosecha"
    })
    
    # Arreglar campañas XX/XX to XX-XX y pasar productos a mayuscula
    minag = minag.assign(
            #Cosecha = minag['Cosecha'].str.replace("/", "-"),
            Producto = minag['Producto'].str.upper()
    )
    
    # Reemplazar Nan Cantidad
    minag['Cantidad'] = np.where(minag['Cantidad'].isna(), 0, minag['Cantidad'])
    minag['Cantidad'] = minag['Cantidad'].astype(float)

    # Codigo para corregir colas de campañas.. new crop, previous crop.
    # 0. Crear DF con fecha corte new crop por producto/campaña
    crop_seasons = minag[["Producto", "Cosecha"]].drop_duplicates()
    newcrop = pd.DataFrame({
            "Producto": ["TRIGO", "SOJA", 'MAIZ', 'GIRASOL', 'CEBADA'],
            "mes0" : ["11-01", "03-01", "03-01", "02-01", "11-01"]
    })
    new_crop = pd.merge(crop_seasons, newcrop, on = "Producto", how = "inner")
    new_crop["Cosecha"] = new_crop["Cosecha"].astype(str)
    
    # 1. Reconstruir año de cosecha del cultivo
    milenio = pd.to_numeric(new_crop["Cosecha"].str[-2:])
    
    #new_crop["anio"] = np.where(milenio > 90, 1900, 2000) + milenio
    new_crop["anio"] = 2000 + milenio
    new_crop['anio'] = new_crop['anio'] + np.where(new_crop["Producto"].isin(['TRIGO','CEBADA']), -1, 0)
    
    # 2. Reconstruir fecha inicio newcrop (01/mes0/año_cosecha)
    new_crop["newcrop"] = new_crop["anio"].astype("str") + "-" + new_crop["mes0"]
    new_crop["newcrop"] = pd.to_datetime(new_crop['newcrop'], errors = "coerce")
    
    # 3. Calcular fecha inicio campaña comercial (-12 meses de fecha newcrop)
    new_crop['ini'] = new_crop['newcrop'].dt.date + relativedelta(years = -1)
    
    # 4. Calcular fecha fin campaña comercial (+12 meses de fecha newcrop) 
    new_crop["fin"] = new_crop['newcrop'].dt.date + relativedelta(years = 1, days = -1)
    
    # to date
    cols = ['ini', 'fin']
    new_crop[cols] = new_crop[cols].apply(pd.to_datetime, errors = "coerce")
    
    # asignar fechas de corte, etc a minag
    tmp = minag.copy()
    tmp = pd.merge(tmp, new_crop, on = ["Producto", "Cosecha"], how = "left")
    tmp['Fecha'] = pd.to_datetime(tmp['Fecha'], format='%Y-%m-%d')
    
    tmp['Cosecha2'] = tmp.apply(lambda x: fix_cosecha(
            x['Fecha'], x['Cosecha'], x['ini'], x['fin'], x['newcrop']
    ), axis = 1)
    
    tmp['Cosecha2'] = pd.Categorical(tmp['Cosecha2'], ordered =True)
    
    # Aplicar cambios
    minag = tmp.copy()
    
    minag_mensual_cosecha = minag.set_index(["Fecha"])
    minag_mensual_cosecha = minag_mensual_cosecha.groupby(['Producto','Cosecha2'])['Cantidad'].resample("M").sum()
    minag_mensual_cosecha = pd.DataFrame(minag_mensual_cosecha)
    minag_mensual_cosecha.reset_index(inplace = True)
    
    tmp = minag_mensual_cosecha.copy()
    
    # Reemplazar registros negativos con NaN
    tmp['Cantidad'] = np.where(minag_mensual_cosecha['Cantidad'] < 0, np.nan, tmp['Cantidad'])
    
    # Interpolar
    tmp['Cantidad'] = tmp['Cantidad'].interpolate()
    
    minag_mensual_cosecha = tmp.copy()
    
    tmp = minag_mensual_cosecha.copy()
    
    # Agregar fecha new crop
    tmp = pd.merge(tmp, new_crop, left_on = ["Producto", "Cosecha2"], right_on = ["Producto", "Cosecha"], how = "left")
    tmp['Cosecha2'] = pd.Categorical(tmp['Cosecha2'], ordered = True)
    
    # Extraer diferencia mes del año respecto al centro
    tmp.sort_index(inplace = True)
    
    # Diferencia en meses mes respecto de centro
    tmp["delta"] = tmp["Fecha"] - tmp["newcrop"] - datetime.timedelta(days = 1)
    tmp["meses"] = tmp["delta"]/np.timedelta64(1, "M")   # revisar
    
    # Volumenes máximos por campaña
    totales = tmp.groupby(['Producto', 'Cosecha2'])['Cantidad'].sum()
    tmp = pd.merge(tmp, totales, on = ["Cosecha2", 'Producto'], how = "left", suffixes = (None, "_total"))
    
    # Volumenes relativos
    tmp["Cant_prop"] = tmp["Cantidad"]/tmp["Cantidad_total"]
    
    # Volumenes acumulados
    tmp["Cant_acum"] = tmp.groupby(['Cosecha2', 'Producto'])['Cantidad'].cumsum()
    tmp["Cant_prop_acum"] = tmp.groupby(['Cosecha2', 'Producto'])['Cant_prop'].cumsum()
    
    # Agregar columna T/F para futuro/disponible
    tmp = tmp.rename(columns = {"newcrop": "fecha_newcrop"})
    tmp["crop"] = "oldcrop"
    tmp.loc[tmp["Fecha"] < tmp["fecha_newcrop"], "crop"] = "newcrop"
    
    # Final
    minag_mensual_cosecha = tmp.copy()
    
    tmp = minag_mensual_cosecha.copy()
    
    # Agregar columna T/F para futuro/disponible
    tmp = tmp.rename(columns = {"newcrop": "fecha_newcrop"})
    tmp["crop"] = "oldcrop"
    tmp.loc[tmp["Fecha"] < tmp["fecha_newcrop"], "crop"] = "newcrop"

    # Volumenes máximos newcrop/oldcrop por Cosecha
    totales2 = tmp.groupby(['Producto', 'Cosecha2', 'crop'])['Cantidad'].sum()
    tmp = pd.merge(tmp, totales2, on = ["Cosecha2", 'Producto', 'crop'], how = "left", suffixes = (None, "_total2"))
    
    # Volumenes relativos
    tmp["Cant_prop2"] = tmp["Cantidad"]/tmp["Cantidad_total2"]
    
    # Agregar por fecha de concertacion/producto
    tmp = tmp.groupby(["Producto", "Fecha", "crop"]).aggregate("sum")
    tmp = tmp.reset_index()

    return tmp



def actualiza_regresores_cultivos(df,fuente):
    #si no existe el archivo
    try:
        #no se usa la ruta de prod porque modifica
        hist_cultivos = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
        total = pd.concat([hist_cultivos,df])
    except:
        total = df
        
    total.drop_duplicates(subset=['fecha','variable','cultivo','cosecha'], inplace = True, keep='last')
    total.to_csv(dir_data()+fuente+'.csv', sep=';', index=False)  


def actualiza_regresores_externos(df,fuente):
    #si no existe el archivo
    try:
        #no se usa la ruta de prod porque modifica
        hist = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
        total = pd.concat([hist,df])
    except:
        total = df
    
    total.drop_duplicates(subset=['fecha','variable'], inplace = True, keep='last')
    total.to_csv(dir_data()+fuente+'.csv', sep=';', index=False)


def actualiza_stage_externos(df,version):
    #no se usa la ruta de prod porque modifica
    hist = pd.read_csv(dir_data()+'regresores_externos.csv', sep=';')
    total = pd.concat([hist,df])    
    total.drop_duplicates(subset=['fecha','variable'], inplace = True, keep='last')
    total.to_csv(dir_data()+fuente+'.csv', sep=';', index=False)


def df_api(regresores,fuente):
    #api = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
    api = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
    #return api.query('variable in @regresores')
    return api[api['variable'].isin(regresores)]

def df_api_externos(regresores,fuente):
    #api = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
    api = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
    #return api.query('variable in @regresores')
    return api[api['variable'].isin(regresores)]

           
#devuelve el dataframe de REM BCRA preparado segun filtro
def valores_rem(filtro):
    rem_api = rem()
    df = rem_api.query(filtro, engine='python').copy()
    df.drop(columns=['Fecha','Variable','Referencia','Mediana'], inplace = True)
    df['Periodo'] = df['Periodo'].astype(str).str[:10]
    df.rename(columns={'Periodo':'fecha','Promedio':'valor'}, inplace = True)  
    df['fecha'] = pd.to_datetime(df['fecha'], format="%Y-%m-%d") + MonthEnd(0)
    df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")
    df.drop_duplicates(subset=['fecha'], inplace = True, keep='last')
    return df

#fecha de ultima actualizacion del csv de rem
def fecha_rem_csv():
    try:
        t = os.path.getmtime(dir_data()+'bcra-rem.csv')        
        return datetime.datetime.fromtimestamp(t)
    except:
        return datetime.datetime.today() - datetime.timedelta(days=1)

#REM completo
def rem():
    df = pd.read_csv(dir_data()+'bcra-rem.csv',sep=';')
    return df
        
def brecha():
    externos = pd.read_csv(dir_data()+'regresores_externos_temp.csv', sep=';')
    desde = inicio()
    mep = externos[(externos['variable'] == 'U$S MEP') & (externos['fecha']>=desde)].copy()
    mep['valor'] = mep['valor'].astype(float)

    dolar = externos[(externos['variable'] == '$/U$S') & (externos['fecha']>=desde)].copy()
    dolar['valor'] = dolar['valor'].astype(float)

    #calculo de brecha
    brecha = dolar.merge(mep[['fecha','valor']],how = 'left', on = 'fecha')
    brecha['valor'] = (brecha['valor_y']-brecha['valor_x'])/brecha['valor_x']
    brecha.drop(columns=['valor_x','valor_y'],inplace = True)
    brecha['variable']='BRECHA'

    #brecha futura
    #no hay futuro en MEP, proyectamos la ultima brecha disponible
    brecha.fillna(method='ffill',inplace=True)
    
    if len(brecha)>0:
        actualiza_regresores_externos(dolar,'regresores_externos_temp')


def dolar_real():   
    ext = pd.read_csv(dir_data()+'regresores_externos_temp.csv', sep=';')

    dolar = ext[ext['variable'] == '$/U$S'].copy()
    dolar['valor'] = dolar['valor'].astype(float)

    ipc = ext[ext['variable'] == 'IPC'].copy()
    ipc['valor'] = ipc['valor'].astype(float)

    base_2005 = float(ipc.iloc[0]['valor'])

    dolar_real = dolar.merge(ipc[['fecha','valor']],how='left',on='fecha')
    dolar_real['valor_x'] = dolar_real['valor_x']*base_2005/dolar_real['valor_y']
    dolar_real['variable'] = 'DOLAR_REAL'
    dolar_real.drop(columns = 'valor_y', inplace = True)
    dolar_real.rename(columns = {'valor_x':'valor'},inplace = True)

    if len(dolar_real)>0:
        actualiza_regresores_externos(dolar_real,'regresores_externos_temp')
    

#devuelve el mes de orden dentro de la campaña para una fecha dada
#por ejemplo para soja marzo es el mes 1
#la definicion de los meses de cada campaña esta en el dic meses_campana
def mes_oc(cultivo,fecha):
    return meses_campana[cultivo].index(fecha.month)+1       

#genera dataframe para salida de la api
def output_api(forecast, df, ajuste_cosecha, cultivo, lasso, minag_mensual, continuos, reg_holidays, regresores, seasonality_mode):
    ####OUTPUT CONSOLIDADO################
    #output prophet
    output = forecast.copy()
    output['y'] = df['y']
    
    output['Mes OC'] = output.apply(lambda x: mes_oc(cultivo.upper(),x.ds), axis = 1) 
    
    #output['Cosecha'] = (output['ds'] - pd.DateOffset(months=1)).dt.year
    output['Cosecha'] = output.apply(lambda x: cosecha(x.ds,ajuste_cosecha),axis = 1)
    
    output['Error relativo absoluto'] = np.abs(output['yhat']/output['y']-1)
    output['Crop'] = 'Old Crop'
    output['Fuente'] = 'Prophet'
    output['Producto'] = cultivo
    
    ###CALCULOS NEW CROP###################
    newcrop = lasso[['yhat','Cosecha','Producto']]
    #y = crop viterra, yhat = estimacion lasso
    
    #yhat prophet acumulado por campaña
    yhat_acu = output.groupby('Cosecha')['yhat'].sum()
    yhat_acu = yhat_acu.to_frame()
    yhat_acu.reset_index(inplace=True)
    
    newcrop = newcrop.merge(yhat_acu, how='left', left_on = 'Cosecha', right_on = 'Cosecha')
    newcrop['yhat'] = newcrop['yhat_x']-newcrop['yhat_y']
    
    ## Nuevo new crop y
    
    tmp = minag_mensual[minag_mensual['variable'] == "NEW_CROP_"+cultivo.upper()].copy()
    tmp['valor'] = pd.to_numeric(tmp['valor'],errors='coerce')
    newcrop_y = tmp[tmp['variable'] == "NEW_CROP_"+cultivo.upper()].groupby(["cosecha"])['valor'].sum().copy()
    newcrop_y = newcrop_y.to_frame(name = 'y')
    newcrop_y.reset_index(inplace = True)
    newcrop_y.rename(columns = {'cosecha':'Cosecha'}, inplace = True)
    
    
    #preparacion final
    newcrop = newcrop.merge(newcrop_y,how = 'left', on='Cosecha')
    newcrop.drop(columns=['yhat_x','yhat_y'], inplace = True)
    
    newcrop['Producto'] = cultivo
    newcrop['Crop'] = 'New Crop'
    newcrop['Fuente'] = 'Lasso - Prophet'
    newcrop['Mes OC'] = 0
    
    #concatenado
    output = pd.concat([output,newcrop])
    
    #calculo porcentajes
    output = output.astype({'Cosecha':'int'})
    total = output.groupby('Cosecha')['yhat'].transform('sum')
    output['% Selling yhat'] = output['yhat'].div(total)
    total = output.groupby('Cosecha')['y'].transform('sum')
    output['% Selling y'] = output['y'].div(total)
    
    #Concatenado output lasso
    #columnas coincidentes
    pro = list(output.columns)
    las = list(lasso.columns)
    columnas = list(set(pro) & set(las))
    
    #concatenado
    #lasso = lasso.astype({'Cosecha':'int'})
    output = pd.concat([output,lasso[columnas]])
    output['ds'] = output['ds'].dt.strftime('%Y-%m-%d')
    
    #version del modelo
    #nombre del escenario para registrar la corrida
    escenario = pd.read_excel(get_holidays_file(), sheet_name='Escenario', engine='openpyxl')['Escenario'].iloc[0]
    #output['version'] = pd.to_datetime('now',utc=True).tz_convert('America/Buenos_Aires').replace(microsecond=0).strftime('%Y-%m-%d %H:%M')+' - '+cultivo+': '+escenario
    cluster = [s for s in regresores if '_CL' in s]
    if cluster:
        output['version'] = calcula_version()+'- '+cluster[0][-3:]+' - '+cultivo+': '+escenario
    else:
        output['version'] = calcula_version()+'- Base - '+cultivo+': '+escenario
    
    
    #limpieza de columnas
    lo = list(output.filter(regex='_lower'))
    lo.remove('yhat_lower')
    up = list(output.filter(regex='_upper'))
    up.remove('yhat_upper')
    output = output[output.columns.drop(lo)]
    output = output[output.columns.drop(up)]
    
    #conversion a registros
    tabla = output.melt(id_vars=["version","Producto","ds","Mes OC","Cosecha","Crop","Fuente"],var_name = "variable",value_name = "valor")
    #eliminacion sin valores
    tabla = tabla[tabla['valor'].notna()]
    
    ### Agregado de columna con valor de regresor
    #regresores continuos
    tabla_regresores = continuos.melt(id_vars = ["FECHA"], var_name = "variable", value_name = "regresor")
    tabla_regresores.rename(columns={'FECHA':'ds'},inplace=True)
    tabla_regresores['ds'] = tabla_regresores['ds'].dt.strftime('%Y-%m-%d')
    tabla_regresores['Clasificacion'] = 'R. Cuantitativo'    
    tabla = tabla.merge(tabla_regresores,how='left',on=['ds','variable'])
    
    #holidays
    tabla['regresor'] = np.where(((tabla['variable'].isin(reg_holidays)) & (tabla['valor'] != 0)),1,tabla['regresor'])
    tabla['Clasificacion'] = np.where(((tabla['variable'].isin(reg_holidays))),'R. Cualitativo',tabla['Clasificacion'])
    
    #sequia
    #tabla['regresor'] = np.where(((tabla['variable'].isin([k for k in regresores['Todos'] if 'sequia_' in k])) & (tabla['valor'] != 0)),1,tabla['regresor'])
    #tabla['Clasificacion'] = np.where(((tabla['variable'].isin([k for k in regresores['Todos'] if 'sequia_' in k]))),'R. Cualitativo',tabla['Clasificacion'])
    
    tabla['regresor'] = np.where(((tabla['variable'].isin([k for k in regresores if 'sequia_' in k])) & (tabla['valor'] != 0)),1,tabla['regresor'])
    tabla['Clasificacion'] = np.where(((tabla['variable'].isin([k for k in regresores if 'sequia_' in k]))),'R. Cualitativo',tabla['Clasificacion'])
    
    #cantidad_total
    df['ds'] = df['ds'].dt.strftime('%Y-%m-%d')
    tabla = tabla.merge(df[['ds','Cantidad_total']],how='left',on = 'ds')
    tabla['regresor'] = np.where(((tabla['variable'].isin(['Cantidad_total'])) & (tabla['valor'] != 0)),tabla['Cantidad_total'],tabla['regresor'])
    tabla['Clasificacion'] = np.where(((tabla['variable'].isin(['Cantidad_total']))),'R. Cuantitativo',tabla['Clasificacion'])
    tabla.drop(columns = 'Cantidad_total',inplace = True)
    
    #Crop_total
    tabla = tabla.merge(df[['ds','Crop_total']],how='left',on = 'ds')
    tabla['regresor'] = np.where(((tabla['variable'].isin(['Crop_total'])) & (tabla['valor'] != 0)),tabla['Crop_total'],tabla['regresor'])
    tabla['Clasificacion'] = np.where(((tabla['variable'].isin(['Crop_total']))),'R. Cuantitativo',tabla['Clasificacion'])
    tabla.drop(columns = 'Crop_total',inplace = True)
    
    if cultivo.upper() == 'MAIZ':
        #solo maiz, estacionalidad adicional temprano/tardio
        tabla['regresor'] = np.where(((tabla['variable'].isin(['maiz_temprano','maiz_tardio'])) & (tabla['valor'] != 0)),1,tabla['regresor'])
        tabla['Clasificacion'] = np.where(((tabla['variable'].isin(['maiz_temprano','maiz_tardio']))),'R. Cualitativo',tabla['Clasificacion'])
    
    #otras clasificaciones
    lista_no = ['holidays','additive_terms','extra_regressors_multiplicative','multiplicative_terms']
    tabla['Clasificacion'] = np.where(((tabla['variable'].isin(lista_no))),'No',tabla['Clasificacion'])
    
    lista_resultados = ['Error relativo absoluto','% Selling y','% Selling yhat','trend','y','yhat','yhat_lower','yhat_upper']
    tabla['Clasificacion'] = np.where(((tabla['variable'].isin(lista_resultados))),'Resultado',tabla['Clasificacion'])
    
    #totales para el tablero BI
    #% selling y / yhat acumulados
    df = tabla[tabla['variable'] == '% Selling yhat'].copy()
    df.sort_values(by=['Cosecha','Mes OC'], axis = 0, inplace=True)
    df['valor'] = df[['Cosecha', 'valor']].groupby('Cosecha').cumsum()
    df['variable'] = '% Selling yhat acumulado'
    tabla = pd.concat([tabla,df])
    
    df = tabla[tabla['variable'] == '% Selling y'].copy()
    df.sort_values(by=['Cosecha','Mes OC'], axis = 0, inplace=True)
    df['valor'] = df[['Cosecha', 'valor']].groupby('Cosecha').cumsum()
    df['variable'] = '% Selling y acumulado'
    tabla = pd.concat([tabla,df])
    
    max_cosecha = tabla.loc[(tabla['variable'] == '% Selling y')]['Cosecha'].max()
    #% selling y se elimina para la campaña pronosticada
    tabla.loc[(tabla['variable'] == '% Selling y') & (tabla['Cosecha'] == max_cosecha),'valor'] = np.nan
    
    #% selling y se elimina para la campaña pronosticada
    tabla.loc[(tabla['variable'] == '% Selling y acumulado') & (tabla['Cosecha'] == max_cosecha),'valor'] = np.nan
   
       
    #ajuste yhat negativos
    y_minimos = output[['ds','y']].groupby(output['ds'].str[5:7])['y'].min()
    y_minimos=y_minimos.to_frame(name = 'minimo')
    y_minimos.reset_index(inplace = True)
    
    tabla['mes'] = tabla['ds'].str[5:7]
    tabla = tabla.merge(y_minimos,left_on='mes', right_on = 'ds',how='left')
    tabla.loc[(tabla['variable'] == 'yhat') & (tabla['Fuente'] == 'Prophet') & (tabla['valor'] <0),'valor'] = tabla['minimo']
    tabla.drop(columns=['mes','ds_y','minimo'], inplace = True)
    tabla.rename(columns = {'ds_x':'ds'}, inplace = True)

    #transformacion aditivo->multiplicativo
    if seasonality_mode == 'additive':
        #si la calibración es aditiva se convierten algunos valores a su relación a trend, que es la forma del modelo multiplicativo
        #dataframe de trend
        trend = tabla[tabla['variable'] == 'trend'][['ds','valor']]
        trend.rename(columns = {'valor':'trend'}, inplace = True)
        #anexado de trend mensual al resto de los registros
        tabla = pd.merge(tabla,trend, how = 'left', on='ds')
    
        #conversion por clasificación
        clasificaciones = ['R. Cualitativo','R. Cuantitativo']
        tabla.loc[tabla['Clasificacion'].isin(clasificaciones), 'valor'] /= tabla['trend']
    
        #conversion por variable
        variables = ['additive_terms','extra_regressors_additive','holidays','yearly']
        tabla.loc[tabla['variable'].isin(variables), 'valor'] /= tabla['trend']
    
        #borrado columna trend
        tabla.drop(columns = 'trend', inplace = True)
    
    return tabla


#######################################################
#funciones para lectura de archivo excel de calibracion
#######################################################

def regresores_continuos(cultivo):
    df = pd.read_excel(calibracion, sheet_name='Continuos', usecols='A:K').query(cultivo+' == 1')
    return list(df[df[cultivo] == 1]['Regresor'])

def regresores_holidays(cultivo):
    df = pd.read_excel(calibracion, sheet_name='Holidays', usecols='A:F')
    return list(df[df[cultivo] == 1]['Regresor'])

def regresores_hiperparametros(cultivo):
    df = pd.read_excel(calibracion, sheet_name='Continuos', usecols='A:K').query(cultivo+' == 1')
    prior = df[['Regresor',cultivo,cultivo+' Esc']].copy()
    prior.dropna(subset = [cultivo+' Esc'],inplace = True)
    return pd.Series(prior[cultivo+' Esc'].values,index=prior['Regresor']).to_dict()

def regresores_holidays_cat_ext(cultivo):
    df = pd.read_excel(calibracion, sheet_name='Holidays cat', usecols='A:F')
    df[cultivo] = df[cultivo].fillna(0)

    holi_cat_ext = df[df[cultivo] == 1]['Regresor']
    #separa por el ultimo espacio en columnas
    holi_cat_ext = holi_cat_ext.str.rpartition(' ')

    #elimina columna separador
    holi_cat_ext.drop(columns= 1, inplace= True)
    #agrupa las filas de la misma variable
    holi_cat_ext = holi_cat_ext.groupby(0)[2].apply(list).reset_index(name='valor')

    #convierte a dict final
    return holi_cat_ext.set_index(0)['valor'].to_dict()

def regresores_holidays_cat_cult(cultivo):
    df = pd.read_excel(calibracion, sheet_name='Holidays cat', usecols='A:F')    
    holi_cat_cult = df[(df[cultivo] == 1) & (df['Regresor'].str.contains('PRECIO'))]['Regresor']
    if len(holi_cat_cult)>0:
        #separa por el ultimo espacio en columnas
        holi_cat_cult = holi_cat_cult.str.rpartition(' ')

        #elimina columna separador
        holi_cat_cult.drop(columns= 1, inplace= True)
        #agrupa las filas de la misma variable
        holi_cat_cult = holi_cat_cult.groupby(0)[2].apply(list).reset_index(name='valor')
    
        #convierte a dict final
        return holi_cat_cult.set_index(0)['valor'].to_dict()
    else:
        return False



#########################################
#funciones nueva api unificada cultivos##
#########################################

def cosecha_ajuste(cultivo):
    ajuste = {'Soja': {1:-1,2:-1,3:-1,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0},
                'Maiz': {1:-1,2:-1,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0},
                'Girasol': {1:-1,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0},
                'Trigo': {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1},
                'Cebada': {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1}} 
    return ajuste[cultivo]



def meses_futuro(cultivo):
    fut_meses = {'Soja': {1:['MAY',5],2:['MAY',5],3:['MAY',5],4:['MAY',5],5:['NOV',11],6:['NOV',11],7:['NOV',11],8:['NOV',11],9:['NOV',11]
            ,10:['NOV',11],11:['ENE',1],12:['ENE',1]},
            'Maiz': {1:['ABR',4],2:['ABR',4],3:['ABR',4],4:['JUL',7],5:['JUL',7],6:['JUL',7],7:['DIC',12],8:['DIC',12],9:['DIC',12]
            ,10:['DIC',12],11:['DIC',12],12:['ABR',4]},
            'Trigo': {1:['MAR',3],2:['MAR',3],3:['JUL',7],4:['JUL',7],5:['JUL',7],6:['JUL',7],7:['ENE',1],8:['ENE',1],9:['ENE',1]
            ,10:['ENE',1],11:['ENE',1],12:['ENE',1]}}
    return fut_meses[cultivo]


#######################################
#funciones ajustes calculo cant_prop_2#
#######################################
def promedios_cant_prop_2(historia,cultivo,fechas, ajuste):
    df = fechas.copy()
    df['cultivo'] = cultivo.upper()
    df['variable'] = 'CANT_PROP_2_'+cultivo.upper()
    df['cosecha'] = df.apply(lambda x: cosecha(x.FECHA,ajuste),axis = 1)
    df['FECHA'] = pd.to_datetime(df['FECHA'],format = '%Y-%m-%d')
    df.rename(columns={'FECHA':'fecha'}, inplace = True)
    df['valor'] = np.nan

    if len(fechas)>12:
        corte = 24
    else:
        corte = 12
    todo = pd.concat([historia[historia['variable'] == 'CANT_PROP_2_'+cultivo.upper()],df])
    hist = todo.iloc[:-corte]
    proy = todo.iloc[-corte:]

    proy = proy.copy()
    proy['valor'] = proy.apply(lambda x: hist[hist['fecha'].dt.month == x.fecha.month]['valor'].mean(),axis = 1)
    proy['fecha'] = proy['fecha'].dt.strftime("%Y-%m-%d")

    return proy


#auxiliar de scraping_cultivos
def precio_futuro(tick,dfi):
    fecha = datetime.date.today()-relativedelta(days=1)
    busca = dfi[dfi.apply(lambda row: row.astype(str).str.contains(tick, case=False).any(), axis=1)]
    if len(busca)>0:
        for n in range(1,8):
            fut = pyRofex.get_trade_history(ticker=tick,start_date=fecha.strftime('%Y-%m-%d'),end_date=fecha.strftime('%Y-%m-%d'))
            if len(fut['trades'])>0:
                break
            fecha = fecha-relativedelta(days=1)
        if len(fut['trades'])>0:
            return fut['trades'][-1]['price']
        else:
            return np.nan
    else:
        return np.nan

#auxiliar de stage old_crop()
def cantidad_total():
    tmp = auxiliares()
    # regresor cant_total_2
    cant_total = tmp[['Producto','Fecha','anio','Cantidad','crop']].query('crop == "oldcrop"', engine='python').copy()
    
    cant_total.rename(columns =  {'Fecha':'fecha','Producto':'cultivo','anio':'cosecha','Cantidad':'valor'}, inplace = True)
    cant_total.drop(columns = 'crop', inplace = True)
    cant_total['fecha'] = cant_total['fecha'].dt.strftime("%Y-%m-%d")
    
    cant_total.loc[cant_total['cultivo'] == 'SOJA', 'variable'] = 'CANT_SOJA_2 (y)'
    cant_total.loc[cant_total['cultivo'] == 'GIRASOL', 'variable'] = 'CANT_GIRASOL_2 (y)'
    cant_total.loc[cant_total['cultivo'] == 'MAIZ', 'variable'] = 'CANT_MAIZ_2 (y)'
    cant_total.loc[cant_total['cultivo'] == 'TRIGO', 'variable'] = 'CANT_TRIGO_2 (y)'

    if len(cant_total)>0:
        actualiza_regresores_cultivos(cant_total,'regresores_cultivos_temp')


#auxiliar stage cultivos calcula categoricos
def calcula_cat(variable,fuente):
    #hist = pd.read_csv(dir_data()+fuente+'.csv', sep=';')
    hist = pd.read_csv(dir_data()+fuente+'.csv', sep=';')

    df = hist[hist['variable'] == variable].copy()

    df['valor'] = pd.to_numeric(df['valor'], errors='coerce')
    #cosecha segun fecha
    df['COSECHA'] = get_season(df['fecha'])
    
    #calculo de cuartiles para hist + nuevos
    p33, p66 = get_quartiles(df['valor'], df['COSECHA'], last_season = None)
    
    #calculo nuevos usando cuartiles de toda la serie
    cat = df.copy()
    cat['Cat'] = cat['valor'].apply(lambda x: get_cats(x, p33, p66))
    
    #ajustes del dataframe final
    cat.drop(columns=['valor','COSECHA'],inplace = True)
    cat.rename(columns={'Cat':'valor'},inplace = True)
    cat['variable'] = variable+'_Cat'   
    return cat

#versionado de stage formato fecha/nnn, ej 2024-04-03/001
#parametro max la maxima version actual 
def version_stage(max):
    orden = max.split('/')
    if len(orden) == 1:
        orden = '001'
    else:
        string_num = orden[1]
        num = int(string_num)
        num += 1
        orden = str(num).zfill(len(string_num))       
    fecha = pd.to_datetime('now',utc=True).tz_convert('America/Buenos_Aires').replace(microsecond=0).strftime('%Y-%m-%d')
    return fecha+'/'+orden


#prepara el archivo stage con los datos de la ultima version
def inicia_stage_externos():    
    #lectura del stage previo
    df = pd.read_csv(dir_data()+'regresores_externos_temp.csv', sep = ';')
    #backup, solo uno
    df.to_csv(dir_data()+'regresores_externos_bak.csv', sep = ';', index=False)
    

    #agrego novedades scraping
    crea = pd.read_csv(dir_data()+'crea_externos.csv',sep = ';')

    df = pd.concat([df,crea])
    df.drop_duplicates(keep = 'last', inplace = True)
    
    df.to_csv(dir_data()+'regresores_externos_temp.csv', sep = ';', index = False) 

def finaliza_stage_externos():
    #ya no se anexa a historico. Se guarda uno solo con version    
    #anexa el stage calculado al archivo historico marcandole version con la fecha actual
    hist = pd.read_csv(dir_data()+'regresores_externos.csv', sep = ';')
    max = hist.version.max()
    df = pd.read_csv(dir_data()+'regresores_externos_temp.csv', sep = ';')
    df.insert(0, 'version', version_stage(max))
    #df = pd.concat([hist,df])
    #no se cambia para no alterar prod                   
    df.to_csv(dir_data()+'regresores_externos.csv', sep=';', index=False)

    
def inicia_stage_cultivos():
    #lectura del stage previo
    df = pd.read_csv(dir_data()+'regresores_cultivos_temp.csv', sep = ';')  
    #backup, solo uno
    df.to_csv(dir_data()+'regresores_cultivos_bak.csv', sep = ';', index=False)
    
    #agrego novedades scraping
    crea = pd.read_csv(dir_data()+'crea_cultivos.csv',sep = ';')
    magyp = pd.read_csv(dir_data()+'magyp.csv', sep = ';')    
    
    #corte por mes completo
    #conversion a fecha
    magyp['fecha'] = pd.to_datetime(magyp['fecha'])
    
    #ultimo mes completo
    last_complete_month = magyp['fecha'].max().replace(day=1) - pd.DateOffset(days=1)
    
    #quedan solo las del ultimo mes
    df_filtered = magyp[magyp['fecha'] <= last_complete_month].copy()
    
    df_filtered['fecha'] = df_filtered['fecha'].dt.strftime('%Y-%m-%d')
    magyp = df_filtered.copy()
    
    df = pd.concat([df,crea,magyp])
    df.drop_duplicates(keep = 'last', inplace = True)
    
    df.to_csv(dir_data()+'regresores_cultivos_temp.csv', sep = ';', index = False) 
    
        
def finaliza_stage_cultivos():
    #ya no se anexa, guarda uno solo con versin
    hist = pd.read_csv(dir_data()+'regresores_cultivos.csv', sep = ';')
    max = hist.version.max()
    df = pd.read_csv(dir_data()+'regresores_cultivos_temp.csv', sep = ';')
    df.insert(0, 'version', version_stage(max))
    df = df[['version','fecha','cultivo','cosecha','variable','valor']]

    #no se cambia para no alterar prod                   
    df.to_csv(dir_data()+'regresores_cultivos.csv', sep=';', index=False)
    
    
##################################
#Funciones de calculo de clusters#
##################################

def prep_wide(df_stage, producto, variable, na_ini, na_fin, scale = False):
    """
    Función para preparar los datos en formato wide listos para análisis de cluster. Idealmente se llamaria dentro de la función cluster pasándole el producto y variable a preparar.

    Args:
      # df_stage (pd.DataFrame): datos del stage1 con cantidades mensuales 0-12.
      df_stage (pd.DataFrame): datos del stage1 con cantidades mensuales 1-12.
      producto (str): nombre de la columna cultivos.
      variable (str): nombre de la variable respuesta.
      na_ini, na_fin (list): numeros indicando los meses para filtrar si hay datos faltantes.
      scale (bool): para estandarizar la tabla.

    Returns:
      pd.DataFrame: dataframe apaisado con productoagregado por `Producto`, `anio`, `mes OC`.
    """
    
    # df_tmp = sum_mes0(df_stage)   # enfoque viejo
    df_tmp = df_stage.query("crop == 'oldcrop'", engine='python').rename(columns = {"Mes OC": "mes"}) 
    # return(df_tmp)
    
    var_acum = variable + "_acum"

    # Calcular Cant acumulado
    df_tmp = (
      df_tmp.assign(
        new_var = lambda x: x.groupby(['Producto', 'anio'])[variable].cumsum()
      )
      .rename(columns = {"new_var": var_acum})
      .reset_index()
    )
    
    # Pivotar tabla
    df_wide = (
      df_tmp.query("Producto == @producto", engine='python')
      .pivot_table(
          index = ["Producto", "anio"], columns = "mes", values = var_acum, 
          aggfunc = sum
      )
      .reset_index()
    )
    
    # fix names
    df_wide = df_wide.rename(columns = {x: f"mes_{x}" for x in df_wide.columns if not isinstance(x, str)})

    # Rango de años
    min_anio = df_wide["anio"].min()
    max_anio = df_wide["anio"].max()

    # Definir que meses buscar NAs
    nas_ini = " or ".join(f"mes_{x}.isna()" for x in na_ini)
    nas_fin = " or ".join(f"mes_{x}.isna()" for x in na_fin)
    
    # Filtro
    q = f"~ (anio == @min_anio and ({nas_ini})) and ~({nas_fin})"
    df_wide = df_wide.query(q, engine='python')

    # relleno
    if variable == "Cant_prop":
      na_fill = 0
    else:
      na_fill = 1

    df_wide = df_wide.fillna(na_fill)
    
    # Standardize
    if (scale):
      df_wide.iloc[:, 2:15] = df_wide.iloc[:, 2:15].apply(lambda x: (x-x.mean())/ x.std(), axis=0)
    
    return df_wide


def make_cluster(df_stage, variable, n_init = 3, seed = 2023, na_ini = [0, 1, 2, 3], na_fin =[6, 7, 8, 9], scale = False):
    """
    Función obtener clusters para preparar los datos en formato wide listos para análisis de cluster. Idealmente se llamaria dentro de la función cluster pasándole el producto y variable a preparar.

    Args:
        df_stage (pd.DataFrame): datos del stage1 con cantidades mensuales 0-12.
        variable (str): nombre de la variable respuesta.
        n_init (int): número de candidatos iniciales.
        na_ini, na_fin (list): numeros indicando los meses para filtrar si hay datos faltantes, pasa a prep_wide().
        scale (bool): para estandarizar la tabla, pasa a prep_wide().

    Returns:
        res_df (pd.DataFrame): dataframe con la información de clustering (etiquetas, R2, etc).
        prods_anios_df (pd.DataFrame): dataframe con esqueleto para asignar clusters.

    """

    prods = df_stage['Producto'].unique()
    res_df = []
    prods_anios_df = []

    # Iterar para cada producto
    for prod in prods:

        # Obtener tabla wide
        df_wide = prep_wide(
            df_stage = df_stage,
            producto = prod,
            variable = variable,
            na_ini = na_ini,
            na_fin = na_fin
        )
    
        # get prod_anio para asignar clusters
        prods_anios_df.append(df_wide[["Producto", "anio"]])

        # Extract numbers only
        X = df_wide.drop(columns = ["Producto", "anio"])
        # max_ncl = int(0.5*X.shape[0])
        max_ncl = int(X.shape[0])

        ncl_lst = list(range(1, max_ncl+1))
        SSW_lst = []
        cl_lst = []
        
        # Correr varios numeros de clusters   
        for k in ncl_lst:
            
            km = KMeans(n_clusters = k, n_init = n_init, random_state = seed)
            km.fit(X) # sin estandarizar para que tome las variables que mayor variacion tienen.

            # Sort clusters
            idx = np.argsort(km.cluster_centers_.sum(axis=1))
            lut = np.zeros_like(idx)
            lut[idx] = np.arange(k)
            cl_labs = lut[km.labels_]
            cl_lst.append(cl_labs.astype(str))
            # cl_lst.append(km.labels_.astype(str))
          
            SSW = km.inertia_
            SSW_lst.append(SSW)

        
        # Resumen resultados
        R2_lst = [1-x/SSW_lst[0] for x in SSW_lst]
        res = dict(ncl = ncl_lst, R2 = R2_lst, cl_lbs = cl_lst)
        res = pd.DataFrame(res)
     
        df = pd.DataFrame({
            "Producto": prod,
            "ncl": res["ncl"],
            "R2": res["R2"],
            "cl_lbls": res["cl_lbs"].tolist()
        })
    
        res_df.append(df)
    
    res_df = pd.concat(res_df)
    prods_anios_df = pd.concat(prods_anios_df)
    return([res_df, prods_anios_df])
    

def assign_clusters(df_stage, res_cl, ncl, prods_anios, y_var, aggfun = "mean", crop = "oldcrop"):

    """
    Función para extraer las etiquetes de clusters según la cantidad de clusters seleccionados, asignarla a las campañas y obtener curva característica.

    Args:
        df_stage (pd.DataFrame): datos del stage1 con Cant y props.
        res_cl (pd.DataFrame): resultados de clustering.
        ncl (int): solución de cluster seleccionada. Rango 1 a n, tipicamente 3.
        prods_anios (pd.DataFrame): esqueleto combinaciones producto anio para asignar clusters.
        y_var (str): variable a agregar usando los clusters, puede ser otra que la usada para clusterizar.
        aggfun (str): la función a usar para sumarizar.
        crop (str): selector para "newcrop"/"oldcrop" ya que stage tiene ambos.

    Returns:
        pd.DataFrame: dataframe con las series promedio de cada cluster en formato long (fecha; cultivo; cosecha; variable; valor)
    """
    
    # Asignar clusters a cada campaña
    cl_lst = res_cl.query("ncl == @ncl", engine='python')["cl_lbls"]
    cl_labs = list(it.chain.from_iterable(cl_lst))
    prods_anios["cl"] = cl_labs
    
    # Calcular curvas características
    df_stage = (
        df_stage.merge(prods_anios, on = ["Producto", "anio"], how = "left")
        .assign(meses = lambda x: x["meses"].round())
        .query("crop in @crop", engine='python')
        .groupby(["Producto", "anio", "Fecha", "cl", "meses"])
        .aggregate({y_var: aggfun})
        .reset_index()
        .assign(cl = lambda x: y_var.upper() + "_" + x['Producto'].astype(str) + "_CL" + x['cl'])
        .rename(columns = {"cl": "variable", y_var: "valor"})
    )
    
    return(df_stage)

###############################
#nuevas funciones 19/09/2024

def qvd_rofex():
    # lectura de qvd y preparacion
    df = qvd_reader.read('//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/5/QVD/DATA_INDICADOR5_00_MatbaRofex_DETALLES.QVD')    
    df['fecha'] = pd.to_datetime(df['fecha'],format='%d-%m-%Y')
    df = df.sort_values('fecha', ascending = False)
    df = df.drop_duplicates('tipoContrato')
    return df
    
#nueva funcion futuro desde qvd
def futuro_qvd(df,tick):
    futuro = df[df['tipoContrato']==tick]['ajuste'].astype(float)
    if len(futuro)==0:
        return np.nan
    else:
        return futuro.values[0]   
    
def qvd_magyp():
    # lectura de qvd y preparacion    
    df = qvd_reader.read('//qliksense.ar.viterra.online/QlikSense/DATA/RESEARCH/1/QVD/DATA_INDICADOR01_00_DJVEComprasGranos_DETALLE.QVD')    
    df = df[df['nombre'].isin(['Soja','Trigo','Maíz','Girasol','Cebada Cervecera','Cebada Forrajera'])]
    
    # Replace both types of "Cebada" with just "Cebada"
    df['nombre'] = df['nombre'].replace(['Cebada Cervecera', 'Cebada Forrajera'], 'Cebada')
    
    df['fecha'] = pd.to_datetime(df['fecha'], format='%d/%m/%Y').dt.strftime('%Y-%m-%d')
    return df


#nueva funcion para obtener la fecha anterior a la ultima de magyp para evitar temas
#de cambios de fecha de publicacion
def fecha_previa(df, fecha):
    df_sorted = df.sort_values('fecha')
    anterior = df_sorted[df_sorted['fecha'] < fecha]['fecha'].max()
    return anterior

#de stage magyp
def df_magyp(df,producto):
    magyp = df[df['Producto'] == producto].copy()
    magyp.sort_values(by=['Campaña','Fecha'],inplace = True)
    magyp['Compras a Precio'] = magyp.groupby(['Campaña'])['total'].diff(1)
    magyp['Campaña'] = magyp['Campaña'].str.replace("/", "-")
    magyp['Fecha'] = pd.to_datetime(magyp ['Fecha'],format='%Y-%m-%d')
    magyp.drop(columns = 'total',inplace = True)
    return magyp


##############################################################
#nuevas funciones 14/11/2024

## Descarga de xlsx desde google drive
def get_confirm_token(response):
    for key, value in response.cookies.items():
        if key.startswith('download_warning'):
            return value

    return None

def save_response_content(response, destination):
    CHUNK_SIZE = 32768
    with open(destination, "wb") as f:
        for chunk in response.iter_content(CHUNK_SIZE):
            if chunk: # filter out keep-alive new chunks
                f.write(chunk)
def download_file_from_google_drive(id, destination):
    URL = "https://docs.google.com/uc?export=download"

    session = requests.Session()

    response = session.get(URL, params = { 'id' : id }, stream = True)
    token = get_confirm_token(response)

    if token:
        params = { 'id' : id, 'confirm' : token }
        response = session.get(URL, params = params, stream = True)

    save_response_content(response, destination)    

#Nuevo cebada MAGYP
def cebada_qvd_a_magyp(df):
        #datos cebada
        #cervecera
        cebada_c = df[df['__KEY_solapas'] == '4']
        cebada_c = cebada_c[['categoria','cosecha','totalPrecioHecho','totalFijado','nombre','fecha']].copy()
        cebada_c.rename(columns = {'categoria':'Compras y DJVE', 'cosecha':'Cosecha', 'totalPrecioHecho':'Precio Hecho', 'totalFijado':'Fijado', 'nombre':'producto',
           'fecha':'Semana'}, inplace = True)
        cebada_c.iloc[:, 2] = cebada_c.iloc[:, 2].apply(numeros)
        cebada_c.iloc[:, 3] = cebada_c.iloc[:, 3].apply(numeros)

        cebada_c.iloc[:, 2] = pd.to_numeric(cebada_c.iloc[:, 2],errors = 'coerce')
        cebada_c.iloc[:, 3] = pd.to_numeric(cebada_c.iloc[:, 3],errors = 'coerce')

        #Ajuste Exportador / Industria
        cebada_c.loc[cebada_c[cebada_c.columns[0]].str.contains('Exportador'), cebada_c.columns[0]] = 'Exportacion'
        cebada_c.loc[cebada_c[cebada_c.columns[0]].str.contains('Industria'), cebada_c.columns[0]] = 'Industria'
        indu_c = cebada_c[cebada_c['Compras y DJVE'] == 'Industria']
        expo_c = cebada_c[cebada_c['Compras y DJVE'] == 'Exportacion']
        
        #forrajera
        cebada_f = df[df['__KEY_solapas'] == '5']
        #eliminacion de filas con campaña incorrecta
        #cebada_f = cebada_f[cebada_f['cosecha'].str.contains(pattern, regex=True, na=False)]
        cebada_f = cebada_f[['categoria','cosecha','totalPrecioHecho','totalFijado','nombre','fecha']].copy()
        cebada_f.rename(columns = {'categoria':'Compras y DJVE', 'cosecha':'Cosecha', 'totalPrecioHecho':'Precio Hecho', 'totalFijado':'Fijado', 'nombre':'producto',
           'fecha':'Semana'}, inplace = True)    

        cebada_f.iloc[:, 2] = cebada_f.iloc[:, 2].apply(numeros)
        cebada_f.iloc[:, 3] = cebada_f.iloc[:, 3].apply(numeros)

        cebada_f.iloc[:, 2] = pd.to_numeric(cebada_f.iloc[:, 2],errors = 'coerce')
        cebada_f.iloc[:, 3] = pd.to_numeric(cebada_f.iloc[:, 3],errors = 'coerce')

        #Ajuste Exportador / Industria
        cebada_f.loc[cebada_f[cebada_f.columns[0]].str.contains('Exportador'), cebada_f.columns[0]] = 'Exportacion'
        #cebada_f.loc[cebada_f[cebada_f.columns[0]].str.contains('Industria'), cebada_f.columns[0]] = 'Industria'
        expo_f = cebada_f[cebada_f['Compras y DJVE'] == 'Exportacion']

        cebada = indu_c.merge(expo_c,how = 'left', on = ['Cosecha','producto','Semana'])
        cebada = cebada.merge(expo_f,how = 'left', on = ['Cosecha','producto','Semana'])
        cebada.fillna(0, inplace = True)
        cebada['total'] = cebada['Precio Hecho_x']+cebada['Precio Hecho_y']+cebada['Precio Hecho']+cebada['Fijado_x']+cebada['Fijado_y']+cebada['Fijado']
        cebada.drop(columns = ['Compras y DJVE_x', 'Precio Hecho_x', 'Fijado_x','Compras y DJVE_y', 'Precio Hecho_y', 'Fijado_y','Compras y DJVE' ,'Precio Hecho', 'Fijado'], inplace = True)

        cebada.rename(columns = {'Semana':'Fecha','Cosecha':'Campaña','producto':'Producto'}, inplace = True)
        cebada.drop_duplicates(inplace=True)
        cebada_magyp = df_magyp(cebada,'Cebada')
        return cebada_magyp