"""
Módulo de Selección de Participantes - Algoritmo Voraz Submodular
Proyecto Semestral 2026-B - Subproyecto 2 (Parte 2)

Implementa el algoritmo voraz para maximización submodular con restricción de cardinalidad k.
Garantía Teórica: f(A_k) >= (1 - 1/e) * f(A*) aprox 63.2% de la utilidad óptima (Nemhauser et al., 1978).

Complejidad Temporal Teórica:
T(N, k, tau) = O(N * k * tau)
donde tau es el costo de evaluación de la ganancia marginal. Con representación
en vector de bits (bitset de enteros nativos), tau = O(ceil(m / 64)).
"""

from typing import List, Set, Tuple, Dict
from dataclasses import dataclass, field
from src.core.models import FederatedNode


@dataclass
class SelectionStepTrace:
    """
    Traza de un paso j del voraz submodular (solo se llena si record_trace=True).
    Registra la ganancia marginal f(A_{j-1} U {v}) - f(A_{j-1}) de TODOS los
    candidatos evaluados en el paso y cuál fue elegido.
    """
    step: int                              # Número de paso j (1..k)
    utility_before: int                    # f(A_{j-1})
    candidate_gains: Dict[int, int]        # node_id -> ganancia marginal en este paso
    chosen_node_id: int                    # Nodo elegido v_j (argmax de candidate_gains)
    chosen_gain: int                       # Ganancia marginal del nodo elegido
    utility_after: int                     # f(A_j)
    selected_so_far: List[int]             # A_j en orden de elección


@dataclass
class SelectionResult:
    """Resultado de la selección voraz submodular."""
    selected_node_ids: List[int]       # IDs de los k nodos seleccionados en orden de elección
    total_coverage_utility: int        # Cardinalidad de la unión |bigcup_{i in A} S_i|
    marginal_gains: List[int]          # Ganancia marginal aportada en cada uno de los k pasos
    evaluations_count: int             # Número total de evaluaciones de la función submodular
    step_traces: List[SelectionStepTrace] = field(default_factory=list)  # Traza por paso (opcional)


class SubmodularGreedySelector:
    """
    Selector voraz submodular para el problema de cobertura de datos en Aprendizaje Federado.
    """

    @staticmethod
    def select_participants(
        candidates: List[FederatedNode],
        k: int,
        record_trace: bool = False
    ) -> SelectionResult:
        """
        Selecciona un subconjunto de tamaño k de nodos candidatos para maximizar la cobertura conjunta.

        :param candidates: Lista de N nodos disponibles.
        :param k: Cupo máximo de nodos a seleccionar (1 <= k <= N).
        :param record_trace: Si es True, guarda en step_traces la ganancia marginal de cada
                             candidato en cada paso. No altera la decisión del algoritmo; se
                             deja desactivado en los benchmarks para no sesgar los tiempos.
        :return: SelectionResult con los nodos seleccionados y estadísticas.
        """
        num_candidates = len(candidates)
        if k <= 0 or num_candidates == 0:
            return SelectionResult(
                selected_node_ids=[],
                total_coverage_utility=0,
                marginal_gains=[],
                evaluations_count=0
            )

        k = min(k, num_candidates)
        selected_nodes: List[int] = []
        selected_indices_set: Set[int] = set()
        current_combined_mask: int = 0
        current_utility: int = 0

        marginal_gains_list: List[int] = []
        total_evaluations: int = 0
        step_traces: List[SelectionStepTrace] = []

        # Mapeo de índice a nodo para acceso rápido
        nodes_list = list(candidates)

        for step in range(k):
            best_gain = -1
            best_candidate_idx = -1
            best_new_mask = current_combined_mask
            step_gains: Dict[int, int] = {}  # Solo se usa si record_trace=True

            for idx in range(num_candidates):
                if idx in selected_indices_set:
                    continue

                node = nodes_list[idx]
                candidate_mask = node.coverage_mask

                # Unión lógica a nivel de bits: O(1) operaciones máquina
                union_mask = current_combined_mask | candidate_mask
                # int.bit_count() calcula el número de bits en 1 en tiempo de instrucción POPCNT O(1)
                new_utility = union_mask.bit_count()
                marginal_gain = new_utility - current_utility

                total_evaluations += 1
                if record_trace:
                    step_gains[node.node_id] = marginal_gain

                if marginal_gain > best_gain:
                    best_gain = marginal_gain
                    best_candidate_idx = idx
                    best_new_mask = union_mask

            if best_candidate_idx == -1:
                # No quedan candidatos que aporten ganancia
                break

            # Confirmar la selección del mejor candidato
            selected_indices_set.add(best_candidate_idx)
            chosen_node = nodes_list[best_candidate_idx]
            selected_nodes.append(chosen_node.node_id)
            utility_before = current_utility
            current_combined_mask = best_new_mask
            current_utility = current_combined_mask.bit_count()
            marginal_gains_list.append(best_gain)

            if record_trace:
                step_traces.append(SelectionStepTrace(
                    step=step + 1,
                    utility_before=utility_before,
                    candidate_gains=step_gains,
                    chosen_node_id=chosen_node.node_id,
                    chosen_gain=best_gain,
                    utility_after=current_utility,
                    selected_so_far=list(selected_nodes)
                ))

        return SelectionResult(
            selected_node_ids=selected_nodes,
            total_coverage_utility=current_utility,
            marginal_gains=marginal_gains_list,
            evaluations_count=total_evaluations,
            step_traces=step_traces
        )

