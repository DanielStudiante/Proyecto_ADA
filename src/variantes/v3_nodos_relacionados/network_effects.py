"""
Variante 3: Nodos Relacionados entre Sí en un Grafo G
Proyecto Semestral 2026-B - Subproyecto 2

Modela la interdependencia entre nodos conectados por un grafo de red G = (V, E):
1. Caso Aditivo (Sinergia):
   u_i(x) = u_i(x_i) + gamma * sum_{j in N(i)} h(x_j) con h concava y creciente.
   Demostración de que la utilidad total se preserva separable y cóncava:
   sum_i [u_i(x_i) + gamma deg(i) h(x_i)] -> Algoritmo Voraz ÓPTIMO.

2. Caso Competitivo (Interferencia / Congestión):
   u_i(x) = u_i(x_i) * (1 - gamma * sum_{j in N(i)} x_j / B).
   Contraejemplo computable que demuestra que el voraz clásico falla.
   Heurística Voraz Penalizada por Impacto Marginal Neto con costo O(B * (N + |E|)).
"""

import itertools
import math
from typing import List, Dict, Tuple, Set
from dataclasses import dataclass
from src.core.models import FederatedNode, NetworkGraph, ConcaveUtilityFunction
from src.parte1_reparto.greedy_budget import GreedyBudgetAllocator


def h_sinergia(x: int) -> float:
    """
    Función de sinergia del caso aditivo: h(x) = sqrt(x).
    Cumple h(0) = 0, es creciente y cóncava en los enteros (sus incrementos
    sqrt(x+1) - sqrt(x) son decrecientes).
    """
    return math.sqrt(x)


class AdditiveEffectiveUtility:
    """
    Utilidad efectiva del caso aditivo: w_i(x) = u_i(x) + gamma * deg(i) * h(x).
    Tiene la misma interfaz (evaluate / marginal_gain) que ConcaveUtilityFunction,
    por lo que el reparto voraz de la Parte 1 la usa sin cambios.
    """

    def __init__(self, base: ConcaveUtilityFunction, gamma: float, degree: int):
        self.base = base
        self.weight = gamma * degree  # gamma * deg(i) >= 0

    def evaluate(self, x: int) -> float:
        return self.base.evaluate(x) + self.weight * h_sinergia(x)

    def marginal_gain(self, current_x: int) -> float:
        return self.evaluate(current_x + 1) - self.evaluate(current_x)


@dataclass
class NetworkEffectResult:
    """Resultado del reparto bajo efectos de red."""
    mode: str  # 'additive' o 'competitive'
    allocations: Dict[int, int]
    total_system_utility: float
    is_exact_optimal: bool
    optimal_utility: float = 0.0
    counterexample_detected: bool = False


