"""
Módulo de Verificación de Restricciones sobre una Ejecución Concreta
Proyecto Semestral 2026-B - Subproyecto 2

Comprueba, sobre el resultado de UNA ejecución (por ejemplo, el caso docente),
que la salida de cada parte respeta las restricciones declaradas en la
formalización (docs/DOCUMENTACION_TEORICA.md, secciones 1.2 y 1.3):

Parte 2 (selección):  A ⊆ V, sin repetidos, |A| <= k, y f(A) reportada = f(A) recalculada.
Parte 1 (reparto):    x_i ∈ N_0, sum x_i <= B, solo se asigna a nodos de A,
                      x_i <= tope_i (si se declaran topes) y utilidad reportada = sum u_i(x_i).

Este módulo trabaja con datos simples (ids y diccionarios), no con las clases de
resultado de cada parte, para que la capa core no dependa de las capas superiores.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from src.core.models import FederatedNode

TOLERANCIA = 1e-9


@dataclass
class CheckResult:
    """Resultado de una comprobación individual."""
    nombre: str        # Identificador corto de la restricción
    descripcion: str   # Restricción formal que se comprueba
    observado: str     # Valor obtenido en la ejecución
    esperado: str      # Condición que debe cumplirse
    cumple: bool


@dataclass
class VerificationReport:
    """Conjunto de comprobaciones de una ejecución."""
    checks: List[CheckResult] = field(default_factory=list)

    @property
    def todas_cumplen(self) -> bool:
        return all(c.cumple for c in self.checks)

    def agregar(self, nombre: str, descripcion: str, observado, esperado, cumple: bool) -> None:
        self.checks.append(CheckResult(nombre, descripcion, str(observado), str(esperado), bool(cumple)))


def verificar_seleccion(
    candidatos: List[FederatedNode],
    seleccionados: List[int],
    k: int,
    utilidad_reportada: Optional[float] = None,
    reporte: Optional[VerificationReport] = None
) -> VerificationReport:
    """
    Verifica las restricciones de la Parte 2 sobre la selección A obtenida.

    :param candidatos: Conjunto V de nodos candidatos.
    :param seleccionados: Lista de node_id elegidos (A).
    :param k: Cupo máximo declarado.
    :param utilidad_reportada: f(A) que reportó el algoritmo (opcional).
    """
    reporte = reporte or VerificationReport()
    ids_v = {n.node_id for n in candidatos}
    set_a = set(seleccionados)

    reporte.agregar(
        "P2_subconjunto", "A ⊆ V (todo nodo elegido es candidato)",
        sorted(set_a - ids_v) or "ninguno fuera de V", "ninguno fuera de V",
        set_a <= ids_v
    )
    reporte.agregar(
        "P2_sin_repetidos", "Cada nodo se elige a lo sumo una vez",
        len(seleccionados) - len(set_a), "0 repetidos",
        len(seleccionados) == len(set_a)
    )
    reporte.agregar(
        "P2_cardinalidad", "|A| <= k",
        f"|A| = {len(set_a)}", f"<= {k}",
        len(set_a) <= k
    )

    if utilidad_reportada is not None:
        mascara = 0
        for n in candidatos:
            if n.node_id in set_a:
                mascara |= n.coverage_mask
        f_recalculada = mascara.bit_count()
        reporte.agregar(
            "P2_utilidad", "f(A) reportada = |∪_{i∈A} S_i| recalculada",
            utilidad_reportada, f_recalculada,
            abs(utilidad_reportada - f_recalculada) <= TOLERANCIA
        )
    return reporte


def verificar_reparto(
    nodos_participantes: List[FederatedNode],
    asignaciones: Dict[int, int],
    presupuesto_total: int,
    utilidad_reportada: Optional[float] = None,
    topes: Optional[Dict[int, int]] = None,
    reporte: Optional[VerificationReport] = None
) -> VerificationReport:
    """
    Verifica las restricciones de la Parte 1 sobre el vector de asignación x.

    :param nodos_participantes: Nodos entre los que se repartió (los seleccionados).
    :param asignaciones: node_id -> x_i.
    :param presupuesto_total: B.
    :param utilidad_reportada: sum u_i(x_i) que reportó el algoritmo (opcional).
    :param topes: node_id -> tope máximo de unidades por nodo, si la instancia los declara.
    """
    reporte = reporte or VerificationReport()
    ids_participantes = {n.node_id for n in nodos_participantes}

    no_enteros_o_negativos = [i for i, x in asignaciones.items() if not isinstance(x, int) or x < 0]
    reporte.agregar(
        "P1_dominio", "x_i ∈ N_0 (enteros no negativos)",
        no_enteros_o_negativos or "todos válidos", "todos válidos",
        not no_enteros_o_negativos
    )

    suma = sum(asignaciones.values())
    reporte.agregar(
        "P1_presupuesto", "Σ x_i <= B",
        f"Σ x_i = {suma}", f"<= {presupuesto_total}",
        suma <= presupuesto_total
    )

    fuera = sorted(i for i, x in asignaciones.items() if x > 0 and i not in ids_participantes)
    reporte.agregar(
        "P1_solo_seleccionados", "Solo reciben presupuesto los nodos seleccionados",
        fuera or "ninguno fuera de A", "ninguno fuera de A",
        not fuera
    )

    if topes is not None:
        excedidos = sorted(i for i, x in asignaciones.items() if i in topes and x > topes[i])
        reporte.agregar(
            "P1_topes", "x_i <= tope_i para cada nodo con tope declarado",
            excedidos or "ninguno excedido", "ninguno excedido",
            not excedidos
        )

    if utilidad_reportada is not None and no_enteros_o_negativos:
        # u_i solo está definida en N_0: no se puede recalcular con asignaciones inválidas
        reporte.agregar(
            "P1_utilidad", "Utilidad reportada = Σ u_i(x_i) recalculada",
            utilidad_reportada, "no evaluable (x fuera de N_0)", False
        )
    elif utilidad_reportada is not None:
        u_recalculada = sum(
            n.utility_func.evaluate(asignaciones.get(n.node_id, 0))
            for n in nodos_participantes
        )
        reporte.agregar(
            "P1_utilidad", "Utilidad reportada = Σ u_i(x_i) recalculada",
            f"{utilidad_reportada:.6f}", f"{u_recalculada:.6f}",
            abs(utilidad_reportada - u_recalculada) <= 1e-6
        )
    return reporte
