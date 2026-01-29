from fastapi import APIRouter
from fastapi import Response

import os
import datetime
import pandas as pd
from pandas.tseries.offsets import MonthEnd
import numpy as np


from funciones import holidays_data, cosecha, modelo_lasso, datos_holidays, datos_lasso, datos_lag, fechas_futuras, datos_minag, datos_sequia, datos_temp_tard, reg_continuos, reg_externos, servidor, mes_oc
from funciones import regresores_continuos, regresores_holidays, regresores_hiperparametros, regresores_holidays_cat_ext, regresores_holidays_cat_cult, calibracion
from funciones import cosecha_ajuste, tardio
from funciones import output_api, dir_data, get_holidays_file, DIR_PROYECTO


#librerias modelos
from prophet import Prophet

soja_router = APIRouter()
maiz_router = APIRouter()
girasol_router = APIRouter()
trigo_router = APIRouter()
cebada_router = APIRouter()

#meses por campaña
meses_campana = {'TRIGO': [11,12,1,2,3,4,5,6,7,8,9,10],
    'SOJA': [4,5,6,7,8,9,10,11,12,1,2,3],
    'MAIZ': [3,4,5,6,7,8,9,10,11,12,1,2],
    'GIRASOL': [2,3,4,5,6,7,8,9,10,11,12,1],
    'CEBADA': [11,12,1,2,3,4,5,6,7,8,9,10]}


#pruebas
#holidays_file = dir_data()+'Farmer Selling - Holidays.xlsx'

#regresores variables cultivos, historicos
minag_mensual = pd.read_csv(dir_data()+'regresores_cultivos.csv',sep=';')
#se recupera el ultimo stage calculado
ultimo_stage = minag_mensual.version.max()
minag_mensual = minag_mensual[minag_mensual.version == ultimo_stage].copy()
minag_mensual.drop(columns='version',inplace = True)

minag_mensual['fecha'] = pd.to_datetime(minag_mensual['fecha'], errors='coerce')
minag_mensual['cosecha'] = minag_mensual['cosecha'].astype(float).astype(int)
minag_mensual.drop_duplicates(subset=['fecha', 'cultivo','cosecha','variable'], keep='last', inplace = True)


#regresores de variables externas
df_ext = pd.read_csv(dir_data()+'regresores_externos.csv',sep=';')
#se recupera el ultimo stage calculado
ultimo_stage = df_ext.version.max()
df_ext = df_ext[df_ext.version == ultimo_stage].copy()
df_ext.drop(columns='version',inplace = True)

df_ext['fecha'] = pd.to_datetime(df_ext['fecha'], errors='coerce')
df_ext.drop_duplicates(subset=['fecha','variable'], keep='last', inplace = True)

