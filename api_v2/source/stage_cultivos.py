from fastapi import APIRouter
from fastapi import Response

import pandas as pd
import numpy as np
from pandas.tseries.offsets import MonthEnd
import datetime
from dateutil.relativedelta import *

from funciones import fechas_futuras, futuro_anio, cosecha, auxiliares, promedios_cant_prop_2
from funciones import cantidad_total,calcula_old_crop,mediana_variable, calcula_cat, crea, actualiza_regresores_cultivos
from funciones import cosecha_ajuste, calcula_version, make_cluster, assign_clusters, mes_oc, inicia_stage_cultivos, finaliza_stage_cultivos

from funciones import qvd_rofex, futuro_qvd
from funciones import ultima, numeros, qvd_magyp, fecha_previa, df_magyp, cebada_qvd_a_magyp
from funciones import dir_data

stage_cultivos_router = APIRouter()


# ### Funciones de la API
def precio_soja():
    # lectura de qvd y preparacion
    rofex = qvd_rofex()    
    rofex['fecha'] = pd.to_datetime(rofex['fecha'],format='%d-%m-%Y')
    rofex = rofex.sort_values('fecha', ascending = False)
    rofex = rofex.drop_duplicates('tipoContrato')

    fut_soja = {1:['MAY',5],2:['MAY',5],3:['MAY',5],4:['MAY',5],5:['NOV',11],6:['NOV',11],7:['NOV',11],8:['NOV',11],9:['NOV',11]
            ,10:['NOV',11],11:['ENE',1],12:['ENE',1]}
    cosecha_so = {1:-1,2:-1,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}
    
    hoy = datetime.date.today()
    fechas_fut = fechas_futuras('SOJA')

    #ultimos precios
    soja = crea('Soja','PRECIO SOJA')
    
    #futuro 1
    mes = (hoy-relativedelta(months=1)).month
    mes_fut = fut_soja[mes][0]
    anio_fut = futuro_anio(mes,(hoy-relativedelta(months=1)).year,fut_soja)
    tick = "SOJ.ROS/"+mes_fut+str(anio_fut)[2:]
    futuro1 = futuro_qvd(rofex,tick)
    fecha1 = datetime.date(anio_fut,fut_soja[mes][1],1)  + MonthEnd(0)

    #futuro 2
    anio_fut = futuro_anio(fecha1.month,fecha1.year,fut_soja)
    mes_fut = fut_soja[fecha1.month][0]
    tick = "SOJ.ROS/"+mes_fut+str(anio_fut)[2:]
    futuro2 = futuro_qvd(rofex,tick)    
    fecha2 = datetime.date(anio_fut,fut_soja[fecha1.month][1],1)  + MonthEnd(0)

    #futuro 3
    anio_fut = futuro_anio(fecha2.month,fecha2.year,fut_soja)
    mes_fut = fut_soja[fecha2.month][0]
    tick = "SOJ.ROS/"+mes_fut+str(anio_fut)[2:]
    futuro3 = futuro_qvd(rofex,tick)
    fecha3 = datetime.date(anio_fut,fut_soja[fecha2.month][1],1) + MonthEnd(0)

    df = fechas_fut.copy()
    df['variable'] = 'PRECIO SOJA'
    df.rename(columns={'FECHA':'fecha'},inplace = True)

    fechas = list(soja['fecha'])
    df = df.query('fecha not in @fechas')
    df = df.sort_values('fecha')

    df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")

    df['valor'] = np.nan

    df.loc[df['fecha'] == fecha1.strftime('%Y-%m-%d'), 'valor'] = futuro1
    df.loc[df['fecha'] == fecha2.strftime('%Y-%m-%d'), 'valor'] = futuro2
    df.loc[df['fecha'] == fecha3.strftime('%Y-%m-%d'), 'valor'] = futuro3

    soja = pd.concat([soja,df])
    soja['cultivo'] = 'SOJA'
    soja.sort_values('fecha')
    soja['cosecha'] = soja.apply(lambda x: cosecha(x.fecha,cosecha_so),axis = 1)
    soja.reset_index(inplace=True, drop = True)

    soja.fillna(method = 'ffill',inplace = True)
    
    if len(soja)>0:
        actualiza_regresores_cultivos(soja,'regresores_cultivos_temp')

    cat = calcula_cat('PRECIO SOJA','regresores_cultivos_temp')
    if len(cat)>0:
        actualiza_regresores_cultivos(cat,'regresores_cultivos_temp')


