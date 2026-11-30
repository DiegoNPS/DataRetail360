"""El contrato común no escribe Gold ni crea bases vacías por errores de ruta."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from src.consumo.gold import abrir_gold, leer_tabla


class PruebasConsumoGold(unittest.TestCase):
    def test_lectura_tipificada_y_conexion_cerrada(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / 'gold con espacios.sqlite'
            with closing(sqlite3.connect(ruta)) as conn:
                conn.execute('CREATE TABLE dim_producto (clave_producto INTEGER, codigo_producto TEXT, nombre_producto TEXT, categoria TEXT)')
                conn.execute("INSERT INTO dim_producto VALUES (3, 'SKU-3', 'Producto', 'Categoría')")
                conn.commit()
            producto = leer_tabla('DimProduct', ruta)
            self.assertEqual(producto.to_dict('records'), [{'product_id': 3, 'sku': 'SKU-3', 'name': 'Producto', 'category': 'Categoría'}])
            ruta.unlink()  # Windows no permite borrarlo si el lector dejó abierto el archivo.

    def test_conexion_rechaza_escritura(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / 'gold.sqlite'
            with closing(sqlite3.connect(ruta)) as conn:
                conn.execute('CREATE TABLE ejemplo (id INTEGER)')
                conn.commit()
            with closing(abrir_gold(ruta)) as conn:
                with self.assertRaises(sqlite3.OperationalError):
                    conn.execute('INSERT INTO ejemplo VALUES (1)')

    def test_ruta_inexistente_no_crea_una_base(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / 'no_existe.sqlite'
            with self.assertRaises(FileNotFoundError):
                abrir_gold(ruta)
            self.assertFalse(ruta.exists())

    def test_solo_admite_entidades_del_contrato(self):
        with self.assertRaises(ValueError):
            leer_tabla('sqlite_master')
        with self.assertRaises(ValueError):
            leer_tabla('DimProduct; DROP TABLE dim_producto')


if __name__ == '__main__':
    unittest.main()
