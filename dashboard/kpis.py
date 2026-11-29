"""Fichas KPI alineadas con el glosario DAX y la pauta de evaluación."""
from dataclasses import asdict, dataclass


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
        "SUM(FactSales[net_amount_clp])", "FactSales.net_amount_clp + DimDate.AnioRetail", "CLP",
        "≥ año retail anterior", "< 90% del año anterior", "Gerencia Comercial", "Semanal",
        "Resultado", "Muestra el desempeño comercial con períodos semanales comparables."),
    KPI("KPI-02", "Variación interanual de ventas", "Detectar crecimiento o contracción comercial.",
        "(ventas actuales - ventas en fechas retail comparables) / ventas comparables × 100",
        "FactSales + DimDate.FechaComparableAA", "%", "≥ 0%", "≤ -10%", "Gerencia Comercial",
        "Semanal", "Resultado", "Compara la misma semana y día del año retail anterior."),
    KPI("KPI-03", "Variación interanual de devoluciones", "Controlar el crecimiento de eventos de devolución.",
        "(devoluciones actuales - devoluciones comparables) / devoluciones comparables × 100",
        "FactReturns.return_id + DimDate.FechaComparableAA", "%", "≤ 0%", "> 10%",
        "Jefatura de Experiencia de Cliente", "Semanal", "Guardrail",
        "Advierte si las devoluciones aumentan aun cuando las ventas también crecen."),
    KPI("KPI-04", "Stock al cierre mensual", "Mantener inventario disponible para la operación.",
        "SUM(FactInventory[on_hand_units]) en el último snapshot seleccionado",
        "FactInventory.snapshot_date, on_hand_units", "Unidades", "≥ mismo mes del año anterior",
        "< 90% del mismo mes anterior", "Jefatura de Operaciones", "Mensual", "Driver operativo",
        "Compara saldos mensuales sin sumar inventario de distintos cierres."),
    KPI("KPI-05", "Tasa de quiebre de stock", "Reducir posiciones tienda-producto agotadas.",
        "filas con on_hand_units=0 / filas del último snapshot × 100",
        "FactInventory.snapshot_date, store_id, product_id, on_hand_units", "%", "≤ 5%", "> 10%",
        "Jefatura de Operaciones", "Mensual", "Guardrail",
        "Permite priorizar reposición por tienda, producto y categoría."),
]


def catalogo_como_filas():
    return [asdict(kpi) for kpi in CATALOGO_KPI]