#nueva funcion con lectura de qvd
def precio_maiz():
    rofex = qvd_rofex()

    #def precio_maiz():
    #serie maiz: ABR, JUL, DIC
    fut_maiz = {1:['ABR',4],2:['ABR',4],3:['ABR',4],4:['JUL',7],5:['JUL',7],6:['JUL',7],7:['DIC',12],8:['DIC',12],9:['DIC',12]
            ,10:['DIC',12],11:['DIC',12],12:['ABR',4]}
    cosecha_mz = {1:-1,2:-1,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}

    hoy = datetime.date.today()
    fechas_fut = fechas_futuras('MAIZ')

    #ultimos precios
    maiz = crea('Maíz','PRECIO MAIZ')

    #futuro 1
    mes = (hoy-relativedelta(months=1)).month
    mes_fut = fut_maiz[mes][0]
    anio_fut = futuro_anio(mes,(hoy-relativedelta(months=1)).year,fut_maiz)
    tick = "MAI.ROS/"+mes_fut+str(anio_fut)[2:]
    futuro1 = futuro_qvd(rofex,tick)
    #futuro1 = precio_futuro("MAI.ROS/"+mes_fut+str(anio_fut)[2:])
    fecha1 = datetime.date(anio_fut,fut_maiz[mes][1],1)  + MonthEnd(0)

    #futuro 2
    anio_fut = futuro_anio(fecha1.month,fecha1.year,fut_maiz)
    mes_fut = fut_maiz[fecha1.month][0]
    #futuro2 = precio_futuro("MAI.ROS/"+mes_fut+str(anio_fut)[2:])
    tick = "MAI.ROS/"+mes_fut+str(anio_fut)[2:]
    futuro2 = futuro_qvd(rofex,tick)
    fecha2 = datetime.date(anio_fut,fut_maiz[fecha1.month][1],1)  + MonthEnd(0)

    #futuro 3
    anio_fut = futuro_anio(fecha2.month,fecha2.year,fut_maiz)
    mes_fut = fut_maiz[fecha2.month][0]
    #futuro3 = precio_futuro("MAI.ROS/"+mes_fut+str(anio_fut)[2:])
    tick = "MAI.ROS/"+mes_fut+str(anio_fut)[2:]
    futuro3 = futuro_qvd(rofex,tick)
    fecha3 = datetime.date(anio_fut,fut_maiz[fecha2.month][1],1) + MonthEnd(0)

    df = fechas_fut.copy()
    df['variable'] = 'PRECIO MAIZ'
    df.rename(columns={'FECHA':'fecha'},inplace = True)

    fechas = list(maiz['fecha'])
    df = df.query('fecha not in @fechas')
    df = df.sort_values('fecha')

    df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")

    df['valor'] = np.nan

    df.loc[df['fecha'] == fecha1.strftime('%Y-%m-%d'), 'valor'] = futuro1
    df.loc[df['fecha'] == fecha2.strftime('%Y-%m-%d'), 'valor'] = futuro2
    df.loc[df['fecha'] == fecha3.strftime('%Y-%m-%d'), 'valor'] = futuro3

    maiz = pd.concat([maiz,df])
    maiz['cultivo'] = 'MAIZ'
    maiz.sort_values('fecha')
    maiz['cosecha'] = maiz.apply(lambda x: cosecha(x.fecha,cosecha_mz),axis = 1)
    maiz.reset_index(inplace=True, drop = True)

    maiz.fillna(method = 'ffill',inplace = True)
    
    if len(maiz)>0:
        actualiza_regresores_cultivos(maiz,'regresores_cultivos_temp')

    cat = calcula_cat('PRECIO MAIZ','regresores_cultivos_temp')
    if len(cat)>0:
        actualiza_regresores_cultivos(cat,'regresores_cultivos_temp')

