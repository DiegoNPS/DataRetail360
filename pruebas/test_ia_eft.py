"""Pruebas de límites, errores y validación IA sin utilizar una clave real."""
import json
from pathlib import Path
import urllib.error
import unittest
from unittest.mock import patch

from dashboard.nlq import (
    ConsultaSQL, ErrorConsultaIA, catalogo_sql, _solicitar_local,
    ejecutar_curada, ejecutar_sql_seguro, generar_sql, CONSULTAS_CURADAS,
)
from dashboard.datos import stock_diario


class PruebasIAEFT(unittest.TestCase):
    def test_errores_no_exponen_el_mensaje_original(self):
        for error, codigo in [(TimeoutError('dato-privado'), 'TIEMPO_LOCAL'),
                              (urllib.error.URLError('dato-privado'), 'OLLAMA_NO_DISPONIBLE')]:
            with patch('urllib.request.build_opener') as constructor:
                constructor.return_value.open.side_effect = error
                with self.assertRaises(ErrorConsultaIA) as capturado:
                    _solicitar_local('/api/generate', {})
                self.assertEqual(capturado.exception.codigo, codigo)
                self.assertNotIn('dato-privado', str(capturado.exception))

    def test_cliente_limita_espera_y_no_reintenta(self):
        with patch('dashboard.nlq._solicitar_local') as solicitud:
            propuesta = ConsultaSQL(sql='SELECT SUM(cantidad) FROM hecho_ventas', explicacion='Unidades vendidas')
            solicitud.return_value = {'response': propuesta.model_dump_json()}
            resultado = generar_sql('Unidades vendidas', model='modelo-prueba')
            self.assertEqual(resultado, propuesta)
            solicitud.assert_called_once()
            parametros = solicitud.call_args.args[1]
            self.assertFalse(parametros['stream'])
            self.assertIn('anio_retail', parametros['system'])
            self.assertNotIn('correo_normalizado', parametros['system'])
            self.assertEqual(parametros['model'], 'modelo-prueba')

    def test_catalogo_usa_columnas_reales_sin_datos_personales(self):
        catalogo = catalogo_sql()
        self.assertIn('stock_disponible', catalogo)
        self.assertIn('fecha_comparable_aa', catalogo)
        self.assertNotIn('dim_cliente(', catalogo)
        self.assertNotIn('correo_normalizado', catalogo)

    def test_pregunta_stock_no_se_confunde_con_solo_fecha(self):
        with patch('dashboard.nlq._solicitar_local') as solicitud:
            solicitud.return_value = {'response': ConsultaSQL(sql='SELECT SUM(stock_disponible) FROM hecho_stock_diario', explicacion='Stock').model_dump_json()}
            generar_sql('cuanto es el ultimo stock de corte?')
            self.assertIn('CANTIDAD', solicitud.call_args.args[1]['prompt'])
            generar_sql('¿Cuál es la fecha del último stock?')
            self.assertNotIn('CANTIDAD', solicitud.call_args.args[1]['prompt'])

    def test_sql_costoso_se_interrumpe(self):
        _, validacion = ejecutar_sql_seguro(
            'SELECT COUNT(*) FROM hecho_stock_diario a CROSS JOIN hecho_stock_diario b', tiempo_max=0.001)
        self.assertFalse(validacion.valido)
        self.assertIn('tiempo', ' '.join(validacion.mensajes))

    def test_sql_no_lee_auditoria_por_tabla_oculta_con_coma(self):
        _, validacion = ejecutar_sql_seguro('SELECT x.* FROM hecho_ventas v, etl_fuentes x LIMIT 1')
        self.assertFalse(validacion.valido)

    def test_consultas_curadas_siguen_conciliando(self):
        for pregunta in CONSULTAS_CURADAS:
            _, resultado, validacion = ejecutar_curada(pregunta)
            self.assertTrue(validacion.valido, pregunta)
            self.assertFalse(resultado.empty)
        _, resultado, _ = ejecutar_curada('¿Cuál es el stock del último corte?')
        self.assertEqual(int(resultado.iloc[0]['stock']), 5417)
        self.assertEqual(int(resultado.iloc[0]['posiciones_sin_stock']), 4)

    def test_stock_filtrado_conserva_corte_anterior_real(self):
        datos = stock_diario(2025, meses=[1, 3])
        marzo = stock_diario(2025, meses=[3])
        self.assertEqual(datos['serie'].iloc[-1].variacion_corte, datos['variacion_corte'])
        primero = datos['serie'].loc[datos['serie'].fecha_corte.dt.month.eq(3)].iloc[0]
        self.assertEqual(primero.variacion_corte, marzo['serie'].iloc[0].variacion_corte)
        self.assertEqual(len(stock_diario(2026)['quiebres']), 4)

    def test_interfaz_muestra_error_y_conserva_resultado(self):
        from streamlit.testing.v1 import AppTest
        ruta = Path(__file__).resolve().parents[1] / 'dashboard/app.py'
        app = AppTest.from_file(str(ruta), default_timeout=90).run()
        self.assertFalse(app.exception)
        with patch('dashboard.nlq.modelos_locales', return_value=['modelo-prueba']):
            app.radio[0].set_value('IA local gratuita (Ollama)').run()
        app.text_input(key='pregunta_ia').set_value('¿Cuál es el stock del último corte?')
        with patch('dashboard.nlq.modelos_locales', return_value=['modelo-prueba']), patch('dashboard.nlq.generar_sql', side_effect=ErrorConsultaIA('TIEMPO_LOCAL', 'Tiempo agotado')):
            next(b for b in app.button if b.label == 'Generar, validar y ejecutar').click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any('TIEMPO_LOCAL' in e.value for e in app.error))
        propuesta = ConsultaSQL(sql=CONSULTAS_CURADAS['¿Cuál es el stock del último corte?'], explicacion='Stock al último corte')
        with patch('dashboard.nlq.modelos_locales', return_value=['modelo-prueba']), patch('dashboard.nlq.generar_sql', return_value=propuesta):
            next(b for b in app.button if b.label == 'Generar, validar y ejecutar').click().run()
        self.assertFalse(app.exception)
        evidencia = app.session_state['resultado_ia']
        self.assertEqual(evidencia['resultado'][0]['stock'], 5417)
        self.assertNotIn('clave-ficticia', json.dumps(evidencia))
        with patch('dashboard.nlq.modelos_locales', return_value=['modelo-prueba']):
            app.checkbox(key='revision_negocio_ia').set_value(True).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['resultado_ia'], evidencia)


if __name__ == '__main__':
    unittest.main()
