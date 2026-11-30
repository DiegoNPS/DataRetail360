"""Regenera fuentes sintéticas pequeñas y coherentes; no escribe Silver ni Gold."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import timedelta
import json
from pathlib import Path
import random
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd

from ..comun.utilidades import huella_archivo, importe_con_descuento, importe_proporcional


def generar(raiz, inicio="2024-01-01", fin="2026-10-30", productos=100,
            tiendas=5, clientes=500, tickets_dia=20, semilla=360):
    """Conserva maestros seleccionados y simula ventas, retornos y cierres diarios.

    Los retornos reingresan al stock físico de su tienda. Las recepciones
    periódicas y las extraordinarias evitan vender cantidades inexistentes.
    El stock de los canales digitales no se simula en el hecho de tiendas.
    """
    raiz = Path(raiz)
    entrada = raiz / "datos" / "entrada"
    fechas = pd.date_range(inicio, fin, freq="D")
    if fechas.empty or min(productos, tiendas, clientes, tickets_dia) < 1:
        raise ValueError("Período y tamaños deben ser positivos")
    rng = random.Random(semilla)
    leer = lambda nombre: pd.read_csv(entrada / f"{nombre}.csv", dtype=str, keep_default_na=False)
    p = leer("productos").sort_values("codigo_producto").head(productos)
    suc = leer("sucursales")
    t = suc[suc.canal.eq("Tienda")].sort_values("codigo_sucursal").head(tiendas)
    s = pd.concat([t, suc[suc.canal.ne("Tienda")]], ignore_index=True)
    c = leer("clientes").sort_values("id_cliente").head(clientes)
    if len(p) != productos or len(t) != tiendas or len(c) != clientes:
        raise ValueError("Los maestros no contienen la cantidad solicitada")
    if c.vigente_desde.gt(inicio).any():
        raise ValueError("Hay clientes todavía no vigentes al inicio")
    cp = leer("cambios_producto")
    cc = leer("cambios_cliente")
    maestros = {
        "productos": p, "sucursales": s, "clientes": c,
        "cambios_producto": cp[cp.codigo_producto.isin(p.codigo_producto) & cp.fecha_efectiva.le(fin)],
        "cambios_cliente": cc[cc.id_cliente.isin(c.id_cliente) & cc.fecha_efectiva.le(fin)],
    }
    registros_p = list(p.itertuples(index=False))
    registros_s = list(s.itertuples(index=False))
    ids_clientes = list(c.id_cliente)
    fisicas = set(t.codigo_sucursal)
    posiciones = [(pr, ti) for pr in registros_p for ti in t.codigo_sucursal]
    saldo = {(pr.codigo_producto, ti): rng.randint(0, 15) for pr, ti in posiciones}
    inicial = sum(saldo.values())
    pendientes = defaultdict(list)
    ventas, devoluciones = [], []
    recepciones_total = ventas_fisicas = retornos_fisicos = 0
    numero_ticket = 0
    salidas = raiz / "resultados"
    salidas.mkdir(exist_ok=True)
    respaldo = salidas / "fuentes_antes_dataset_pequeno.zip"
    if not respaldo.exists():
        with ZipFile(respaldo, "w", ZIP_DEFLATED) as archivo:
            for ruta in sorted(entrada.iterdir()):
                if ruta.is_file():
                    archivo.write(ruta, ruta.name)
    with tempfile.TemporaryDirectory(prefix="retail_", dir=salidas) as temporal:
        destino = Path(temporal)
        stock_ruta = destino / "stock_diario.csv"
        filas_stock = 0
        for dia, fecha in enumerate(fechas):
            texto_fecha = fecha.strftime("%Y-%m-%d")
            for pr, ti in posiciones:
                clave = (pr.codigo_producto, ti)
                fase = int(pr.codigo_producto[1:]) + int(ti[1:])
                if (dia + fase) % 14 == 0:
                    objetivo = (2 + fase % 13 + (fecha.year - fechas[0].year) * 2
                                + (3 if fecha.month in (11, 12) else 0)
                                + (dia // 14 + fase) % 5 - 2)
                    recepcion = max(0, objetivo - saldo[clave])
                    saldo[clave] += recepcion
                    recepciones_total += recepcion
            for retorno, clave in pendientes.pop(texto_fecha, []):
                devoluciones.append(retorno)
                if clave[1] in fisicas:
                    saldo[clave] += retorno["cantidad_devuelta"]
                    retornos_fisicos += retorno["cantidad_devuelta"]
            # Estacionalidad semanal/anual y crecimiento entre años.
            factor = (1.25 if fecha.weekday() >= 5 else 1.0)
            factor *= (1.3 if fecha.month in (11, 12) else 0.9 if fecha.month == 2 else 1.0)
            factor *= 1 + (fecha.year - fechas[0].year) * 0.08
            cantidad_tickets = max(1, round(tickets_dia * factor) + rng.randint(-3, 3))
            for _ in range(cantidad_tickets):
                numero_ticket += 1
                comprobante = f"V{numero_ticket:07d}"
                sucursal = rng.choice(registros_s)
                cliente = rng.choice(ids_clientes)
                origen = "POS" if sucursal.canal == "Tienda" else "ECOM"
                for linea, pr in enumerate(rng.sample(registros_p, min(len(registros_p), rng.randint(1, 3))), 1):
                    cantidad = rng.randint(1, 3)
                    precio = int(float(pr.precio_lista))
                    descuento = rng.choice([0, 0, 0, 5, 10, 15])
                    bruto = cantidad * precio
                    neto = importe_con_descuento(bruto, descuento)
                    clave = (pr.codigo_producto, sucursal.codigo_sucursal)
                    if sucursal.canal == "Tienda":
                        entrega = max(0, cantidad - saldo[clave])
                        recepciones_total += entrega
                        saldo[clave] += entrega - cantidad
                        ventas_fisicas += cantidad
                    ventas.append(dict(sistema_origen=origen, id_comprobante=comprobante,
                        numero_linea=linea, fecha_venta=texto_fecha, id_cliente=cliente,
                        codigo_producto=pr.codigo_producto, codigo_sucursal=sucursal.codigo_sucursal,
                        cantidad=cantidad, precio_unitario=precio, porcentaje_descuento=descuento,
                        importe_bruto=bruto, importe_tras_descuento=neto, estado="VALIDA"))
                    if rng.random() < 0.045:
                        fecha_retorno = fecha + timedelta(days=rng.randint(1, 21))
                        if fecha_retorno <= fechas[-1]:
                            retorno = dict(id_devolucion=f"D{numero_ticket:07d}-{linea}",
                                sistema_origen=origen, id_comprobante=comprobante, numero_linea=linea,
                                fecha_devolucion=fecha_retorno.strftime("%Y-%m-%d"),
                                cantidad_devuelta=1, importe_devuelto=importe_proporcional(neto, 1, cantidad),
                                motivo="No informado")
                            pendientes[retorno["fecha_devolucion"]].append((retorno, clave))
            cierres = []
            for pr, ti in posiciones:
                fisico = saldo[(pr.codigo_producto, ti)]
                fase = int(pr.codigo_producto[1:]) + int(ti[1:])
                reservado = min(fisico, (dia + fase) % 3)
                cierres.append(dict(fecha_stock=texto_fecha, codigo_producto=pr.codigo_producto,
                    codigo_sucursal=ti, stock_fisico=fisico, stock_reservado=reservado,
                    stock_en_transito=10 if (dia + fase + 1) % 14 == 0 else 0,
                    costo_unitario=int(float(pr.costo_unitario))))
            pd.DataFrame(cierres).to_csv(stock_ruta, mode="w" if dia == 0 else "a",
                header=dia == 0, index=False, encoding="utf-8")
            filas_stock += len(cierres)
        assert inicial + recepciones_total + retornos_fisicos - ventas_fisicas == sum(saldo.values())
        for nombre, datos in {**maestros, "ventas": pd.DataFrame(ventas),
                               "devoluciones": pd.DataFrame(devoluciones)}.items():
            datos.to_csv(destino / f"{nombre}.csv", index=False, encoding="utf-8")
        manifiesto = dict(datos_sinteticos=True, semilla=semilla,
            periodo=[inicio, fin], version_datos="360-retail-pequeno-v1",
            comprobantes_solicitados=numero_ticket, archivos=[],
            nota_stock="Cierres diarios continuos; físico = saldo previo + recepciones + retornos - ventas. Solo tiendas físicas.",
            configuracion=dict(productos=productos, tiendas=tiendas, clientes=clientes, tickets_dia=tickets_dia),
            balance_stock=dict(inicial=inicial, recepciones=recepciones_total,
                devoluciones=retornos_fisicos, ventas=ventas_fisicas, final=sum(saldo.values())))
        for ruta in sorted(destino.glob("*.csv")):
            filas = filas_stock if ruta.name == "stock_diario.csv" else len(pd.read_csv(ruta))
            manifiesto["archivos"].append(dict(archivo=ruta.name, filas=filas, sha256=huella_archivo(ruta)))
        (destino / "manifiesto.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for ruta in destino.iterdir():
            ruta.replace(entrada / ruta.name)
    print(json.dumps(manifiesto, ensure_ascii=False, indent=2))
    return manifiesto


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inicio", default="2024-01-01")
    parser.add_argument("--fin", default="2026-10-30")
    args = parser.parse_args()
    generar(Path(__file__).resolve().parents[2], inicio=args.inicio, fin=args.fin)