def precio_trigo():
    rofex = qvd_rofex()

    #serie trigo: ENE, MAR, JUL
    fut_trigo = {1:['MAR',3],2:['MAR',3],3:['JUL',7],4:['JUL',7],5:['JUL',7],6:['JUL',7],7:['ENE',1],8:['ENE',1],9:['ENE',1]
            ,10:['ENE',1],11:['ENE',1],12:['ENE',1]}
    cosecha_tr = {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1}

    hoy = datetime.date.today()
    fechas_fut = fechas_futuras('TRIGO')
    
    #ultimos precios
    trigo = crea('Trigo','PRECIO TRIGO')

    #futuro 1
    mes = (hoy-relativedelta(months=1)).month
    mes_fut = fut_trigo[mes][0]
    anio_fut = futuro_anio(mes,(hoy-relativedelta(months=1)).year,fut_trigo)
    #futuro1 = precio_futuro("TRI.ROS/"+mes_fut+str(anio_fut)[2:])
    tick = "TRI.ROS/"+mes_fut+str(anio_fut)[2:]
    #futuro1 = futuro(tick)
    futuro1 = futuro_qvd(rofex,tick)
    fecha1 = datetime.date(anio_fut,fut_trigo[mes][1],1)  + MonthEnd(0)

    #futuro 2
    anio_fut = futuro_anio(fecha1.month,fecha1.year,fut_trigo)
    mes_fut = fut_trigo[fecha1.month][0]
    #futuro2 = precio_futuro("TRI.ROS/"+mes_fut+str(anio_fut)[2:])
    tick = "TRI.ROS/"+mes_fut+str(anio_fut)[2:]
    #futuro2 = futuro(tick)
    futuro2 = futuro_qvd(rofex,tick)
    fecha2 = datetime.date(anio_fut,fut_trigo[fecha1.month][1],1)  + MonthEnd(0)

    #futuro 3
    anio_fut = futuro_anio(fecha2.month,fecha2.year,fut_trigo)
    mes_fut = fut_trigo[fecha2.month][0]
    #futuro3 = precio_futuro("TRI.ROS/"+mes_fut+str(anio_fut)[2:])
    tick = "TRI.ROS/"+mes_fut+str(anio_fut)[2:]
    #futuro3 = futuro(tick)
    futuro3 = futuro_qvd(rofex,tick)
    fecha3 = datetime.date(anio_fut,fut_trigo[fecha2.month][1],1) + MonthEnd(0)

    df = fechas_fut.copy()
    df['variable'] = 'PRECIO TRIGO'
    df.rename(columns={'FECHA':'fecha'},inplace = True)

    fechas = list(trigo['fecha'])
    df = df.query('fecha not in @fechas')
    df = df.sort_values('fecha')

    df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")

    df['valor'] = np.nan

    df.loc[df['fecha'] == fecha1.strftime('%Y-%m-%d'), 'valor'] = futuro1
    df.loc[df['fecha'] == fecha2.strftime('%Y-%m-%d'), 'valor'] = futuro2
    df.loc[df['fecha'] == fecha3.strftime('%Y-%m-%d'), 'valor'] = futuro3

    trigo = pd.concat([trigo,df])
    trigo['cultivo'] = 'TRIGO'
    trigo.sort_values('fecha')
    trigo['cosecha'] = trigo.apply(lambda x: cosecha(x.fecha,cosecha_tr),axis = 1)
    trigo.reset_index(inplace=True, drop = True)

    trigo.fillna(method = 'ffill',inplace = True)
    if len(trigo)>0:
        actualiza_regresores_cultivos(trigo,'regresores_cultivos_temp')

    cat = calcula_cat('PRECIO TRIGO','regresores_cultivos_temp')
    if len(cat)>0:
        actualiza_regresores_cultivos(cat,'regresores_cultivos_temp')


