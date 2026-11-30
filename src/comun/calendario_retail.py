"""Semana 1: semana de lunes a domingo que contiene el 1 de enero."""
import pandas as pd


def inicio_anio_retail(anio):
    enero = pd.Timestamp(int(anio), 1, 1)
    return enero - pd.Timedelta(days=enero.weekday())


def calendario_retail(inicio, fin):
    calendario = pd.DataFrame({"fecha": pd.date_range(inicio, fin, freq="D")})
    calendario["inicio_semana"] = calendario.fecha - pd.to_timedelta(calendario.fecha.dt.day_of_week, unit="D")
    calendario["fin_semana"] = calendario.inicio_semana + pd.Timedelta(days=6)
    calendario["anio_retail"] = [
        f.year + int(f >= inicio_anio_retail(f.year + 1)) for f in calendario.fecha
    ]
    inicios = calendario.anio_retail.map(inicio_anio_retail)
    calendario["semana_retail"] = ((calendario.fecha - inicios).dt.days // 7 + 1).astype(int)
    calendario["etiqueta_semana"] = calendario.semana_retail.map(lambda s: f"S{s:02d}")
    comparables = []
    for fila in calendario.itertuples():
        comparable = inicio_anio_retail(fila.anio_retail - 1) + pd.Timedelta(
            days=(fila.semana_retail - 1) * 7 + fila.fecha.weekday())
        comparables.append(comparable if comparable < inicio_anio_retail(fila.anio_retail) else pd.NaT)
    calendario["fecha_comparable_aa"] = pd.to_datetime(comparables)
    return calendario
