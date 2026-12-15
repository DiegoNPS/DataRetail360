"""Evidencia técnica EFT de solo lectura; no regenera fuentes ni ejecuta IA remota."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from dashboard.nlq import CONSULTAS_CURADAS, ejecutar_curada, ejecutar_sql_seguro
from src.consumo.gold import RUTA_BD

RAIZ = Path(__file__).resolve().parents[2]


def auditar():
    manifiesto = json.loads((RAIZ / 'datos/entrada/manifiesto.json').read_text(encoding='utf-8'))
    fuentes = []
    for fuente in manifiesto['archivos']:
        ruta = RAIZ / 'datos/entrada' / fuente['archivo']
        actual = hashlib.sha256(ruta.read_bytes()).hexdigest()
        fuentes.append(dict(archivo=fuente['archivo'], filas=fuente['filas'],
                            sha256=actual, coincide_manifiesto=actual == fuente['sha256']))
    with closing(sqlite3.connect(RUTA_BD.resolve().as_uri() + '?mode=ro', uri=True)) as conexion:
        conexion.execute('PRAGMA query_only=ON')
        tablas = [r[0] for r in conexion.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        conteos = {t: conexion.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tablas}
        integridad = conexion.execute('PRAGMA integrity_check').fetchone()[0]
        huerfanos = len(conexion.execute('PRAGMA foreign_key_check').fetchall())
        diferencia = conexion.execute('SELECT SUM(ABS(diferencia)) FROM etl_conciliacion').fetchone()[0]
        clientes = conexion.execute('SELECT COUNT(*),COUNT(DISTINCT id_cliente),SUM(es_actual) FROM dim_cliente').fetchone()
        producto_scd = dict(conexion.execute('SELECT tipo_scd,COUNT(*) FROM etl_cambios_producto GROUP BY tipo_scd'))
        stock = conexion.execute('SELECT MIN(clave_fecha),MAX(clave_fecha),COUNT(DISTINCT clave_fecha) FROM hecho_stock_diario').fetchone()
        ultima = conexion.execute('SELECT id_ejecucion,estado,inicio,fin FROM etl_ejecuciones ORDER BY fin DESC LIMIT 1').fetchone()
        metricas = conexion.execute('SELECT SUM(importe_tras_descuento),COUNT(DISTINCT sistema_origen || char(45) || id_comprobante),SUM(cantidad) FROM hecho_ventas').fetchone()
        reembolso = conexion.execute('SELECT SUM(importe_devuelto) FROM hecho_devoluciones').fetchone()[0]
        vistas = [r[0] for r in conexion.execute("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name")]
    consultas = []
    for pregunta in CONSULTAS_CURADAS:
        sql, resultado, validacion = ejecutar_curada(pregunta)
        consultas.append(dict(pregunta=pregunta, sql=sql.strip(), correcta=validacion.valido,
                              resultado=json.loads(resultado.to_json(orient='records'))))
    _, correcto, _ = ejecutar_curada('¿Cuál es el stock del último corte?')
    sql_erroneo = 'SELECT SUM(stock_disponible) AS stock FROM hecho_stock_diario'
    erroneo, comprobacion = ejecutar_sql_seguro(sql_erroneo)
    control = {
        'tipo': 'Ejemplo deliberado de error semántico; no es una salida real de un modelo',
        'sql_erroneo': sql_erroneo,
        'validacion_estructural_lo_admite': comprobacion.valido,
        'valor_erroneo': int(erroneo.iloc[0]['stock']),
        'stock_correcto_ultimo_corte': int(correcto.iloc[0]['stock']),
        'explicacion': 'Sumar saldos de fechas distintas infla el stock actual. Corregir filtrando al último corte.',
    }
    controles = dict(integridad=integridad == 'ok', sin_huerfanos=huerfanos == 0,
                     conciliacion=diferencia == 0, fuentes=all(f['coincide_manifiesto'] for f in fuentes),
                     consultas_curadas=all(c['correcta'] for c in consultas))
    informe = dict(fecha_auditoria_utc=datetime.now(timezone.utc).isoformat(),
        tipo_datos='sinteticos_academicos', base=str(RUTA_BD.resolve()),
        sha256_bd=hashlib.sha256(RUTA_BD.read_bytes()).hexdigest(),
        controles=controles, conteos=conteos, vistas=vistas, fuentes=fuentes,
        clientes=dict(versiones=clientes[0], identidades=clientes[1], actuales=clientes[2]),
        cambios_producto_por_scd=producto_scd,
        inventario=dict(desde=stock[0], hasta=stock[1], cortes=stock[2]),
        metricas=dict(ventas_tras_descuentos_clp=metricas[0], transacciones=metricas[1], unidades=metricas[2],
                      reembolsos_clp=reembolso, ventas_despues_devoluciones_clp=metricas[0]-reembolso),
        ultima_ejecucion_etl=dict(zip(['id','estado','inicio','fin'], ultima)),
        consultas_referencia=consultas, caso_error_semantico=control,
        ia_real='Revisar ia_local_real.json para la prueba generativa real; esta auditoría solo ejecuta SQL de referencia.')
    destino = RAIZ / 'resultados/evidencias_eft'
    destino.mkdir(parents=True, exist_ok=True)
    prueba_local = destino / 'ia_local_real.json'
    if prueba_local.exists():
        evidencia_local = json.loads(prueba_local.read_text(encoding='utf-8'))
        informe['ia_local'] = dict(modelo=evidencia_local['modelo'],
            casos_reales=len(evidencia_local['casos']),
            valores_conciliados=evidencia_local.get('todos_valores_conciliados', False),
            alcance='Solo conciliación numérica; revisión crítica textual documentada en docs/REVISION_CRITICA_IA_LOCAL.md')
    archivo = destino / 'validacion_tecnica.json'
    archivo.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'archivo': str(archivo), 'controles': controles, 'ia_real': informe['ia_real']}, ensure_ascii=False, indent=2))
    if not all(controles.values()):
        raise SystemExit('Auditoría EFT con controles fallidos; revisar evidencia antes de entregar.')


if __name__ == '__main__':
    auditar()
