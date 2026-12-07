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
   Caso de control de la guía (2 nodos, gamma = 1, B = 2): el voraz por impacto neto da (2, 0)
   con utilidad 7 y el óptimo es (0, 2) con 9. Heurística propuesta: la mejor entre ese voraz y
   la mejor concentración en un solo nodo, con costo O(B * (N + |E|)); en el control llega a 9.
"""

import itertools
import math
from typing import Any, Callable, List, Dict, Optional, Tuple, Set
from dataclasses import dataclass, field
from src.core.models import FederatedNode, NetworkGraph, ConcaveUtilityFunction, TabularUtilityFunction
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

    def __init__(self, base: ConcaveUtilityFunction, gamma: float, degree: int,
                 h: Optional[Callable[[int], float]] = None):
        self.base = base
        self.weight = gamma * degree  # gamma * deg(i) >= 0
        self.h = h if h is not None else h_sinergia

    def evaluate(self, x: int) -> float:
        return self.base.evaluate(x) + self.weight * self.h(x)

    def marginal_gain(self, current_x: int) -> float:
        return self.evaluate(current_x + 1) - self.evaluate(current_x)


@dataclass
class CompetitiveStepTrace:
    """Un paso del voraz por impacto neto: Delta_neto de cada nodo y la unidad asignada."""
    unit: int
    net_gains: Dict[int, float]
    chosen_node_id: Optional[int]  # None si el voraz se detuvo (ningún Delta_neto > 0)
    chosen_gain: float
    allocations_after: Dict[int, int]


@dataclass
class ConcentrationTrace:
    """Mejor concentración en un solo nodo i: x = t * e_i y su utilidad."""
    node_id: int
    best_t: int
    utility: float


@dataclass
class NetworkEffectResult:
    """Resultado del reparto bajo efectos de red."""
    mode: str  # 'additive', 'competitive_greedy' o 'competitive_heuristic'
    allocations: Dict[int, int]
    total_system_utility: float
    is_exact_optimal: bool
    optimal_utility: float = 0.0
    counterexample_detected: bool = False
    chosen_strategy: str = ""
    greedy_allocations: Dict[int, int] = field(default_factory=dict)
    greedy_utility: float = 0.0
    concentration_allocations: Dict[int, int] = field(default_factory=dict)
    concentration_utility: float = 0.0
    step_traces: List[CompetitiveStepTrace] = field(default_factory=list)
    concentration_traces: List[ConcentrationTrace] = field(default_factory=list)
    allocation_traces: List[Any] = field(default_factory=list)  # caso aditivo: AllocationStepTrace por unidad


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
        gamma: float = 0.2,
        record_trace: bool = False,
        h: Optional[Callable[[int], float]] = None,
        caps: Optional[Dict[int, int]] = None
    ) -> NetworkEffectResult:
        """
        Resuelve el caso aditivo exactamente demostrando que se reduce a una suma
        separable de funciones cóncavas efectivas:
        w_i(x_i) = u_i(x_i) + gamma * deg(i) * h(x_i).
        
        :param nodes: Lista de nodos participantes.
        :param graph: Grafo de interconexión G.
        :param total_budget: Presupuesto total B.
        :param gamma: Coeficiente de sinergia cooperativa (>= 0).
        :param record_trace: Guardar la traza por unidad del voraz sobre las w_i.
        :param h: Función de sinergia h (cóncava, creciente, h(0) = 0). Por defecto sqrt(x).
        :param caps: Tope opcional x_i <= c_i por nodo (p. ej. presupuesto total del nodo).
                     Con topes el voraz sigue siendo óptimo (Parte 1 con topes, §2.3.1).
        :return: NetworkEffectResult.
        """
        if gamma < 0:
            raise ValueError("El coeficiente de sinergia gamma debe ser >= 0.")

        # Nodos virtuales con la utilidad efectiva w_i(x) = u_i(x) + gamma * deg(i) * h(x),
        # con h(x) = sqrt(x) por defecto (ver h_sinergia) o la h que se indique
        virtual_nodes: List[FederatedNode] = []
        for node in nodes:
            effective_func = AdditiveEffectiveUtility(
                base=node.utility_func,
                gamma=gamma,
                degree=graph.degree(node.node_id),
                h=h
            )
            virtual_nodes.append(FederatedNode(
                node_id=node.node_id,
                utility_func=effective_func,
                coverage_mask=node.coverage_mask
            ))

        # Como cada w_i es cóncava y creciente y U_total = sum_i w_i(x_i) es separable,
        # el algoritmo voraz de la Parte 1 es óptimo.
        alloc_res = GreedyBudgetAllocator.allocate(virtual_nodes, total_budget, record_trace=record_trace,
                                                   caps=caps)

        # La utilidad reportada se calcula con la fórmula original (doble suma sobre vecinos),
        # no con w_i, para que sirva también como comprobación de la reducción.
        system_utility = NetworkEffectsModeler.evaluate_additive_utility(
            nodes, graph, alloc_res.allocations, gamma, h=h
        )

        return NetworkEffectResult(
            mode="additive",
            allocations=alloc_res.allocations,
            total_system_utility=system_utility,
            is_exact_optimal=True,
            optimal_utility=system_utility,
            allocation_traces=alloc_res.step_traces
        )

    @staticmethod
    def evaluate_additive_utility(
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        allocations: Dict[int, int],
        gamma: float,
        h: Optional[Callable[[int], float]] = None
    ) -> float:
        """
        Evalúa la utilidad total del caso aditivo con su definición original:
        U_total = sum_i [ u_i(x_i) + gamma * sum_{j in N(i)} h(x_j) ].
        """
        if h is None:
            h = h_sinergia
        total = 0.0
        for node in nodes:
            i = node.node_id
            total += node.utility_func.evaluate(allocations.get(i, 0))
            total += gamma * sum(h(allocations.get(j, 0)) for j in graph.neighbors(i))
        return total

    @classmethod
    def exhaustive_additive_optimum(
        cls,
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float,
        h: Optional[Callable[[int], float]] = None,
        caps: Optional[Dict[int, int]] = None
    ) -> Tuple[Dict[int, int], float, int]:
        """
        Óptimo exacto del caso aditivo por enumeración de las asignaciones con
        sum x_i = min(B, sum de topes) y x_i <= c_i, evaluadas con la fórmula original (doble suma).
        Hay O((B + 1)^N) candidatas: solo para instancias pequeñas.
        :return: (asignación óptima, utilidad óptima, asignaciones evaluadas)
        """
        ids = [node.node_id for node in nodes]
        limites = [min(total_budget, caps.get(i, total_budget)) if caps else total_budget for i in ids]
        objetivo = min(total_budget, sum(limites))
        best_alloc: Dict[int, int] = {i: 0 for i in ids}
        best_util = -float("inf")
        evaluated = 0
        for p in itertools.product(*(range(c + 1) for c in limites)):
            if sum(p) == objetivo:
                cand = dict(zip(ids, p))
                util = cls.evaluate_additive_utility(nodes, graph, cand, gamma, h=h)
                evaluated += 1
                if util > best_util + 1e-12:
                    best_util, best_alloc = util, cand
        return best_alloc, best_util, evaluated

    @staticmethod
    def dp_additive_optimum(
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float,
        h: Optional[Callable[[int], float]] = None,
        caps: Optional[Dict[int, int]] = None
    ) -> Tuple[Dict[int, int], float]:
        """
        Óptimo exacto del caso aditivo por programación dinámica sobre la forma separable
        U = sum_i w_i(x_i), con w_i(x) = u_i(x) + gamma deg(i) h(x), sum x_i <= B y x_i <= c_i.
        Es independiente del voraz y escala a instancias donde la enumeración no cabe:
        O(N * B * c), con c = max(c_i) <= B.
        :return: (asignación óptima, utilidad óptima)
        """
        if h is None:
            h = h_sinergia
        NEG = -float("inf")
        best = [0.0] + [NEG] * total_budget      # best[b] = mejor valor gastando exactamente b
        elecciones: List[List[int]] = []         # elecciones[k][b] = x del nodo k en el óptimo
        for node in nodes:
            i = node.node_id
            tope = min(total_budget, caps.get(i, total_budget)) if caps else total_budget
            peso = gamma * graph.degree(i)
            w = [node.utility_func.evaluate(x) + peso * h(x) for x in range(tope + 1)]
            nuevo = [NEG] * (total_budget + 1)
            eleccion = [0] * (total_budget + 1)
            for b in range(total_budget + 1):
                if best[b] == NEG:
                    continue
                for x in range(min(tope, total_budget - b) + 1):
                    valor = best[b] + w[x]
                    if valor > nuevo[b + x] + 1e-12:
                        nuevo[b + x], eleccion[b + x] = valor, x
            best = nuevo
            elecciones.append(eleccion)
        b_opt = max(range(total_budget + 1), key=lambda b: (best[b], -b))
        alloc: Dict[int, int] = {}
        b = b_opt
        for node, eleccion in zip(reversed(nodes), reversed(elecciones)):
            alloc[node.node_id] = eleccion[b]
            b -= eleccion[b]
        return {node.node_id: alloc[node.node_id] for node in nodes}, best[b_opt]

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

    @staticmethod
    def _congestion_factor(s: int, gamma: float, total_budget: int) -> float:
        """F(s) = max(0, 1 - gamma * s / B): factor de congestión con s unidades en los vecinos."""
        return max(0.0, 1.0 - gamma * s / total_budget)

    @classmethod
    def solve_competitive_greedy(
        cls,
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float = 0.5,
        record_trace: bool = False,
        caps: Optional[Dict[int, int]] = None
    ) -> NetworkEffectResult:
        """
        Voraz por impacto marginal neto (el "voraz" del caso de competencia):
        en cada paso b = 1..B asigna la unidad al nodo con mayor
        Delta_neto(i) = U_sistema(x + e_i) - U_sistema(x).
        Desempate: el primer nodo en el orden de la lista (menor id en los casos de control).

        Cálculo incremental de Delta_neto(i) en O(1 + deg(i)):
        sea S_j = sum_{l in N(j)} x_l y F_j = max(0, 1 - gamma * S_j / B). Sumar una unidad a i
        solo cambia u_i(x_i) (su factor F_i no cambia) y el factor F_j de cada vecino j de i
        (S_j aumenta en 1). Por lo tanto:
            Delta_neto(i) = [u_i(x_i + 1) - u_i(x_i)] * F_i
                            + sum_{j in N(i)} u_j(x_j) * [F_j(S_j + 1) - F_j(S_j)]
        Evaluarlo para los N nodos cuesta sum_i O(1 + deg(i)) = O(N + |E|) por unidad.

        Parada: el modelo exige sum x_i <= B; si ningún nodo tiene Delta_neto > 0,
        asignar otra unidad empeoraría (o no mejoraría) el sistema y el algoritmo se detiene.
        Topes opcionales: un nodo con x_i = c_i deja de ser candidato.

        Complejidad: O(B * (N + |E|)).
        """
        allocations: Dict[int, int] = {node.node_id: 0 for node in nodes}
        traces: List[CompetitiveStepTrace] = []
        if total_budget <= 0:
            return NetworkEffectResult("competitive_greedy", allocations, 0.0, is_exact_optimal=False,
                                       chosen_strategy="voraz_impacto_neto")

        by_id = {node.node_id: node for node in nodes}
        # Estado incremental: S_j (presupuesto de los vecinos) y u_j(x_j) actual
        neighbor_sum: Dict[int, int] = {node.node_id: 0 for node in nodes}
        current_u: Dict[int, float] = {node.node_id: node.utility_func.evaluate(0) for node in nodes}

        def factor(s: int) -> float:
            return cls._congestion_factor(s, gamma, total_budget)

        for unit in range(1, total_budget + 1):
            best_net_gain = -float("inf")
            best_node_id = -1
            gains: Dict[int, float] = {}

            for node in nodes:
                i = node.node_id
                if caps is not None and allocations[i] >= caps.get(i, total_budget):
                    continue  # el nodo llegó a su tope
                own = node.utility_func.marginal_gain(allocations[i]) * factor(neighbor_sum[i])
                penalty = sum(
                    current_u[j] * (factor(neighbor_sum[j] + 1) - factor(neighbor_sum[j]))
                    for j in graph.neighbors(i) if j in by_id
                )
                net_gain = own + penalty
                if record_trace:
                    gains[i] = net_gain
                if net_gain > best_net_gain:
                    best_net_gain = net_gain
                    best_node_id = i

            if best_node_id == -1 or best_net_gain <= 0:
                if record_trace:
                    traces.append(CompetitiveStepTrace(unit, gains, None, best_net_gain, dict(allocations)))
                break  # Ninguna unidad adicional mejora el sistema: se deja sin gastar (sum x <= B)

            # Asignar la unidad y actualizar el estado en O(1 + deg(i))
            allocations[best_node_id] += 1
            current_u[best_node_id] = by_id[best_node_id].utility_func.evaluate(allocations[best_node_id])
            for j in graph.neighbors(best_node_id):
                if j in neighbor_sum:
                    neighbor_sum[j] += 1
            if record_trace:
                traces.append(CompetitiveStepTrace(unit, gains, best_node_id, best_net_gain, dict(allocations)))

        final_util = cls.evaluate_competitive_utility(nodes, graph, allocations, total_budget, gamma)
        return NetworkEffectResult(
            mode="competitive_greedy",
            allocations=allocations,
            total_system_utility=final_util,
            is_exact_optimal=False,
            chosen_strategy="voraz_impacto_neto",
            step_traces=traces
        )

    @classmethod
    def best_single_node_concentration(
        cls,
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float = 0.5,
        caps: Optional[Dict[int, int]] = None
    ) -> Tuple[Dict[int, int], float, List[ConcentrationTrace]]:
        """
        Mejor asignación que pone todo el gasto en un solo nodo: x = t * e_i, con 1 <= t <= B.

        Con un solo nodo activo, su factor es F(0) = 1 (sus vecinos tienen 0) y solo cambian los
        factores de sus vecinos, que pasan de F(0) = 1 a F(t). Partiendo de U(0) = sum_j u_j(0):
            U(t * e_i) = U(0) + [u_i(t) - u_i(0)] + (F(t) - 1) * sum_{j in N(i)} u_j(0)
        Para cada i, la suma de vecinos cuesta O(deg(i)) y recorrer t = 1..B cuesta O(B):
        en total O(N * B + |E|), que está dentro de O(B * (N + |E|)).
        Desempate: menor id del nodo y, para un mismo nodo, menor t.
        Topes opcionales: para el nodo i, t llega solo hasta min(B, c_i); si c_i = 0 se omite.
        """
        allocations: Dict[int, int] = {node.node_id: 0 for node in nodes}
        if total_budget <= 0 or not nodes:
            return allocations, 0.0, []

        by_id = {node.node_id: node for node in nodes}
        u0 = {node.node_id: node.utility_func.evaluate(0) for node in nodes}
        base = sum(u0.values())
        best_value, best_id, best_t = -float("inf"), None, 0
        traces: List[ConcentrationTrace] = []

        for node in sorted(nodes, key=lambda n: n.node_id):
            i = node.node_id
            limite = min(total_budget, caps.get(i, total_budget)) if caps is not None else total_budget
            if limite <= 0:
                continue
            neighbors_u0 = sum(u0[j] for j in graph.neighbors(i) if j in by_id)
            node_best_value, node_best_t = -float("inf"), 0
            for t in range(1, limite + 1):
                value = (base + node.utility_func.evaluate(t) - u0[i]
                         + (cls._congestion_factor(t, gamma, total_budget) - 1.0) * neighbors_u0)
                if value > node_best_value:
                    node_best_value, node_best_t = value, t
            traces.append(ConcentrationTrace(i, node_best_t, node_best_value))
            if node_best_value > best_value:
                best_value, best_id, best_t = node_best_value, i, node_best_t

        if best_id is None:  # todos los nodos tienen tope 0
            return allocations, base, traces
        allocations[best_id] = best_t
        return allocations, best_value, traces

    @classmethod
    def solve_competitive_heuristic(
        cls,
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float = 0.5,
        record_trace: bool = False,
        caps: Optional[Dict[int, int]] = None
    ) -> NetworkEffectResult:
        """
        Heurística propuesta para el caso de competencia: devuelve la mejor entre
        1. el voraz por impacto marginal neto (solve_competitive_greedy), y
        2. la mejor concentración en un solo nodo (best_single_node_concentration).

        Idea (análoga a Khuller et al. en la Variante 1): el voraz se equivoca cuando la primera
        unidad va a un nodo cuya ganancia inicial es alta pero que deja de crecer; a partir de ahí,
        dar unidades al vecino penaliza al nodo ya activo y el voraz no puede "deshacer" la primera
        decisión. Comparar con dar todo a un solo nodo corrige ese caso (control de la guía:
        voraz (2, 0) con 7, propuesta (0, 2) con 9). No tiene garantía de aproximación.

        Si empatan, se conserva la solución del voraz.
        Complejidad: O(B * (N + |E|)) + O(N * B + |E|) = O(B * (N + |E|)).
        """
        greedy = cls.solve_competitive_greedy(nodes, graph, total_budget, gamma, record_trace=record_trace,
                                              caps=caps)
        conc_alloc, _, conc_traces = cls.best_single_node_concentration(nodes, graph, total_budget, gamma,
                                                                        caps=caps)
        conc_util = cls.evaluate_competitive_utility(nodes, graph, conc_alloc, total_budget, gamma)

        if total_budget > 0 and conc_util > greedy.total_system_utility + 1e-12:
            allocations, utility, strategy = conc_alloc, conc_util, "mejor_nodo_unico"
        else:
            allocations, utility, strategy = greedy.allocations, greedy.total_system_utility, "voraz_impacto_neto"

        return NetworkEffectResult(
            mode="competitive_heuristic",
            allocations=dict(allocations),
            total_system_utility=utility,
            is_exact_optimal=False,  # Heurística polinomial para problema con congestión no cóncava
            chosen_strategy=strategy,
            greedy_allocations=dict(greedy.allocations),
            greedy_utility=greedy.total_system_utility,
            concentration_allocations=dict(conc_alloc),
            concentration_utility=conc_util,
            step_traces=greedy.step_traces,
            concentration_traces=conc_traces if record_trace else []
        )

    @classmethod
    def exhaustive_competitive_optimum(
        cls,
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float = 0.5,
        caps: Optional[Dict[int, int]] = None
    ) -> Tuple[Dict[int, int], float, int]:
        """
        Óptimo exacto por enumeración de todas las asignaciones enteras con sum x_i <= B
        (y x_i <= c_i si se dan topes).
        Hay C(B + N, N) asignaciones; solo se usa como referencia en instancias pequeñas.
        Desempate: la primera asignación en orden lexicográfico de (x_1, ..., x_N).
        :return: (asignación óptima, utilidad óptima, número de asignaciones evaluadas)
        """
        ids = [node.node_id for node in nodes]
        best_alloc: Dict[int, int] = {i: 0 for i in ids}
        best_util = -float("inf")
        evaluated = 0
        limites = [min(total_budget, caps.get(i, total_budget)) if caps else total_budget for i in ids]
        for p in itertools.product(*(range(c + 1) for c in limites)):
            if sum(p) <= total_budget:
                cand = dict(zip(ids, p))
                util = cls.evaluate_competitive_utility(nodes, graph, cand, total_budget, gamma)
                evaluated += 1
                if util > best_util + 1e-12:
                    best_util, best_alloc = util, cand
        return best_alloc, best_util, evaluated

    @classmethod
    def compare_competitive(
        cls,
        nodes: List[FederatedNode],
        graph: NetworkGraph,
        total_budget: int,
        gamma: float
    ) -> Dict[str, Any]:
        """Corre voraz miope (Parte 1), voraz por impacto neto, heurística propuesta y óptimo exhaustivo."""
        miope = GreedyBudgetAllocator.allocate(nodes, total_budget).allocations
        miope = {n.node_id: miope.get(n.node_id, 0) for n in nodes}
        heur = cls.solve_competitive_heuristic(nodes, graph, total_budget, gamma)
        opt_alloc, opt_util, evaluated = cls.exhaustive_competitive_optimum(nodes, graph, total_budget, gamma)
        return {
            "counterexample_holds": opt_util > heur.greedy_utility + 1e-12,
            "greedy_miope_allocation": miope,
            "greedy_miope_utility": cls.evaluate_competitive_utility(nodes, graph, miope, total_budget, gamma),
            "greedy_allocation": heur.greedy_allocations,
            "greedy_utility": heur.greedy_utility,
            "heuristic_allocation": heur.allocations,
            "heuristic_utility": heur.total_system_utility,
            "heuristic_strategy": heur.chosen_strategy,
            "optimal_allocation": opt_alloc,
            "optimal_utility": opt_util,
            "allocations_evaluated": evaluated
        }

    # Reglas de la sustentación (asignación de la siguiente unidad)
    @classmethod
    def _gain(cls, nodes, graph, alloc, i, B, gamma) -> float:
        """Ganancia de darle una unidad más al nodo i: U(x + e_i) - U(x)."""
        before = cls.evaluate_competitive_utility(nodes, graph, alloc, B, gamma)
        alloc[i] += 1
        after = cls.evaluate_competitive_utility(nodes, graph, alloc, B, gamma)
        alloc[i] -= 1
        return after - before

    @classmethod
    def rule_move_to_neighbor(cls, nodes, graph, alloc, B, gamma, caps=None):
        """Regla 1: se prueba pasar una unidad de un nodo a un vecino; si la utilidad total sube, se acepta."""
        alloc = dict(alloc)
        value = cls.evaluate_competitive_utility(nodes, graph, alloc, B, gamma)
        moves = []
        improved = True
        while improved:
            improved = False
            for i in [n.node_id for n in nodes if alloc[n.node_id] > 0]:
                for j in sorted(graph.neighbors(i)):
                    if j not in alloc or (caps and alloc[j] >= caps.get(j, B)):
                        continue
                    alloc[i] -= 1
                    alloc[j] += 1
                    v = cls.evaluate_competitive_utility(nodes, graph, alloc, B, gamma)
                    if v > value + 1e-12:
                        moves.append((i, j))
                        value, improved = v, True
                        break
                    alloc[i] += 1
                    alloc[j] -= 1
                if improved:
                    break
        return alloc, value, moves

    @classmethod
    def rule_two_best(cls, nodes, graph, B, gamma, caps=None):
        """
        Regla 2: en cada paso se consideran los dos nodos de mayor ganancia y se arman dos repartos.
        Cada reparto prueba sus dos mejores nodos y siguen los dos repartos de mayor utilidad.
        """
        util = lambda a: cls.evaluate_competitive_utility(nodes, graph, a, B, gamma)
        repartos = [{n.node_id: 0 for n in nodes}]
        for _ in range(B):
            candidatos = []
            for a in repartos:
                gains = [(cls._gain(nodes, graph, a, n.node_id, B, gamma), -k, n.node_id)
                         for k, n in enumerate(nodes) if not (caps and a[n.node_id] >= caps.get(n.node_id, B))]
                best = [g for g in sorted(gains, reverse=True)[:2] if g[0] > 1e-12]
                if not best and a not in candidatos:
                    candidatos.append(a)
                for _, _, i in best:
                    nuevo = dict(a)
                    nuevo[i] += 1
                    if nuevo not in candidatos:
                        candidatos.append(nuevo)
            if candidatos == repartos:
                break
            repartos = sorted(candidatos, key=util, reverse=True)[:2]
        if len(repartos) == 1:
            repartos.append(dict(repartos[0]))
        return repartos

    @classmethod
    def rule_split(cls, nodes, graph, B, gamma, caps=None):
        """Regla 3: los nodos se parten en dos; el voraz corre en cada parte (los nodos de la otra quedan en 0)."""
        half = (len(nodes) + 1) // 2
        results = []
        for group in (nodes[:half], nodes[half:]):
            ids = {n.node_id for n in group}
            group_caps = {n.node_id: ((caps.get(n.node_id, B) if caps else B) if n.node_id in ids else 0)
                          for n in nodes}
            results.append(cls.solve_competitive_greedy(nodes, graph, B, gamma, caps=group_caps))
        return results, half

    # -----------------------------------------------------------------
    # 3. CASOS DE CONTROL DEL CASO DE COMPETENCIA
    # -----------------------------------------------------------------
    @staticmethod
    def control_case_two_nodes() -> Tuple[List[FederatedNode], NetworkGraph, int, float]:
        """
        Caso de control de la guía de la segunda entrega: dos nodos unidos por una arista,
        gamma = 1, B = 2, u_A = (0, 6, 7), u_B = (0, 5, 9).
        Esperado: voraz (2, 0) con utilidad 7; óptimo (0, 2) con utilidad 9; la heurística llega a 9.
        """
        graph = NetworkGraph(2)
        graph.add_edge(0, 1)
        nodes = [
            FederatedNode(0, TabularUtilityFunction([0, 6, 7]), coverage_mask=0),
            FederatedNode(1, TabularUtilityFunction([0, 5, 9]), coverage_mask=0),
        ]
        return nodes, graph, 2, 1.0

    @classmethod
    def run_control_case(cls) -> Dict[str, Any]:
        """Ejecuta el caso de control de dos nodos y devuelve la comparación completa."""
        nodes, graph, B, gamma = cls.control_case_two_nodes()
        return cls.compare_competitive(nodes, graph, B, gamma)

    @classmethod
    def run_counterexample(cls) -> Dict[str, Any]:
        """
        Contraejemplo adicional en grafo estrella (no es el control de la guía): 3 nodos,
        nodo 0 (centro) conectado a 1 y 2, B = 2, gamma = 0.9, u_0 = 15 ln(1 + x),
        u_1 = u_2 = 14 ln(1 + x). Muestra que la heurística propuesta tampoco es óptima siempre.
        """
        graph = NetworkGraph(3)
        graph.add_edge(0, 1)
        graph.add_edge(0, 2)
        nodes = [
            FederatedNode(0, ConcaveUtilityFunction(alpha=15.0, beta=1.0, func_type="log"), coverage_mask=0),
            FederatedNode(1, ConcaveUtilityFunction(alpha=14.0, beta=1.0, func_type="log"), coverage_mask=0),
            FederatedNode(2, ConcaveUtilityFunction(alpha=14.0, beta=1.0, func_type="log"), coverage_mask=0),
        ]
        return cls.compare_competitive(nodes, graph, 2, 0.9)
