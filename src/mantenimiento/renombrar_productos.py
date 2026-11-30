"""Aplica nombres comerciales ficticios al catálogo sintético y su historial."""
import json
from pathlib import Path
import shutil

import pandas as pd

from ..comun.utilidades import huella_archivo


FAMILIAS = {
    "Computacion": ("Notebook profesional Atlas 14", "Monitor empresarial Vision 27", "Estación de trabajo Nova Compact"),
    "Electrodomesticos": ("Lavadora automática Aqua 9 kg", "Refrigerador Polar No Frost", "Aspiradora inalámbrica Aero Plus"),
    "Cables": ("Kit de cableado estructurado Nexus", "Kit de conexión audiovisual Link Pro", "Sistema de conectividad óptica Fiber Plus"),
    "Telefonia": ("Smartphone Orion 128 GB", "Smartphone Vega 256 GB", "Teléfono empresarial Connect Pro"),
    "Cocina": ("Batería de cocina Acero Premium", "Robot de cocina Chef Pro", "Set de utensilios Gourmet Integral"),
    "Fundas": ("Maletín técnico Protect Pro", "Estuche de transporte Armor Plus", "Funda de protección integral Shield"),
    "Audio": ("Sistema de audio Sonora Studio", "Auriculares profesionales Acústica Pro", "Barra de sonido Cinema Surround"),
    "Muebles": ("Escritorio ejecutivo Urban", "Silla ergonómica Office Pro", "Estantería modular Habitat"),
    "Perifericos": ("Kit de periféricos inalámbricos Precision", "Teclado mecánico profesional Core", "Estación de conexión universal Dock Pro"),
}


def renombrar(raiz):
    raiz = Path(raiz)
    entrada = raiz / "datos/entrada"
    productos = pd.read_csv(entrada / "productos.csv", dtype=str, keep_default_na=False)
    cambios = pd.read_csv(entrada / "cambios_producto.csv", dtype=str, keep_default_na=False)
    respaldo = raiz / "resultados/catalogo_antes_renombrar"
    respaldo.mkdir(parents=True, exist_ok=True)
    for archivo in ("productos.csv", "cambios_producto.csv", "manifiesto.json"):
        if not (respaldo / archivo).exists():
            shutil.copy2(entrada / archivo, respaldo / archivo)
    vigentes = productos.set_index("codigo_producto").subcategoria.to_dict()
    for cambio in cambios.sort_values("fecha_efectiva").itertuples():
        if cambio.tipo_cambio == "cambio_categoria":
            vigentes[cambio.codigo_producto] = cambio.nueva_subcategoria
    nombres = {}
    for codigo in productos.codigo_producto:
        numero = int(codigo[1:])
        opciones = FAMILIAS[vigentes[codigo]]
        nombres[codigo] = f"{opciones[(numero - 1) % len(opciones)]} Serie {100 + numero}"
    productos["nombre_producto"] = productos.codigo_producto.map(nombres)
    correcciones = cambios.tipo_cambio.eq("correccion_nombre")
    cambios.loc[correcciones, "nuevo_nombre"] = cambios.loc[correcciones, "codigo_producto"].map(nombres)
    # Conserva la demostración SCD 1: la corrección estandariza la designación de serie.
    con_correccion = productos.codigo_producto.isin(cambios.loc[correcciones, "codigo_producto"])
    productos.loc[con_correccion, "nombre_producto"] = productos.loc[con_correccion, "nombre_producto"].str.replace(" Serie ", " ", regex=False)
    productos.to_csv(entrada / "productos.csv", index=False, encoding="utf-8")
    cambios.to_csv(entrada / "cambios_producto.csv", index=False, encoding="utf-8")
    manifiesto = json.loads((entrada / "manifiesto.json").read_text(encoding="utf-8"))
    for registro in manifiesto["archivos"]:
        if registro["archivo"] in ("productos.csv", "cambios_producto.csv"):
            registro["sha256"] = huella_archivo(entrada / registro["archivo"])
    manifiesto["nota_catalogo"] = "Nombres comerciales ficticios, únicos por SKU y alineados con la subcategoría vigente; códigos, importes y movimientos conservados."
    (entrada / "manifiesto.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Catálogo actualizado: {len(nombres)} productos. Ejemplos:")
    for codigo in ("P00001", "P00002", "P00041", "P00058", "P00082"):
        if codigo in nombres:
            print(codigo, nombres[codigo])


if __name__ == "__main__":
    renombrar(Path(__file__).resolve().parents[2])