def precio_girasol():
    #serie girasol. No cotiza futuros
    cosecha_gi = {1:-1,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}
    
    #hoy = datetime.date.today()
    #fechas_fut = fechas_futuras('GIRASOL')

    #ultimos precios
    girasol = crea('Girasol','PRECIO GIRASOL')


    df = fechas_futuras('GIRASOL')

    df['variable'] = 'PRECIO GIRASOL'
    df.rename(columns={'FECHA':'fecha'},inplace = True)

    fechas = list(girasol['fecha'])
    df = df.query('fecha not in @fechas')
    df = df.sort_values('fecha')

    df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")

    df['valor'] = np.nan

    girasol = pd.concat([girasol,df])
    girasol['cultivo'] = 'GIRASOL'
    girasol.sort_values('fecha')
    girasol['cosecha'] = girasol.apply(lambda x: cosecha(x.fecha,cosecha_gi),axis = 1)

    girasol.reset_index(inplace=True, drop = True)

    girasol.fillna(method = 'ffill',inplace = True)
    
    if len(girasol)>0:
        actualiza_regresores_cultivos(girasol,'regresores_cultivos_temp')

    cat = calcula_cat('PRECIO GIRASOL','regresores_cultivos_temp')
    if len(cat)>0:
        actualiza_regresores_cultivos(cat,'regresores_cultivos_temp')


def precio_cebada():
    #serie cebada. No cotiza futuros
    cosecha_ce = {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1}

    
    hoy = datetime.date.today()
    fechas_fut = fechas_futuras('CEBADA')

    #ultimos precios
    cebada = crea('Cebada','PRECIO CEBADA', True)

    df = fechas_futuras('CEBADA')

    df['variable'] = 'PRECIO CEBADA'
    df.rename(columns={'FECHA':'fecha'},inplace = True)

    fechas = list(cebada['fecha'])
    df = df.query('fecha not in @fechas')
    df = df.sort_values('fecha')

    df['fecha'] = df['fecha'].dt.strftime("%Y-%m-%d")

    df['valor'] = np.nan

    cebada = pd.concat([cebada,df])
    cebada['cultivo'] = 'CEBADA'
    cebada.sort_values('fecha')
    cebada['cosecha'] = cebada.apply(lambda x: cosecha(x.fecha,cosecha_ce),axis = 1)

    cebada.reset_index(inplace=True, drop = True)

    cebada.fillna(method = 'ffill',inplace = True)
    
    if len(cebada)>0:
        actualiza_regresores_cultivos(cebada,'regresores_cultivos_temp')

    cat = calcula_cat('PRECIO CEBADA','regresores_cultivos_temp')
    if len(cat)>0:
        actualiza_regresores_cultivos(cat,'regresores_cultivos_temp')


