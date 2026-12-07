"""
Módulo de Benchmarking y Validación Experimental
Proyecto Semestral 2026-B - Subproyecto 2

Ejecuta mediciones reproducibles de tiempo real de ejecución en al menos 5 tamaños
crecientes de n (N y B para Parte 1; N y k para Parte 2), midiendo con time.perf_counter
sobre múltiples repeticiones, y contrasta los resultados contra las funciones teóricas T(n).
"""

import time
import math
from typing import List, Dict, Tuple, Any
from src.core.models import FederatedNode
from src.core.data_generator import SyntheticInstanceGenerator
from src.parte1_reparto.greedy_budget import GreedyBudgetAllocator
from src.parte1_reparto.brute_force_budget import DynamicProgrammingBudgetAllocator
from src.parte2_seleccion.submodular_greedy import SubmodularGreedySelector
from src.parte2_seleccion.brute_force_selection import BruteForceSelector
from src.variantes.v1_costos_distintos.khuller_greedy import KhullerBudgetedSelector
from src.variantes.v2_multi_ronda_fallas.multi_round_sim import MultiRoundSimulator
from src.variantes.v3_nodos_relacionados.network_effects import NetworkEffectsModeler


class BenchmarkRunner:
    """
    Motor de pruebas experimentales y verificación de cotas asintóticas.
    """

    @staticmethod
    def benchmark_parte1_reparto(
        n_sizes: List[int] = None,
        b_multiplier: int = 5,
        repetitions: int = 5,
        seed: int = 42
    ) -> Dict[str, Any]:
        """
        Ejecuta benchmarks de la Parte 1 para valores crecientes de N y B.
        Verifica que el tiempo empírico sigue la función teórica T(N, B) = O(N + B * log N).
        """
        if n_sizes is None:
            n_sizes = [50, 100, 200, 400, 800, 1600]

        results = {
            "n_values": [],
            "b_values": [],
            "theoretical_terms": [],  # N + B * log2(N)
            "mean_times_seconds": [],
            "std_times_seconds": [],
            "operations_counts": []
        }

        for n in n_sizes:
            b = n * b_multiplier
            nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=n, seed=seed)

            times = []
            ops = 0
            for rep in range(repetitions):
                t_start = time.perf_counter()
                alloc_res = GreedyBudgetAllocator.allocate(nodes, b)
                t_end = time.perf_counter()
                times.append(t_end - t_start)
                ops = alloc_res.heap_operations_count

            mean_t = sum(times) / len(times)
            variance = sum((t - mean_t) ** 2 for t in times) / len(times)
            std_t = math.sqrt(variance)

            theor_term = n + b * math.log2(max(2, n))

            results["n_values"].append(n)
            results["b_values"].append(b)
            results["theoretical_terms"].append(theor_term)
            results["mean_times_seconds"].append(mean_t)
            results["std_times_seconds"].append(std_t)
            results["operations_counts"].append(ops)

        return results

    @staticmethod
    def benchmark_parte2_seleccion(
        n_sizes: List[int] = None,
        k_ratio: float = 0.1,
        universe_size: int = 150,
        repetitions: int = 5,
        seed: int = 42
    ) -> Dict[str, Any]:
        """
        Ejecuta benchmarks de la Parte 2 para valores crecientes de N y k.
        Verifica que el tiempo empírico sigue la función teórica T(N, k) = O(N * k).
        """
        if n_sizes is None:
            n_sizes = [50, 100, 200, 400, 800, 1600]

        results = {
            "n_values": [],
            "k_values": [],
            "theoretical_terms": [],  # N * k
            "mean_times_seconds": [],
            "std_times_seconds": [],
            "evaluations_counts": []
        }

        for n in n_sizes:
            k = max(2, int(n * k_ratio))
            nodes = SyntheticInstanceGenerator.generate_nodes(
                num_nodes=n,
                universe_size=universe_size,
                seed=seed
            )

            times = []
            evals = 0
            for rep in range(repetitions):
                t_start = time.perf_counter()
                sel_res = SubmodularGreedySelector.select_participants(nodes, k)
                t_end = time.perf_counter()
                times.append(t_end - t_start)
                evals = sel_res.evaluations_count

            mean_t = sum(times) / len(times)
            variance = sum((t - mean_t) ** 2 for t in times) / len(times)
            std_t = math.sqrt(variance)

            theor_term = n * k

            results["n_values"].append(n)
            results["k_values"].append(k)
            results["theoretical_terms"].append(theor_term)
            results["mean_times_seconds"].append(mean_t)
            results["std_times_seconds"].append(std_t)
            results["evaluations_counts"].append(evals)

        return results

    @staticmethod
    def verify_optimality_parte1(num_nodes: int = 6, budget: int = 20, seed: int = 42) -> Dict[str, Any]:
        """
        Contrasta el Algoritmo Voraz contra Programación Dinámica exacta en Parte 1.
        """
        nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=num_nodes, seed=seed)
        
        # Algoritmo Voraz
        greedy_res = GreedyBudgetAllocator.allocate(nodes, budget)
        
        # Programación Dinámica
        dp_alloc, dp_util = DynamicProgrammingBudgetAllocator.allocate(nodes, budget)

        abs_diff = abs(greedy_res.total_utility - dp_util)
        is_exact = abs_diff < 1e-6

        return {
            "num_nodes": num_nodes,
            "budget": budget,
            "greedy_utility": greedy_res.total_utility,
            "dp_utility": dp_util,
            "absolute_difference": abs_diff,
            "is_exact_optimal": is_exact,
            "greedy_allocations": greedy_res.allocations,
            "dp_allocations": dp_alloc
        }

    @staticmethod
    def verify_submodular_ratio_parte2(
        num_instances: int = 8,
        n: int = 14,
        k: int = 4,
        universe_size: int = 30,
        base_seed: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Calcula el ratio empírico f(A_voraz) / f(A*) contrastándolo contra la cota
        teórica (1 - 1/e) aprox 0.63212 en múltiples instancias sintéticas.
        """
        verification_records = []
        nemhauser_bound = 1.0 - (1.0 / math.e)  # aprox 0.6321205588

        for idx in range(num_instances):
            current_seed = base_seed + idx * 7
            nodes = SyntheticInstanceGenerator.generate_nodes(
                num_nodes=n,
                universe_size=universe_size,
                avg_elements_per_node=6,
                seed=current_seed
            )

            # Solución Voraz
            voraz_res = SubmodularGreedySelector.select_participants(nodes, k)
            f_voraz = voraz_res.total_coverage_utility

            # Solución Óptima por Fuerza Bruta C(N, k)
            _, f_opt, total_combos = BruteForceSelector.find_optimal(nodes, k)

            ratio = (f_voraz / f_opt) if f_opt > 0 else 1.0
            satisfies_bound = (ratio >= nemhauser_bound - 1e-9)

            verification_records.append({
                "instance_id": idx + 1,
                "n": n,
                "k": k,
                "combinations_evaluated": total_combos,
                "f_greedy": f_voraz,
                "f_optimal": f_opt,
                "empirical_ratio": ratio,
                "nemhauser_bound": nemhauser_bound,
                "satisfies_bound": satisfies_bound
            })

        return verification_records


    # -----------------------------------------------------------------
    # Mediciones de las variantes (segunda entrega)
    # -----------------------------------------------------------------
    @staticmethod
    def _medir(funcion, repetitions: int) -> Tuple[float, float, Any]:
        """Ejecuta 'funcion' R veces; devuelve (media_s, desviación_s, último resultado)."""
        times, last = [], None
        for _ in range(repetitions):
            t0 = time.perf_counter()
            last = funcion()
            times.append(time.perf_counter() - t0)
        mean_t = sum(times) / len(times)
        std_t = math.sqrt(sum((t - mean_t) ** 2 for t in times) / len(times))
        return mean_t, std_t, last

    @staticmethod
    def _registro_vacio(*extra: str) -> Dict[str, List[Any]]:
        base = ["n_values", "theoretical_terms", "mean_times_seconds", "std_times_seconds"]
        return {clave: [] for clave in base + list(extra)}

    @classmethod
    def benchmark_variante1(
        cls,
        n_sizes: List[int] = None,
        universe_size: int = 8000,
        repetitions: int = 3,
        seed: int = 42
    ) -> Dict[str, Any]:
        """
        Variante 1 (Khuller): T(N, tau) = O(N^2 * tau).
        Se fija m (y por tanto tau = ceil(m / 64)) y se hace crecer N. Con m = 8000 y unos 6
        elementos por nodo casi no hay solapamiento, y con L = suma de todos los costos el voraz por
        densidad agrega Theta(N) nodos: se ejerce el peor caso cuadrático.
        Término teórico: N^2 * tau. Se registran también las evaluaciones de ganancia contadas.
        """
        if n_sizes is None:
            n_sizes = [50, 100, 200, 400, 800]
        results = cls._registro_vacio("m_values", "tau_values", "selected_counts", "evaluations_counts")
        for n in n_sizes:
            m = universe_size
            nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=n, universe_size=m,
                                                              avg_elements_per_node=6, seed=seed)
            L = sum(node.participation_cost for node in nodes)
            mean_t, std_t, res = cls._medir(lambda: KhullerBudgetedSelector.select(nodes, L), repetitions)
            tau = math.ceil(m / 64)
            results["n_values"].append(n)
            results["m_values"].append(m)
            results["tau_values"].append(tau)
            results["theoretical_terms"].append(n * n * tau)
            results["mean_times_seconds"].append(mean_t)
            results["std_times_seconds"].append(std_t)
            results["selected_counts"].append(len(res.density_node_ids))
            results["evaluations_counts"].append(res.evaluations_count)
        return results

    @classmethod
    def benchmark_variante2(
        cls,
        n_sizes: List[int] = None,
        total_rounds: int = 5,
        k_ratio: float = 0.1,
        b_multiplier: int = 5,
        universe_size: int = 150,
        failure_prob: float = 0.1,
        policy: str = "uniform",
        repetitions: int = 3,
        seed: int = 42
    ) -> Dict[str, Any]:
        """
        Variante 2 (T rondas con fallas): T(T, N, k, B, tau) = O(T * (N k tau + N + B log N)).
        Se fija T y m (tau = ceil(m / 64)) y se hace crecer N con k = 0.1 N y B = 5 N.
        Término teórico: T * (N k tau + N + B log2 N).
        """
        if n_sizes is None:
            n_sizes = [50, 100, 200, 400, 800]
        results = cls._registro_vacio("k_values", "b_values", "t_values")
        tau = math.ceil(universe_size / 64)
        for n in n_sizes:
            k = max(2, int(n * k_ratio))
            b = b_multiplier * n
            nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=n, universe_size=universe_size,
                                                              default_noise_budget=10 * b, seed=seed)
            mean_t, std_t, _ = cls._medir(lambda: MultiRoundSimulator.run_simulation(
                nodes, total_rounds, k, b, failure_prob=failure_prob, policy=policy, seed=seed), repetitions)
            term = total_rounds * (n * k * tau + n + b * math.log2(max(2, n)))
            results["n_values"].append(n)
            results["k_values"].append(k)
            results["b_values"].append(b)
            results["t_values"].append(total_rounds)
            results["theoretical_terms"].append(term)
            results["mean_times_seconds"].append(mean_t)
            results["std_times_seconds"].append(std_t)
        return results

    @classmethod
    def benchmark_variante3_aditivo(
        cls,
        n_sizes: List[int] = None,
        b_multiplier: int = 5,
        avg_degree: float = 4.0,
        gamma: float = 0.2,
        repetitions: int = 3,
        seed: int = 42
    ) -> Dict[str, Any]:
        """
        Variante 3, caso aditivo: construir las w_i cuesta O(N) (deg(i) es O(1)), el voraz sobre
        las w_i O(N + B log N) y la evaluación de U con la doble suma O(N + |E|).
        Término teórico: N + |E| + B log2 N, con B = 5 N y grafo G(N, p) de grado medio 4.
        """
        if n_sizes is None:
            n_sizes = [100, 200, 400, 800, 1600]
        results = cls._registro_vacio("b_values", "edge_counts")
        for n in n_sizes:
            b = b_multiplier * n
            nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=n, seed=seed)
            graph = SyntheticInstanceGenerator.generate_graph(num_nodes=n, edge_probability=avg_degree / n,
                                                              seed=seed)
            mean_t, std_t, _ = cls._medir(lambda: NetworkEffectsModeler.solve_additive_case(
                nodes, graph, b, gamma), repetitions)
            edges = graph.total_edges
            results["n_values"].append(n)
            results["b_values"].append(b)
            results["edge_counts"].append(edges)
            results["theoretical_terms"].append(n + edges + b * math.log2(max(2, n)))
            results["mean_times_seconds"].append(mean_t)
            results["std_times_seconds"].append(std_t)
        return results

    @classmethod
    def benchmark_variante3_competencia(
        cls,
        n_sizes: List[int] = None,
        b_multiplier: int = 1,
        avg_degree: float = 4.0,
        gamma: float = 0.2,
        repetitions: int = 3,
        seed: int = 42
    ) -> Dict[str, Any]:
        """
        Variante 3, caso de competencia (heurística propuesta): T(N, B, |E|) = O(B (N + |E|)).
        Con gamma = 0.2 el factor de congestión nunca llega a 0 y el voraz gasta las B unidades,
        así que se ejerce el término completo. B = N y grafo G(N, p) de grado medio 4.
        Término teórico: B * (N + |E|).
        """
        if n_sizes is None:
            n_sizes = [50, 100, 200, 400, 800]
        results = cls._registro_vacio("b_values", "edge_counts", "units_spent")
        for n in n_sizes:
            b = b_multiplier * n
            nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=n, seed=seed)
            graph = SyntheticInstanceGenerator.generate_graph(num_nodes=n, edge_probability=avg_degree / n,
                                                              seed=seed)
            mean_t, std_t, res = cls._medir(lambda: NetworkEffectsModeler.solve_competitive_heuristic(
                nodes, graph, b, gamma), repetitions)
            edges = graph.total_edges
            results["n_values"].append(n)
            results["b_values"].append(b)
            results["edge_counts"].append(edges)
            results["units_spent"].append(sum(res.greedy_allocations.values()))
            results["theoretical_terms"].append(b * (n + edges))
            results["mean_times_seconds"].append(mean_t)
            results["std_times_seconds"].append(std_t)
        return results

    @staticmethod
    def verify_khuller_ratio(
        num_instances: int = 30,
        n: int = 12,
        universe_size: int = 30,
        budget_fraction: float = 0.3,
        base_seed: int = 500
    ) -> List[Dict[str, Any]]:
        """
        Variante 1: contrasta f(Khuller) / f(óptimo por 2^N) contra la cota 1/2 (1 - 1/e).
        L = budget_fraction * (suma de costos) de cada instancia.
        """
        bound = 0.5 * (1.0 - 1.0 / math.e)
        records = []
        for idx in range(num_instances):
            seed = base_seed + idx * 11
            nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=n, universe_size=universe_size,
                                                              avg_elements_per_node=6, seed=seed)
            L = round(budget_fraction * sum(node.participation_cost for node in nodes), 1)
            res = KhullerBudgetedSelector.select(nodes, L)
            _, f_opt, _ = KhullerBudgetedSelector.brute_force_optimum(nodes, L)
            ratio = res.total_utility / f_opt if f_opt > 0 else 1.0
            records.append({
                "instance_id": idx + 1, "n": n, "L": L, "f_khuller": res.total_utility, "f_optimal": f_opt,
                "strategy": res.chosen_strategy, "empirical_ratio": ratio, "bound": bound,
                "satisfies_bound": ratio >= bound - 1e-9
            })
        return records

    @staticmethod
    def verify_additive_optimality(
        num_instances: int = 10,
        n: int = 4,
        budget: int = 6,
        gamma: float = 0.5,
        base_seed: int = 900
    ) -> List[Dict[str, Any]]:
        """
        Variante 3, caso aditivo: compara el voraz sobre las w_i con el óptimo exhaustivo calculado
        con la fórmula original (doble suma) en instancias pequeñas con grafo aleatorio.
        """
        records = []
        for idx in range(num_instances):
            seed = base_seed + idx
            nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=n, seed=seed)
            graph = SyntheticInstanceGenerator.generate_graph(num_nodes=n, edge_probability=0.5, seed=seed)
            res = NetworkEffectsModeler.solve_additive_case(nodes, graph, budget, gamma)
            _, opt, evaluated = NetworkEffectsModeler.exhaustive_additive_optimum(nodes, graph, budget, gamma)
            records.append({
                "instance_id": idx + 1, "edges": graph.total_edges, "greedy": res.total_system_utility,
                "optimal": opt, "evaluated": evaluated,
                "equal": abs(res.total_system_utility - opt) <= 1e-7
            })
        return records
