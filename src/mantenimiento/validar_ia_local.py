"""Prueba generativa REAL con Ollama y contraste numérico con SQLite."""
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from dashboard.nlq import MODELO_LOCAL, generar_sql, ejecutar_sql_seguro


CASOS = [
    ('¿Cuánto stock disponible hay en el último corte? Devuelve solo una columna stock con el total.',
     'SELECT SUM(stock_disponible) AS stock FROM hecho_stock_diario WHERE clave_fecha=(SELECT MAX(clave_fecha) FROM hecho_stock_diario)'),
    ('¿Cuántas posiciones producto-tienda están sin stock en la última fecha? Devuelve solo una columna posiciones con el conteo.',
     'SELECT COUNT(*) AS posiciones FROM hecho_stock_diario WHERE stock_disponible=0 AND clave_fecha=(SELECT MAX(clave_fecha) FROM hecho_stock_diario)'),
    ('¿Cuánto se vendió tras descuentos en el año retail 2025? Devuelve solo una columna ventas con el total en CLP.',
     'SELECT SUM(v.importe_tras_descuento) AS ventas FROM hecho_ventas v JOIN dim_fecha f USING(clave_fecha) WHERE f.anio_retail=2025'),
    ('cuanto es el ultimo stock de corte?',
     'SELECT SUM(stock_disponible) AS stock FROM hecho_stock_diario WHERE clave_fecha=(SELECT MAX(clave_fecha) FROM hecho_stock_diario)'),
]


def verificar():
    salida = Path(__file__).resolve().parents[2] / 'resultados/evidencias_eft/ia_local_real.json'
    salida.parent.mkdir(parents=True, exist_ok=True)
    informe = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'proveedor': 'Ollama local real',
               'modelo': MODELO_LOCAL, 'respuestas_simuladas': False,
               'alcance': 'Conciliación numérica. La explicación y los supuestos requieren revisión humana independiente.', 'casos': []}
    for pregunta, referencia in CASOS:
        inicio = time.monotonic()
        caso = {'pregunta': pregunta, 'sql_referencia': referencia}
        try:
            propuesta = generar_sql(pregunta)
            resultado, validacion = ejecutar_sql_seguro(propuesta.sql)
            esperado, valida_ref = ejecutar_sql_seguro(referencia)
            coincide = validacion.valido and valida_ref.valido and resultado.shape == esperado.shape and resultado.shape == (1, 1) and resultado.iloc[0, 0] == esperado.iloc[0, 0]
            caso.update(sql_generado=propuesta.sql, explicacion=propuesta.explicacion, supuestos=propuesta.supuestos,
                validacion_estructural=validacion.valido, coincide_referencia=bool(coincide),
                resultado=json.loads(resultado.to_json(orient='records')),
                esperado=json.loads(esperado.to_json(orient='records')))
        except Exception as exc:
            caso.update(error=type(exc).__name__, detalle=str(exc), coincide_referencia=False)
        caso['duracion_s'] = round(time.monotonic() - inicio, 2)
        informe['casos'].append(caso)
        informe['todos_valores_conciliados'] = len(informe['casos']) == len(CASOS) and all(c['coincide_referencia'] for c in informe['casos'])
        salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(caso, ensure_ascii=False), flush=True)
    if not informe['todos_valores_conciliados']:
        raise SystemExit('Hay respuestas no conciliadas; revisar evidencia antes de afirmar funcionamiento correcto.')


if __name__ == '__main__':
    verificar()