#nueva funcion para generar stage a partir de QVD
#deja de usarse scraping magyp
#se procesa siempre el qvd completo
def magyp():
        df = qvd_magyp()
        
        #error en scraping qvd
        df['cosecha'] = df['cosecha'].str.replace('18/19s', '18/19')
        pattern = r'^\d{2}/\d{2}$'        
        df = df[df['cosecha'].str.contains(pattern, regex=True, na=False)]
        
        #para saltear errores qvd entre 2017 y marzo 2019
        df = df[df.fecha>='2019-04-01']
        #orden por fecha para calcular diferencias
        df.sort_values(by=['fecha','cosecha','nombre'], inplace = True)
        
        #nuevo, cebada
        cebada_magyp = cebada_qvd_a_magyp(df)
        
        #datos de trabajo
        datos = df[['categoria','cosecha','totalPrecioHecho','totalFijado','nombre','fecha']].copy()
        
        datos.rename(columns = {'categoria':'Compras y DJVE', 'cosecha':'Cosecha', 'totalPrecioHecho':'Precio Hecho', 'totalFijado':'Fijado', 'nombre':'producto',
           'fecha':'Semana'}, inplace = True)

        #conversion a numeros
        #try:
            #hay none en esta columna, se saltean
        datos.iloc[:, 2] = datos.iloc[:, 2].apply(numeros)
        #except:
        #    pass
        datos.iloc[:, 3] = datos.iloc[:, 3].apply(numeros)

        datos.iloc[:, 2] = pd.to_numeric(datos.iloc[:, 2],errors = 'coerce')
        datos.iloc[:, 3] = pd.to_numeric(datos.iloc[:, 3],errors = 'coerce')

        #Ajuste Exportador / Industria
        datos.loc[datos[datos.columns[0]].str.contains('Exportador'), datos.columns[0]] = 'Exportacion'
        datos.loc[datos[datos.columns[0]].str.contains('Industria'), datos.columns[0]] = 'Industria'

        indu = datos[datos['Compras y DJVE'] == 'Industria']

        expo = datos[datos['Compras y DJVE'] == 'Exportacion']

        df = indu.merge(expo,how = 'left', on = ['Cosecha','producto','Semana'])
        df.fillna(0, inplace = True)
        df['total'] = df['Precio Hecho_x']+df['Precio Hecho_y']+df['Fijado_x']+df['Fijado_y']

        df.drop(columns = ['Compras y DJVE_x', 'Precio Hecho_x', 'Fijado_x','Compras y DJVE_y', 'Precio Hecho_y', 'Fijado_y'], inplace = True)

        df.rename(columns = {'Semana':'Fecha','Cosecha':'Campaña','producto':'Producto'}, inplace = True)

        trigo_magyp = df_magyp(df,'Trigo')
        soja_magyp = df_magyp(df,'Soja')
        maiz_magyp = df_magyp(df,'Maíz')
        girasol_magyp = df_magyp(df,'Girasol')
        #cebada_magyp viene de arriba
        
        #formateo de scraping nuevo para regresores
        magyp_nuevos = pd.concat([trigo_magyp, soja_magyp, maiz_magyp, girasol_magyp, cebada_magyp])
        magyp_nuevos.rename(columns = {'Campaña':'cosecha','Fecha':'fecha','Producto':'cultivo','Compras a Precio':'valor'}, inplace = True)


        milenio = pd.to_numeric(magyp_nuevos["cosecha"].str[-2:])
        magyp_nuevos["cosecha"] = 2000 + milenio
        
        magyp_nuevos['cultivo'] = magyp_nuevos['cultivo'].replace('Maíz', 'Maiz')
        magyp_nuevos["cultivo"] = magyp_nuevos["cultivo"].str.upper()

        magyp_nuevos["variable"] = "MAGYP" 

        magyp_nuevos = magyp_nuevos[magyp_nuevos['valor'].notna()].copy()
        #magyp_nuevos['fecha'] = magyp_nuevos['fecha'].dt.strftime("%Y-%m-%d")     

        #corte por mes completo
        #ultimo mes completo
        last_complete_month = magyp_nuevos['fecha'].max().replace(day=1) - pd.DateOffset(days=1)

        #quedan solo las de ultimo mes completop
        df_filtered = magyp_nuevos[magyp_nuevos['fecha'] <= last_complete_month].copy()        
        
        df_filtered['fecha'] = df_filtered['fecha'].dt.strftime('%Y-%m-%d')

        #actualizacion de magyp.csv
        actualiza_regresores_cultivos(df_filtered,'magyp')
            

        
