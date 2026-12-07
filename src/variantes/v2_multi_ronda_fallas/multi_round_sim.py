"""
Variante 2: Repetición en T Rondas con Nodos que Fallan entre Rondas
Proyecto Semestral 2026-B - Subproyecto 2

Modela la dinámica temporal del sistema de Aprendizaje Federado a lo largo de T rondas:
1. Fallas estocásticas independientes: en cada ronda cada nodo falla con probabilidad q
   (la misma para todos, como pide la guía de la segunda entrega). Si no se indica q, cada
   nodo usa su propia probabilidad q_i (atributo failure_probability). También se pueden
   dar las fallas fijadas ronda por ronda (fixed_failures), como en los datos de prueba
   de la profesora; en ese caso no se sortea nada.
2. Presupuesto acumulativo de ruido por nodo: en cada ronda el nodo i no puede recibir
   más que su presupuesto restante (se pasa como tope al reparto voraz), de modo que
   a lo largo de las T rondas nunca gasta más que B_i^total.
3. Comparación de dos políticas de gasto del presupuesto global B:
   - Uniforme: B_t = floor(B / T) en cada ronda.
   - Concentrada al inicio (front_loaded): B_t proporcional a (T - t + 1), es decir
     B_t = floor(B * (T - t + 1) / (T (T + 1) / 2)).
   Lo no gastado en una ronda (porque no hay nodos disponibles o porque los topes no
   alcanzan) pasa a la ronda siguiente: disponible_t = B_t + arrastre_{t-1}.
   Por el redondeo hacia abajo, sum_t B_t puede ser menor que B; esa diferencia no se programa
   en ninguna ronda y se reporta aparte (unscheduled_budget).

Complejidad Temporal Teórica Derivada:
T_total = O(T * (N * k * tau + N + B * log N))
"""

import random
from typing import List, Dict, Set, Optional
from dataclasses import dataclass, field
from src.core.models import FederatedNode, RoundState
from src.parte2_seleccion.submodular_greedy import SubmodularGreedySelector
from src.parte1_reparto.greedy_budget import GreedyBudgetAllocator


@dataclass
class MultiRoundSimulationResult:
    """Resultados consolidados de una simulación a lo largo de T rondas."""
    policy_name: str
    total_rounds: int
    cumulative_utility_per_round: List[float]
    round_utilities: List[float]
    round_coverages: List[int]
    total_active_participations: int
    remaining_budgets: Dict[int, int]
    round_states: List[RoundState] = field(default_factory=list)
    round_budgets: List[int] = field(default_factory=list)  # B_t programado por la política
    total_spent: int = 0            # sum de lo gastado en todas las rondas
    unspent_budget: int = 0         # arrastre que queda al final de la ronda T
    unscheduled_budget: int = 0     # B - sum_t B_t (residuo del redondeo hacia abajo)
    swaps_per_round: List[int] = field(default_factory=list)  # regla 1: intercambios aceptados por ronda


