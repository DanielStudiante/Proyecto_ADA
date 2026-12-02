"""
Módulo de Reparto Óptimo de Presupuesto - Algoritmo Voraz Exacto
Proyecto Semestral 2026-B - Subproyecto 2 (Parte 1)

Implementa el algoritmo voraz óptimo basado en cola de prioridad (Max-Heap)
para funciones de utilidad cóncavas y monótonas crecientes.

Complejidad Temporal Teórica:
T(N, B) = O(N + B * log N)
- Construcción inicial del heap (heapify): O(N)
- B asignaciones de presupuesto: B * O(log N) = O(B log N)

Topes por nodo (opcional): si el nodo i declara un tope c_i, se exige x_i <= c_i.
Cuando un nodo alcanza su tope no se reinserta en el heap; si el heap se vacía,
el reparto termina con sum x_i < B. La complejidad sigue siendo O(N + B log N).
"""

import heapq
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from src.core.models import FederatedNode, ConcaveUtilityFunction


@dataclass
class AllocationStepTrace:
    """
    Traza de la asignación de una unidad de presupuesto (solo si record_trace=True).
    Registra la ganancia marginal disponible Delta u_i(x_i) de cada nodo antes de la
    decisión, el nodo extraído del heap y el estado de la asignación después del paso.
    """
    unit: int                              # Número de unidad asignada b (1..B)
    available_gains: Dict[int, float]      # node_id -> Delta u_i(x_i) antes de asignar
    chosen_node_id: int                    # Nodo con mayor ganancia marginal (raíz del heap)
    chosen_gain: float                     # Ganancia marginal obtenida con esta unidad
    new_priority: Optional[float]          # Nueva ganancia reinsertada en el heap (None si alcanzó su tope)
    allocations_after: Dict[int, int]      # Vector x después de asignar la unidad
    budget_used: int                       # Unidades gastadas hasta este paso
    cumulative_utility: float              # sum u_i(x_i) acumulada tras este paso


@dataclass
class AllocationResult:
    """Resultado del reparto de presupuesto."""
    allocations: Dict[int, int]  # Mapeo node_id -> unidades de presupuesto asignadas
    total_utility: float         # Utilidad agregada total sum u_i(x_i)
    heap_operations_count: int   # Contador de operaciones elementales en el heap
    marginal_gains_history: List[float]  # Historial de ganancias marginales asignadas paso a paso
    step_traces: List[AllocationStepTrace] = field(default_factory=list)  # Traza por unidad (opcional)


class GreedyBudgetAllocator:
    """
    Algoritmo voraz óptimo para maximizar sum_{i=1}^N u_i(x_i) sujeto a sum x_i <= B, x_i in N_0
    y, si se declaran, x_i <= c_i (topes por nodo).
    """

    @staticmethod
    def allocate(
        nodes: List[FederatedNode],
        total_budget: int,
        record_trace: bool = False,
        caps: Optional[Dict[int, int]] = None
    ) -> AllocationResult:
        """
        Ejecuta el reparto óptimo de las B unidades de presupuesto entre los N nodos.

        Si record_trace es True, se guarda en step_traces la ganancia marginal disponible
        de cada nodo en cada paso. Esto cuesta O(N) adicional por unidad, por lo que solo
        se usa para documentar casos concretos y se deja desactivado en los benchmarks.

        :param nodes: Lista de nodos participantes (N = len(nodes)).
        :param total_budget: Presupuesto total discreto B (unidades enteras >= 0).
        :param record_trace: Registrar la traza por unidad.
        :param caps: Topes opcionales node_id -> c_i (x_i <= c_i). Nodos sin entrada no tienen tope.
        :return: AllocationResult con las asignaciones y métricas de complejidad.
        """
        if total_budget < 0:
            raise ValueError(f"El presupuesto debe ser no negativo, recibido: {total_budget}")
        caps = caps or {}
        if any(c < 0 for c in caps.values()):
            raise ValueError("Los topes por nodo deben ser no negativos.")

        def has_room(node_id: int, x: int) -> bool:
            """True si el nodo aún puede recibir otra unidad sin superar su tope."""
            return node_id not in caps or x < caps[node_id]

        num_nodes = len(nodes)
        if num_nodes == 0 or total_budget == 0:
            return AllocationResult(
                allocations={node.node_id: 0 for node in nodes},
                total_utility=0.0,
                heap_operations_count=0,
                marginal_gains_history=[]
            )

        # Vector de asignaciones iniciales x_i = 0
        allocations: Dict[int, int] = {node.node_id: 0 for node in nodes}
        heap_operations = 0

        # Construcción inicial de la cola de prioridad (Max-Heap)
        # Python heapq es un Min-Heap por defecto; invertimos el signo de delta para simular Max-Heap
        heap: List[Tuple[float, int, FederatedNode]] = []
        for node in nodes:
            if not has_room(node.node_id, 0):
                continue  # Nodo con tope 0: nunca puede recibir presupuesto
            delta = node.utility_func.marginal_gain(0)
            # Entrada: (-ganancia_marginal, node_id, objeto_nodo)
            heap.append((-delta, node.node_id, node))

        # build_heap (heapify lineal): O(N) operaciones
        heapq.heapify(heap)
        heap_operations += len(heap)

        gains_history: List[float] = []
        step_traces: List[AllocationStepTrace] = []
        cumulative_utility = 0.0  # Solo se usa para la traza

        # Bucle de asignación voraz: se asignan total_budget unidades
        # (o menos, si todos los nodos alcanzan su tope y el heap queda vacío)
        for unit in range(1, total_budget + 1):
            if not heap:
                break

            if record_trace:
                # Ganancia marginal disponible de cada nodo con capacidad (O(N), solo en traza)
                available_gains = {
                    n.node_id: n.utility_func.marginal_gain(allocations[n.node_id])
                    for n in nodes
                    if has_room(n.node_id, allocations[n.node_id])
                }

            # Extraer el nodo con mayor ganancia marginal disponible: O(log N)
            neg_delta, node_id, node = heapq.heappop(heap)
            heap_operations += 1

            best_delta = -neg_delta
            gains_history.append(best_delta)

            # Asignar la unidad de presupuesto al nodo
            allocations[node_id] += 1
            curr_x = allocations[node_id]

            # Reinsertar en el heap con la ganancia actualizada: O(log N),
            # salvo que el nodo haya alcanzado su tope (en ese caso sale definitivamente)
            next_delta: Optional[float] = None
            if has_room(node_id, curr_x):
                next_delta = node.utility_func.marginal_gain(curr_x)
                heapq.heappush(heap, (-next_delta, node_id, node))
                heap_operations += 1

            if record_trace:
                cumulative_utility += best_delta
                step_traces.append(AllocationStepTrace(
                    unit=unit,
                    available_gains=available_gains,
                    chosen_node_id=node_id,
                    chosen_gain=best_delta,
                    new_priority=next_delta,
                    allocations_after=dict(allocations),
                    budget_used=unit,
                    cumulative_utility=cumulative_utility
                ))

        # Calcular la utilidad total final obtenida
        total_utility = sum(
            node.utility_func.evaluate(allocations[node.node_id])
            for node in nodes
        )

        return AllocationResult(
            allocations=allocations,
            total_utility=total_utility,
            heap_operations_count=heap_operations,
            marginal_gains_history=gains_history,
            step_traces=step_traces
        )

