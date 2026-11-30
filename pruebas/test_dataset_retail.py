"""Contrato del generador: cobertura, reproducibilidad y balance de existencias."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import shutil
import tempfile
import unittest

import pandas as pd

from src.mantenimiento.generar_dataset_retail import generar


class PruebasDatasetRetail(unittest.TestCase):
    def test_generacion_reproducible_y_coherente(self):
        original = Path(__file__).resolve().parents[1] / "datos" / "entrada"
        with tempfile.TemporaryDirectory() as temporal:
            raiz = Path(temporal)
            entrada = raiz / "datos" / "entrada"
            entrada.mkdir(parents=True)
            for nombre in ("productos", "clientes", "sucursales", "cambios_cliente", "cambios_producto"):
                shutil.copy2(original / f"{nombre}.csv", entrada)
            args = dict(inicio="2024-01-01", fin="2024-01-31", productos=3,
                        tiendas=2, clientes=10, tickets_dia=5)
            with redirect_stdout(io.StringIO()):
                primero = generar(raiz, **args)
                segundo = generar(raiz, **args)
            self.assertEqual(primero, segundo)
            stock = pd.read_csv(entrada / "stock_diario.csv")
            self.assertEqual(len(stock), 31 * 3 * 2)
            self.assertEqual(stock.fecha_stock.nunique(), 31)
            self.assertEqual(stock.groupby("fecha_stock").size().unique().tolist(), [6])
            self.assertFalse(stock.duplicated(["fecha_stock", "codigo_producto", "codigo_sucursal"]).any())
            self.assertTrue(stock.stock_fisico.ge(stock.stock_reservado).all())
            balance = primero["balance_stock"]
            self.assertEqual(balance["inicial"] + balance["recepciones"] + balance["devoluciones"]
                             - balance["ventas"], balance["final"])
            ventas = pd.read_csv(entrada / "ventas.csv")
            devoluciones = pd.read_csv(entrada / "devoluciones.csv")
            claves = ["sistema_origen", "id_comprobante", "numero_linea"]
            unido = devoluciones.merge(ventas, on=claves, validate="many_to_one")
            self.assertEqual(len(unido), len(devoluciones))
            self.assertTrue(unido.fecha_devolucion.gt(unido.fecha_venta).all())
            self.assertTrue(unido.fecha_devolucion.le(args["fin"]).all())
            self.assertTrue(unido.cantidad_devuelta.le(unido.cantidad).all())
