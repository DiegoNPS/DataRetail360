"""Fichas KPI alineadas con el glosario DAX y la pauta de evaluación."""
from dataclasses import asdict, dataclass

CRECIMIENTO_META_VENTAS = 0.15


@dataclass(frozen=True)
class KPI:
    id: str
    nombre: str
    objetivo_negocio: str
    formula: str
    fuente: str
    unidad: str
    meta: str
    alerta: str
    dueno: str
    frecuencia: str
    tipo: str
    utilidad: str


CATALOGO_KPI = [
    KPI("KPI-01", "Ventas del año retail", "Medir el importe vendido en el período comercial.",
        "SUM(hecho_ventas.importe_tras_descuento)", "hecho_ventas + dim_fecha", "CLP",
        "≥ 115% de las ventas del período retail comparable del año anterior (+15%)",
        "Ventas actuales por debajo de la meta de crecimiento del 15%", "Gerencia Comercial", "Semanal",
        "Resultado", "Muestra el desempeño comercial con períodos semanales comparables."),
    KPI("KPI-02", "Variación interanual de ventas", "Detectar crecimiento o contracción comercial.",
        "(ventas actuales - ventas en fechas retail comparables) / ventas comparables × 100",
        "hecho_ventas + dim_fecha (fecha retail comparable)", "%", "≥ 15%", "< 15%", "Gerencia Comercial",
        "Semanal", "Resultado", "Compara la misma semana y día del año retail anterior."),
    KPI("KPI-03", "Variación interanual de devoluciones", "Controlar el crecimiento de eventos de devolución.",
        "(devoluciones actuales - devoluciones comparables) / devoluciones comparables × 100",
        "hecho_devoluciones.id_devolucion + dim_fecha", "%", "≤ 0%", "> 10%",
        "Jefatura de Experiencia de Cliente", "Semanal", "Guardrail",
        "Advierte si las devoluciones aumentan aun cuando las ventas también crecen."),
    KPI("KPI-04", "Stock al último corte diario", "Mantener inventario disponible para la operación.",
        "SUM(hecho_stock_diario.stock_disponible) en la última clave_fecha seleccionada",
        "hecho_stock_diario + dim_fecha", "Unidades", "≥ misma fecha del año anterior",
        "< 90% de la fecha comparable", "Jefatura de Operaciones", "Diaria", "Driver operativo",
        "Compara snapshots diarios sin sumar inventario de fechas distintas."),
    KPI("KPI-05", "Tasa de quiebre de stock", "Reducir posiciones tienda-producto agotadas.",
        "filas con stock_disponible=0 / filas del último snapshot × 100",
        "hecho_stock_diario + dim_fecha + dim_producto + dim_sucursal_canal", "%", "≤ 5%", "> 10%",
        "Jefatura de Operaciones", "Diaria", "Guardrail",
        "Permite priorizar reposición por tienda, producto y categoría."),
    KPI("KPI-06", "Ticket promedio", "Medir el importe medio vendido por transacción.",
        "SUM(hecho_ventas.importe_tras_descuento) / COUNT(DISTINCT sistema_origen || '-' || id_comprobante)",
        "hecho_ventas + dim_fecha", "CLP por transacción", "Meta académica propuesta: ≥ ticket del período comparable del año anterior",
        "Alerta académica propuesta: < 90% del ticket comparable; requiere base anterior positiva", "Gerencia Comercial", "Semanal", "Resultado",
        "Complementa las ventas totales al distinguir el importe medio del volumen de transacciones; ya se muestra en el resumen ejecutivo."),
]


def catalogo_como_filas():
    return [asdict(kpi) for kpi in CATALOGO_KPI]