class NetworkEffectsModeler:
    """
    Modelador de efectos de red para el reparto de presupuesto.
    """

    # -----------------------------------------------------------------
    # 1. CASO ADITIVO (Sinergia Vecinal)
    # -----------------------------------------------------------------
    @staticmethod
    def solve_additive_case(
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float = 0.2
    ) -> NetworkEffectResult:
        """
        Resuelve el caso aditivo exactamente demostrando que se reduce a una suma
        separable de funciones cóncavas efectivas:
        w_i(x_i) = u_i(x_i) + gamma * deg(i) * h(x_i).
        
        :param nodes: Lista de nodos participantes.
        :param graph: Grafo de interconexión G.
        :param total_budget: Presupuesto total B.
        :param gamma: Coeficiente de sinergia cooperativa (>= 0).
        :return: NetworkEffectResult.
        """
        if gamma < 0:
            raise ValueError("El coeficiente de sinergia gamma debe ser >= 0.")

        # Nodos virtuales con la utilidad efectiva w_i(x) = u_i(x) + gamma * deg(i) * h(x),
        # con h(x) = sqrt(x) (ver h_sinergia)
        virtual_nodes: List[FederatedNode] = []
        for node in nodes:
            effective_func = AdditiveEffectiveUtility(
                base=node.utility_func,
                gamma=gamma,
                degree=graph.degree(node.node_id)
            )
            virtual_nodes.append(FederatedNode(
                node_id=node.node_id,
                utility_func=effective_func,
                coverage_mask=node.coverage_mask
            ))

        # Como cada w_i es cóncava y creciente y U_total = sum_i w_i(x_i) es separable,
        # el algoritmo voraz de la Parte 1 es óptimo.
        alloc_res = GreedyBudgetAllocator.allocate(virtual_nodes, total_budget)

        # La utilidad reportada se calcula con la fórmula original (doble suma sobre vecinos),
        # no con w_i, para que sirva también como comprobación de la reducción.
        system_utility = NetworkEffectsModeler.evaluate_additive_utility(
            nodes, graph, alloc_res.allocations, gamma
        )

        return NetworkEffectResult(
            mode="additive",
            allocations=alloc_res.allocations,
            total_system_utility=system_utility,
            is_exact_optimal=True,
            optimal_utility=system_utility
        )

    @staticmethod
    def evaluate_additive_utility(
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        allocations: Dict[int, int],
        gamma: float
    ) -> float:
        """
        Evalúa la utilidad total del caso aditivo con su definición original:
        U_total = sum_i [ u_i(x_i) + gamma * sum_{j in N(i)} h(x_j) ].
        """
        total = 0.0
        for node in nodes:
            i = node.node_id
            total += node.utility_func.evaluate(allocations.get(i, 0))
            total += gamma * sum(h_sinergia(allocations.get(j, 0)) for j in graph.neighbors(i))
        return total

    # -----------------------------------------------------------------
    # 2. CASO COMPETITIVO (Interferencia y Congestión de Canal)
    # -----------------------------------------------------------------
    @staticmethod
    def evaluate_competitive_utility(
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        allocations: Dict[int, int],
        total_budget: int,
        gamma: float = 0.5
    ) -> float:
        """
        Evalúa la utilidad global del sistema bajo interferencia competitiva:
        U_total = sum_i u_i(x_i) * max(0, 1 - (gamma / B) * sum_{j in N(i)} x_j).
        """
        if total_budget <= 0:
            return 0.0

        total_util = 0.0
        for node in nodes:
            i = node.node_id
            x_i = allocations.get(i, 0)
            base_u = node.utility_func.evaluate(x_i)

            neighbor_budget = sum(allocations.get(j, 0) for j in graph.neighbors(i))
            congestion_factor = max(0.0, 1.0 - (gamma * neighbor_budget / total_budget))
            total_util += base_u * congestion_factor

        return total_util

    @classmethod
    def solve_competitive_heuristic(
        cls,
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float = 0.5
    ) -> NetworkEffectResult:
        """
        Aplica una heurística voraz adaptativa con penalización de impacto marginal neto:
        en cada paso b = 1..B asigna la unidad al nodo con mayor
        Delta_neto(i) = U_sistema(x + e_i) - U_sistema(x).

        Cálculo incremental de Delta_neto(i) en O(1 + deg(i)):
        sea S_j = sum_{l in N(j)} x_l y F_j = max(0, 1 - gamma * S_j / B). Sumar una unidad a i
        solo cambia u_i(x_i) (su factor F_i no cambia) y el factor F_j de cada vecino j de i
        (S_j aumenta en 1). Por lo tanto:
            Delta_neto(i) = [u_i(x_i + 1) - u_i(x_i)] * F_i
                            + sum_{j in N(i)} u_j(x_j) * [F_j(S_j + 1) - F_j(S_j)]
        Evaluarlo para los N nodos cuesta sum_i O(1 + deg(i)) = O(N + |E|) por unidad.

        Parada: el modelo exige sum x_i <= B; si ningún nodo tiene Delta_neto > 0,
        asignar otra unidad empeoraría (o no mejoraría) el sistema y el algoritmo se detiene.

        Complejidad: O(B * (N + |E|)).
        """
        allocations: Dict[int, int] = {node.node_id: 0 for node in nodes}
        if total_budget <= 0:
            return NetworkEffectResult("competitive_heuristic", allocations, 0.0, is_exact_optimal=False)

        by_id = {node.node_id: node for node in nodes}
        # Estado incremental: S_j (presupuesto de los vecinos) y u_j(x_j) actual
        neighbor_sum: Dict[int, int] = {node.node_id: 0 for node in nodes}
        current_u: Dict[int, float] = {node.node_id: 0.0 for node in nodes}  # u_j(0) = 0

        def factor(s: int) -> float:
            return max(0.0, 1.0 - gamma * s / total_budget)

        for _ in range(total_budget):
            best_net_gain = -float("inf")
            best_node_id = -1

            for node in nodes:
                i = node.node_id
                own = node.utility_func.marginal_gain(allocations[i]) * factor(neighbor_sum[i])
                penalty = sum(
                    current_u[j] * (factor(neighbor_sum[j] + 1) - factor(neighbor_sum[j]))
                    for j in graph.neighbors(i) if j in by_id
                )
                net_gain = own + penalty
                if net_gain > best_net_gain:
                    best_net_gain = net_gain
                    best_node_id = i

            if best_node_id == -1 or best_net_gain <= 0:
                break  # Ninguna unidad adicional mejora el sistema: se deja sin gastar (sum x <= B)

            # Asignar la unidad y actualizar el estado en O(1 + deg(i))
            allocations[best_node_id] += 1
            current_u[best_node_id] = by_id[best_node_id].utility_func.evaluate(allocations[best_node_id])
            for j in graph.neighbors(best_node_id):
                if j in neighbor_sum:
                    neighbor_sum[j] += 1

        final_util = cls.evaluate_competitive_utility(nodes, graph, allocations, total_budget, gamma)

        return NetworkEffectResult(
            mode="competitive_heuristic",
            allocations=allocations,
            total_system_utility=final_util,
            is_exact_optimal=False  # Heurística polinomial para problema con congestión no cóncava
        )

    # -----------------------------------------------------------------
    # 3. CONTRAEJEMPLO EXPLICABLE: Falla del Voraz Miope en Competencia
    # -----------------------------------------------------------------
    @classmethod
    def run_counterexample(cls) -> Dict[str, any]:
        """
        Ejecuta un contraejemplo riguroso con parámetros controlados que demuestra
        inequívocamente que el algoritmo voraz miope NO es óptimo bajo interferencia.
        
        Configuración:
        - 3 nodos: Nodo 0 (Hub Central) conectado a Nodo 1 y Nodo 2 (Hojas).
        - B = 2 unidades de presupuesto.
        - gamma = 0.9 (fuerte penalización de congestión).
        - El nodo central tiene utilidad ligeramente mayor aislada (alpha=15 vs 14),
          pero al asignarle unidades destruye la utilidad de ambos vecinos.
        """
        # Construcción del grafo estrella
        graph = NetworkGraph(3)
        graph.add_edge(0, 1)
        graph.add_edge(0, 2)

        # Nodos con utilidades cóncavas
        node0 = FederatedNode(0, ConcaveUtilityFunction(alpha=15.0, beta=1.0, func_type="log"), coverage_mask=0)
        node1 = FederatedNode(1, ConcaveUtilityFunction(alpha=14.0, beta=1.0, func_type="log"), coverage_mask=0)
        node2 = FederatedNode(2, ConcaveUtilityFunction(alpha=14.0, beta=1.0, func_type="log"), coverage_mask=0)
        nodes = [node0, node1, node2]
        B = 2
        gamma = 0.9

        # 1. Asignación Voraz Miope (ignora interferencia cruzada, solo mira Delta u_i individual)
        greedy_miope_res = GreedyBudgetAllocator.allocate(nodes, B)
        alloc_miope = greedy_miope_res.allocations
        util_miope = cls.evaluate_competitive_utility(nodes, graph, alloc_miope, B, gamma)

        # 2. Evaluación Exhaustiva de Todas las Asignaciones Enteras Posibles (sum x_i = B)
        best_exact_util = -1.0
        best_exact_alloc = {}
        all_allocations = []

        for p in itertools.product(range(B + 1), repeat=3):
            if sum(p) == B:
                alloc_cand = {0: p[0], 1: p[1], 2: p[2]}
                util_cand = cls.evaluate_competitive_utility(nodes, graph, alloc_cand, B, gamma)
                all_allocations.append((alloc_cand, util_cand))
                if util_cand > best_exact_util:
                    best_exact_util = util_cand
                    best_exact_alloc = alloc_cand

        # 3. Solución con Nuestra Heurística Adaptativa
        heuristic_res = cls.solve_competitive_heuristic(nodes, graph, B, gamma)

        counterexample_holds = (best_exact_util > util_miope)

        return {
            "counterexample_holds": counterexample_holds,
            "greedy_miope_allocation": alloc_miope,
            "greedy_miope_utility": util_miope,
            "optimal_allocation": best_exact_alloc,
            "optimal_utility": best_exact_util,
            "heuristic_allocation": heuristic_res.allocations,
            "heuristic_utility": heuristic_res.total_system_utility,
            "all_evaluated_allocations": all_allocations
        }