class MultiRoundSimulator:
    """
    Simulador del proceso federado en T rondas con fallas estocásticas.
    """

    @staticmethod
    def _compute_round_budgets(
        total_budget: int,
        num_rounds: int,
        policy: str = "uniform"
    ) -> List[int]:
        """
        Calcula la secuencia de presupuestos programados [B_1, ..., B_T] según la política.
        - 'uniform':      B_t = floor(B / T).
        - 'front_loaded': B_t = floor(B * (T - t + 1) / S), con S = T (T + 1) / 2.
        Costo: O(T).
        """
        if num_rounds <= 0:
            return []

        if policy == "uniform":
            return [total_budget // num_rounds] * num_rounds

        elif policy == "front_loaded":
            s = num_rounds * (num_rounds + 1) // 2
            return [(total_budget * (num_rounds - t + 1)) // s for t in range(1, num_rounds + 1)]

        else:
            raise ValueError(f"Política desconocida: {policy}")

    @staticmethod
    def _round_value(selected: List[FederatedNode], budget: int) -> float:
        """Utilidad de la ronda para una selección: f(A) + U del reparto con los topes de cada nodo."""
        mask = 0
        for n in selected:
            mask |= n.coverage_mask
        caps = {n.node_id: n.remaining_noise_budget for n in selected}
        return mask.bit_count() + GreedyBudgetAllocator.allocate(selected, budget, caps=caps).total_utility

    @classmethod
    def _swap_search(cls, available: List[FederatedNode], selected_ids: List[int], budget: int):
        """
        Regla 1: se cambia un nodo elegido por otro que no falló; si la utilidad de la ronda sube,
        se acepta el cambio. Se repite hasta que ningún cambio mejore.
        """
        chosen = set(selected_ids)
        pick = lambda ids: [n for n in available if n.node_id in ids]
        value = cls._round_value(pick(chosen), budget)
        swaps = 0
        improved = True
        while improved:
            improved = False
            for out in [n.node_id for n in available if n.node_id in chosen]:
                for node in available:
                    if node.node_id in chosen:
                        continue
                    trial = (chosen - {out}) | {node.node_id}
                    v = cls._round_value(pick(trial), budget)
                    if v > value + 1e-9:
                        chosen, value, swaps, improved = trial, v, swaps + 1, True
                        break
                if improved:
                    break
        return [n.node_id for n in available if n.node_id in chosen], swaps

    @classmethod
    def run_simulation(
        cls,
        nodes: List[FederatedNode],
        total_rounds: int,
        k: int,
        total_budget: int,
        failure_prob: Optional[float] = None,
        policy: str = "uniform",
        seed: int = 42,
        fixed_failures: Optional[List[Set[int]]] = None,
        swap_rule: bool = False
    ) -> MultiRoundSimulationResult:
        """
        Ejecuta la simulación de T rondas bajo la política de gasto especificada.

        :param nodes: Lista de N nodos participantes.
        :param total_rounds: Número de rondas T.
        :param k: Cupo de selección por ronda.
        :param total_budget: Presupuesto total de ruido global B.
        :param failure_prob: Probabilidad de falla q, igual para todos los nodos. Si es None,
                             cada nodo usa su propia q_i = node.failure_probability.
        :param policy: 'uniform' o 'front_loaded'.
        :param seed: Semilla aleatoria para reproducibilidad.
        :param fixed_failures: Si se da, lista de T conjuntos: en la ronda t fallan exactamente los
                               nodos de fixed_failures[t-1] (más los que agotaron su presupuesto)
                               y se ignoran failure_prob y seed.
        :param swap_rule: Regla 1, después del voraz se prueban intercambios de nodos.
        :return: MultiRoundSimulationResult.
        """
        if failure_prob is not None and not (0.0 <= failure_prob <= 1.0):
            raise ValueError("La probabilidad de falla q debe estar en [0, 1].")
        if fixed_failures is not None and len(fixed_failures) != total_rounds:
            raise ValueError("fixed_failures debe tener un conjunto de nodos caídos por cada ronda.")
        rng = random.Random(seed)

        # Reiniciar presupuesto consumido de los nodos
        for node in nodes:
            node.reset_budget()

        round_budgets = cls._compute_round_budgets(total_budget, total_rounds, policy)

        cumulative_utility = 0.0
        cum_util_history: List[float] = []
        round_util_history: List[float] = []
        round_cov_history: List[int] = []
        round_states: List[RoundState] = []
        total_participations = 0
        carry = 0          # presupuesto no gastado que pasa a la ronda siguiente
        total_spent = 0
        swaps_per_round: List[int] = []

        for r in range(total_rounds):
            scheduled = round_budgets[r]
            available_budget = scheduled + carry
            failed_in_round: Set[int] = set()

            # 1. Fallas independientes Bernoulli(q) (o Bernoulli(q_i)), o fijadas: O(N).
            #    Se sortea para todos los nodos en todas las rondas, así las dos políticas
            #    ven exactamente las mismas fallas con la misma semilla.
            available_nodes: List[FederatedNode] = []
            for node in nodes:
                if fixed_failures is not None:
                    cae = node.node_id in fixed_failures[r]
                else:
                    q = node.failure_probability if failure_prob is None else failure_prob
                    cae = rng.random() < q  # el nodo falla si el sorteo uniforme es menor que q
                # También queda fuera si ya no le queda presupuesto de ruido acumulado
                if cae or node.remaining_noise_budget <= 0:
                    failed_in_round.add(node.node_id)
                else:
                    available_nodes.append(node)

            state = RoundState(
                round_number=r + 1,
                failed_nodes=failed_in_round,
                scheduled_budget=scheduled,
                carry_in=carry,
                available_budget=available_budget,
                available_nodes=[n.node_id for n in available_nodes]
            )

            if not available_nodes or available_budget <= 0:
                # Ronda sin nodos o sin presupuesto: no se gasta nada y todo pasa a la siguiente
                carry = available_budget
                state.carry_out = carry
                round_states.append(state)
                cum_util_history.append(cumulative_utility)
                round_util_history.append(0.0)
                round_cov_history.append(0)
                swaps_per_round.append(0)
                continue

            # 2. Selección voraz submodular de k nodos sobre los disponibles: O(N * k * tau)
            k_effective = min(k, len(available_nodes))
            selection_res = SubmodularGreedySelector.select_participants(available_nodes, k_effective)
            selected_ids = selection_res.selected_node_ids
            coverage = selection_res.total_coverage_utility
            swaps = 0
            if swap_rule:
                selected_ids, swaps = cls._swap_search(available_nodes, selected_ids, available_budget)
                mask = 0
                for n in available_nodes:
                    if n.node_id in selected_ids:
                        mask |= n.coverage_mask
                coverage = mask.bit_count()
            swaps_per_round.append(swaps)
            selected_node_objs = [n for n in available_nodes if n.node_id in selected_ids]

            # 3. Reparto óptimo del presupuesto disponible entre los seleccionados: O(k + B_t log k).
            #    Tope de cada nodo = su presupuesto restante, para que nunca supere B_i^total.
            remaining_caps = {n.node_id: n.remaining_noise_budget for n in selected_node_objs}
            allocation_res = GreedyBudgetAllocator.allocate(selected_node_objs, available_budget,
                                                            caps=remaining_caps)

            # 4. Actualización de consumos de presupuesto, arrastre y métricas
            spent = 0
            for node in selected_node_objs:
                units = allocation_res.allocations.get(node.node_id, 0)
                node.consume_budget(units)
                spent += units
            carry = available_budget - spent
            total_spent += spent

            # La utilidad de la ronda combina representatividad de datos y precisión del modelo
            r_utility = float(coverage) + allocation_res.total_utility
            cumulative_utility += r_utility

            total_participations += len(selected_ids)
            cum_util_history.append(cumulative_utility)
            round_util_history.append(r_utility)
            round_cov_history.append(coverage)

            state.selected_nodes = selected_ids
            state.budget_allocations = allocation_res.allocations
            state.round_coverage_utility = float(coverage)
            state.round_budget_utility = allocation_res.total_utility
            state.spent_budget = spent
            state.carry_out = carry
            round_states.append(state)

        remaining_budgets = {n.node_id: n.remaining_noise_budget for n in nodes}

        return MultiRoundSimulationResult(
            policy_name=policy,
            total_rounds=total_rounds,
            cumulative_utility_per_round=cum_util_history,
            round_utilities=round_util_history,
            round_coverages=round_cov_history,
            total_active_participations=total_participations,
            remaining_budgets=remaining_budgets,
            round_states=round_states,
            round_budgets=round_budgets,
            total_spent=total_spent,
            unspent_budget=carry,
            unscheduled_budget=total_budget - sum(round_budgets),
            swaps_per_round=swaps_per_round
        )