def new_crop():    
    #calculos new crop
    tmp = auxiliares()
    new = tmp[['Producto','Fecha','anio','Cantidad','crop']].query('crop == "newcrop"').copy()
    new.rename(columns =  {'Fecha':'fecha','Producto':'cultivo','anio':'cosecha','Cantidad':'valor'}, inplace = True)
    new.drop(columns = 'crop', inplace = True)
    new['fecha'] = new['fecha'].dt.strftime("%Y-%m-%d")
    new.loc[new['cultivo'] == 'SOJA', 'variable'] = 'NEW_CROP_SOJA'
    new.loc[new['cultivo'] == 'GIRASOL', 'variable'] = 'NEW_CROP_GIRASOL'
    new.loc[new['cultivo'] == 'MAIZ', 'variable'] = 'NEW_CROP_MAIZ'
    new.loc[new['cultivo'] == 'TRIGO', 'variable'] = 'NEW_CROP_TRIGO'
    new.loc[new['cultivo'] == 'CEBADA', 'variable'] = 'NEW_CROP_CEBADA'

    
    new=new[['fecha','cultivo','cosecha','variable','valor']]

    if len(new)>0:
        actualiza_regresores_cultivos(new,'regresores_cultivos_temp')

    #def cant_prop():
    tmp = auxiliares()    
    
    # regresor cant_prop_2, trigo tiene historia incompleta 2005, arrancamos 2006
    cant_prop = tmp[['Producto','Fecha','anio','Cant_prop2','crop']].query('crop == "oldcrop" and anio>2005').copy()
    
    cant_prop.rename(columns =  {'Fecha':'fecha','Producto':'cultivo','anio':'cosecha','Cant_prop2':'valor'}, inplace = True)
    cant_prop.drop(columns = 'crop', inplace = True)
    cant_prop['fecha'] = cant_prop['fecha'].dt.strftime("%Y-%m-%d")
    
    cant_prop.loc[cant_prop['cultivo'] == 'SOJA', 'variable'] = 'CANT_PROP_2_SOJA'
    cant_prop.loc[cant_prop['cultivo'] == 'GIRASOL', 'variable'] = 'CANT_PROP_2_GIRASOL'
    cant_prop.loc[cant_prop['cultivo'] == 'MAIZ', 'variable'] = 'CANT_PROP_2_MAIZ'
    cant_prop.loc[cant_prop['cultivo'] == 'TRIGO', 'variable'] = 'CANT_PROP_2_TRIGO'
    cant_prop.loc[cant_prop['cultivo'] == 'CEBADA', 'variable'] = 'CANT_PROP_2_CEBADA'

    fechas_fut_soja = fechas_futuras('SOJA')
    fechas_fut_maiz = fechas_futuras('MAIZ')
    fechas_fut_girasol = fechas_futuras('GIRASOL')
    fechas_fut_trigo = fechas_futuras('TRIGO')
    fechas_fut_cebada = fechas_futuras('CEBADA')
   

    historia = cant_prop.copy()
    historia['fecha'] = pd.to_datetime(historia['fecha'],format = '%Y-%m-%d')

    soja = promedios_cant_prop_2(historia,'Soja',fechas_fut_soja.copy(),cosecha_ajuste('Soja'))

    maiz = promedios_cant_prop_2(historia,'Maiz',fechas_fut_maiz.copy(),cosecha_ajuste('Maiz'))

    gira = promedios_cant_prop_2(historia,'Girasol',fechas_fut_girasol.copy(),cosecha_ajuste('Girasol'))

    trigo = promedios_cant_prop_2(historia,'Trigo',fechas_fut_trigo.copy(),cosecha_ajuste('Trigo'))

    cebada = promedios_cant_prop_2(historia,'Cebada',fechas_fut_cebada.copy(),cosecha_ajuste('Cebada'))

    final = pd.concat([soja,maiz,gira,trigo,cebada])

    if len(final)>0:
        actualiza_regresores_cultivos(final,'regresores_cultivos_temp')