def modelo_api(cultivo):
    ajuste_cosecha = cosecha_ajuste(cultivo)
    #regresores calibracion excel
    #regresores continuos externos
    regresores = regresores_continuos(cultivo)
    
    #holidays
    reg_holidays = regresores_holidays(cultivo)
    
    regresores_prior_scale = regresores_hiperparametros(cultivo)
    
    holi_cat_ext = regresores_holidays_cat_ext(cultivo)
    
    holi_cat_cult = regresores_holidays_cat_cult(cultivo)
    
    #parametros calibracion prophet
    df = pd.read_excel(calibracion, sheet_name='Prophet', usecols='A:F', engine='openpyxl')
    df.set_index('Parámetro',  inplace = True)
    
    seasonality_mode = df.loc['seasonality_mode',cultivo]
    changepoint_prior_scale = df.loc['changepoint_prior_scale',cultivo] 
    seasonality_prior_scale = df.loc['seasonality_prior_scale',cultivo]
    holidays_prior_scale = df.loc['holidays_prior_scale',cultivo]
    changepoint_range = df.loc['changepoint_range',cultivo]
    yearly_seasonality = df.loc['yearly_seasonality',cultivo]
    tem_period = df.loc['tem_period',cultivo]
    tem_fourier_order = df.loc['tem_fourier_order',cultivo]
    tar_period = df.loc['tar_period',cultivo]
    tar_fourier_order = df.loc['tar_fourier_order',cultivo]

    if cultivo == 'Maiz':
        tem_period = df.loc['tem_period',cultivo]
        tem_fourier_order = df.loc['tem_fourier_order',cultivo]
        tar_period = df.loc['tar_period',cultivo]
        tar_fourier_order = df.loc['tar_fourier_order',cultivo]
    else:
        #si no es maiz y hay valores en las celdas los blanqueamos
        tem_period = np.nan
        tem_fourier_order = np.nan
        tar_period = np.nan
        tar_fourier_order = np.nan
    
    #cluster en parametros
    cl = pd.read_excel(get_holidays_file(),sheet_name='Escenario', engine='openpyxl')
    cluster = cl[cl['Cultivo'] == cultivo]['Cluster'].values[0]

    if type(cluster) == str:
        regresores.append('CANT_PROP_2_'+cultivo.upper()+'_'+cluster)
        #hiperparametro mismo que cant_prop_2
        if regresores_prior_scale['CANT_PROP_2_'+cultivo.upper()]:
            regresores_prior_scale['CANT_PROP_2_'+cultivo.upper()+'_'+cluster] = regresores_prior_scale['CANT_PROP_2_'+cultivo.upper()]


    #fechas especiales
    holidays = datos_holidays(holidays_data(),reg_holidays, holi_cat_cult,holi_cat_ext,3,minag_mensual,df_ext)

    #datos de lasso
    datos_n = datos_lasso(ajuste_cosecha,cultivo, minag_mensual,df_ext)
    datos_n.fillna(method='ffill', inplace=True)

    #dataframe base para prophet, desde primer dia de campaña 2006 hasta fin de pronostico. Cebada desde 2011
    if cultivo == 'Cebada':
        inicio = datetime.date(year = 2011, month = meses_campana[cultivo.upper()][0], day = 1)+MonthEnd(0)
    else:
        inicio = datetime.date(year = 2006, month = meses_campana[cultivo.upper()][0], day = 1)+MonthEnd(0)

    
    pronostico = fechas_futuras(cultivo.upper())
    pronostico.columns = ['ds']
    pronostico['Cosecha'] = pronostico.apply(lambda x: cosecha(x.ds,ajuste_cosecha),axis = 1)
    fin = pronostico['ds'].max()
    df = pd.date_range(start = inicio, end = fin, freq = '1M', name = 'ds').to_frame(index=False)
    df['Cosecha'] = df.apply(lambda x: cosecha(x.ds,ajuste_cosecha),axis = 1)
    #cosechas a pronosticar
    cosechas = pronostico['Cosecha'].unique()

    #datos de magyp
    mi = datos_minag(minag_mensual,cultivo.upper())
    df = df.merge(mi,how='left',on='ds')
    
    #regresores de sequia a partir de las fechas
    sequia = datos_sequia(mi)
    df = pd.merge(df,sequia,on='ds', how='left')    

    if 'MAIZ_TEMP' in regresores:
        #regresores.remove('MAIZ_TEMP')
        temp_tard = datos_temp_tard(mi,ajuste_cosecha,datos_n)    
        #union al dataframe general
        df = pd.merge(df,temp_tard,how='left',on='ds')

    lag = datos_lag(cultivo.upper(), minag_mensual, pronostico)

    continuos = reg_continuos(regresores,minag_mensual,lag,cultivo.upper())
    continuos_ext = reg_externos(regresores,df_ext)

    continuos = continuos.merge(continuos_ext,how='left',on='FECHA')

    #anexado de regresores continuos
    df = pd.merge(df,continuos,left_on='ds',right_on='FECHA', how='left')
    df.drop(columns='FECHA',inplace=True)
    df.rename(columns = {'Cantidad':'y'}, inplace = True)

    #conversion a numericas todo menos fecha
    df[df.loc[:,df.columns != 'ds'].columns] = df[df.loc[:,df.columns != 'ds'].columns].apply(pd.to_numeric)    

    #excepcion para cuando icea esta incompleto
    datos_n['ICEA'] = datos_n.apply(lambda x: x['ICEA'][0] if type(x['ICEA']) == np.ndarray else x['ICEA'], axis=1)
    datos_n['ICEA'] = datos_n['ICEA'].fillna(method='bfill')

    lasso = modelo_lasso(datos_n,cosechas,cultivo)

    #en cebada no tenemos historia de cant_total
    if not 'Cantidad_total' in df.columns:
        df['Cantidad_total'] = np.nan
    
    #campañas sin selling, se completan con el pronostico lasso
    sin_selling = list(df[df['Cantidad_total'].isna()]['Cosecha'].unique())
    
    #pasaje de datos de lasso al df de modelo
    # Replaced query with boolean indexing to avoid UndefinedVariableError with numpy types
    lasso_filtered = lasso[lasso['Cosecha'].isin(sin_selling)][['Cosecha','yhat']]
    df = df.merge(lasso_filtered, how='left', on='Cosecha')
    
    df['Cantidad_total'] = np.where(df['yhat'].notnull(), df['yhat'], df['Cantidad_total']) 
    
    #agregado de crop a los regresores continuos
    df = df.merge(datos_n[['Cosecha','Crop '+cultivo]],how='left',on='Cosecha')
    df.rename(columns={'Crop '+cultivo:'Crop_total'}, inplace = True)
    df.drop(columns = ['Cosecha','yhat'], inplace = True)

    ####CALCULO DEL MODELO PROPHET
    #split train test
    train = df.iloc[:-len(pronostico)].copy()
    test = df.iloc[-len(pronostico):].copy()
    train.fillna(method = 'ffill', inplace=True)
    train.fillna(method = 'bfill', inplace=True)
    test.fillna(method='ffill',inplace=True)

    prophet = Prophet(seasonality_mode=seasonality_mode,
                  changepoint_prior_scale = changepoint_prior_scale, 
                  seasonality_prior_scale = seasonality_prior_scale,
                  holidays_prior_scale = holidays_prior_scale,
                  changepoint_range = changepoint_range,
                  yearly_seasonality=yearly_seasonality,
                  weekly_seasonality=False, 
                  daily_seasonality=False, 
                  holidays=holidays)

    if 'MAIZ_TEMP' in regresores:
        #estacionalidad temprano/tardio
        prophet.add_seasonality(name = 'maiz_tardio', period = tar_period, condition_name = 'tardio', fourier_order = tar_fourier_order)
        prophet.add_seasonality(name = 'maiz_temprano', period = tem_period, condition_name = 'temprano', fourier_order = tem_fourier_order)

    for r in regresores:
        if r in regresores_prior_scale:
            prophet.add_regressor(r, prior_scale = regresores_prior_scale[r])
        else:
            prophet.add_regressor(r)
    
    prophet.fit(train)
    
    future = prophet.make_future_dataframe(periods=len(test), freq='M')
    
    for r in regresores:
        future[r] = list(df[r])

    future.fillna(method='ffill',inplace=True)
    future.fillna(method='bfill',inplace=True)
    
    if cultivo.upper() == 'MAIZ':
        #estacionalidad temprano/tardio
        future['tardio'] = df['MAIZ_TEMP'].apply(tardio)
        future['temprano'] = ~df['MAIZ_TEMP'].apply(tardio)
    
    forecast = prophet.predict(future)
    #generacion de output
    tabla = output_api(forecast, df, ajuste_cosecha, cultivo, lasso, minag_mensual, continuos, reg_holidays, regresores, seasonality_mode)

    outputs_dir = os.path.join(DIR_PROYECTO, 'outputs')
    
    # 1. Guardado Standard (Sobreescribe para compatibilidad actual)
    archivo_salida = os.path.join(outputs_dir, f'output_{cultivo}.xlsx')
    tabla.to_excel(archivo_salida)

    # 2. Guardado Historico (Snapshot para calculo de MAE evolutivo)
    # Se guarda con fecha para no perder la historia de lo que se pronostico hoy
    today_str = datetime.datetime.now().strftime('%Y-%m-%d')
    # Crear subcarpeta para historicos si no existe
    history_dir = os.path.join(outputs_dir, 'history')
    os.makedirs(history_dir, exist_ok=True)
    
    archivo_snapshot = os.path.join(history_dir, f'output_{cultivo}_{today_str}.parquet')
    # Guardamos en Parquet por eficiencia (peso/velocidad)
    try:
        tabla.to_parquet(archivo_snapshot)
    except Exception as e:
        print(f"Error guardando snapshot parquet: {e}")
        # Fallback a excel si falta libreria parquet
        tabla.to_excel(archivo_snapshot.replace('.parquet', '.xlsx'))

    return tabla

##Endpoints

@soja_router.get("/modelos/soja", response_class = Response)
async def modelo_soja():    
    output = modelo_api('Soja')
    return '{"soja":'+output.to_json(orient = 'records', force_ascii=False)+"}"

@maiz_router.get("/modelos/maiz", response_class = Response)
async def modelo_maiz():    
    output = modelo_api('Maiz')
    return '{"maiz":'+output.to_json(orient = 'records', force_ascii=False)+"}"

@girasol_router.get("/modelos/girasol", response_class = Response)
async def modelo_girasol():    
    output = modelo_api('Girasol')
    return '{"girasol":'+output.to_json(orient = 'records', force_ascii=False)+"}"

@trigo_router.get("/modelos/trigo", response_class = Response)
async def modelo_trigo():    
    output = modelo_api('Trigo')
    return '{"trigo":'+output.to_json(orient = 'records', force_ascii=False)+"}"

@cebada_router.get("/modelos/cebada", response_class = Response)
async def modelo_cebada():    
    output = modelo_api('Cebada')
    return '{"cebada":'+output.to_json(orient = 'records', force_ascii=False)+"}"