def old_crop():
    cantidad_total()
    hist_cultivos = pd.read_csv(dir_data()+'regresores_cultivos_temp.csv', sep=';')

    variables = ['CANT_SOJA_2 (y)','CANT_GIRASOL_2 (y)','CANT_MAIZ_2 (y)','CANT_TRIGO_2 (y)','CANT_CEBADA_2 (y)']
    cant_total = hist_cultivos.query('variable in @variables')

    cosecha_so = {1:-1,2:-1,3:-1,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}
    cosecha_mz = {1:-1,2:-1,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}
    cosecha_tr = {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1}
    cosecha_gi = {1:-1,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:0,12:0}
    cosecha_ce = {1:0,2:0,3:0,4:0,5:0,6:0,7:0,8:0,9:0,10:0,11:1,12:1}
 
    #calculo de old_crop campañas reales nuevas
    oc_soja = calcula_old_crop('SOJA', cant_total, cosecha_so, 'Crop Soja', hist_cultivos)
    oc_maiz = calcula_old_crop('MAIZ', cant_total, cosecha_mz, 'Crop Maiz', hist_cultivos)
    oc_trigo = calcula_old_crop('TRIGO', cant_total, cosecha_tr, 'Crop Trigo', hist_cultivos)
    oc_girasol = calcula_old_crop('GIRASOL', cant_total, cosecha_gi, 'Crop Girasol', hist_cultivos)
    oc_cebada = calcula_old_crop('CEBADA', cant_total, cosecha_ce, 'Crop Cebada', hist_cultivos)

    #valores futuros de old crop
    fechas_fut_soja = fechas_futuras('SOJA')
    fechas_fut_maiz = fechas_futuras('MAIZ')
    fechas_fut_girasol = fechas_futuras('GIRASOL')
    fechas_fut_trigo = fechas_futuras('TRIGO')
    fechas_fut_cebada = fechas_futuras('CEBADA')
        
    #calculo de medianas en valores nuevos
    lista_variables = ['OLD_CROP_SOJA','OLD_CROP_MAIZ','OLD_CROP_GIRASOL','OLD_CROP_TRIGO','OLD_CROP_CEBADA']
    df_hist = hist_cultivos.query('variable in @lista_variables').copy()
    df_hist['fecha'] = pd.to_datetime(df_hist['fecha'],format = '%Y-%m-%d')

    ocm_soja = mediana_variable(df_hist,'SOJA','OLD_CROP_SOJA',fechas_fut_soja, cosecha_so)  
    ocm_maiz = mediana_variable(df_hist,'MAIZ','OLD_CROP_MAIZ',fechas_fut_maiz, cosecha_mz)
    ocm_girasol = mediana_variable(df_hist,'GIRASOL','OLD_CROP_GIRASOL',fechas_fut_girasol, cosecha_gi)
    ocm_trigo = mediana_variable(df_hist,'TRIGO','OLD_CROP_TRIGO',fechas_fut_trigo, cosecha_tr)
    ocm_cebada = mediana_variable(df_hist,'CEBADA','OLD_CROP_CEBADA',fechas_fut_cebada, cosecha_ce)

    final = pd.concat([oc_soja,ocm_soja,oc_maiz,ocm_maiz,oc_trigo,ocm_trigo,oc_girasol,ocm_girasol,oc_cebada,ocm_cebada])
    if len(final)>0:
        actualiza_regresores_cultivos(final,'regresores_cultivos_temp')      



def clusters():
    datos_raw = auxiliares()
    datos_raw['Mes OC'] = datos_raw.apply(lambda x: mes_oc(x.Producto,x.Fecha), axis = 1) 

    ##falta calculo dinamico de seed
    res_df, prods_anios = make_cluster(
        df_stage = datos_raw,
        variable = "Cant_prop2", # Variable a usar para construir clusters
        n_init = 3, 
        seed = 2023, 
        na_ini = [1, 2, 3], 
        na_fin =[6, 7, 8, 9], 
        scale = False
    )

    df_cluster = assign_clusters(
        df_stage = datos_raw,
        res_cl = res_df, 
        ncl = 3,
        prods_anios = prods_anios,
        aggfun = "mean",
        y_var = "Cant_prop", # Variable a usar para calcular curva caracteristica
        crop = "oldcrop"
    )

    df_cluster.rename(columns={'Producto':'cultivo','anio':'cosecha','Fecha':'fecha'}, inplace = True)
    df_cluster = df_cluster[['fecha','cultivo','cosecha','variable','valor']]
    if len(df_cluster)>0:
        actualiza_regresores_cultivos(df_cluster,'regresores_cultivos_temp')      

#endpoint stage cultivos
@stage_cultivos_router.get("/stage/cultivos/", response_class = Response)
def get_stage_cultivos():
    inicia_stage_cultivos()
    precio_soja()
    precio_maiz()
    precio_trigo()
    precio_girasol()
    precio_cebada()
    magyp()
    new_crop()
    old_crop()
    clusters()
    finaliza_stage_cultivos()

    cultivos = pd.read_csv(dir_data()+'regresores_cultivos.csv', sep=';')

    return '{"stage_cultivos":'+cultivos.to_json(orient = 'records', force_ascii=False)+"}"
