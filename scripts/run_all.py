"""
Script Principal de Ejecución y Validación Integral
Proyecto Semestral 2026-B - Subproyecto 2
Reparto de Presupuesto y Selección de Participantes (Proyecto Red)
Análisis y Diseño de Algoritmos (ADA)

Ejecuta todas las fases del proyecto:
1. Verificación de optimalidad exacta de la Parte 1 (Voraz vs Programación Dinámica).
2. Verificación de la cota teórica (1 - 1/e) de la Parte 2 (Voraz vs Fuerza Bruta C(N, k)).
3. Benchmarking de tiempos para >= 5 tamaños crecientes de entrada y ajuste de curvas T(n).
4. Ejecución, validación y medición (>= 5 tamaños vs T(n)) de las 3 Variantes Obligatorias.
5. Generación de todas las gráficas para el informe técnico en results/figures/.
"""

import sys
import os

# Asegurar que el directorio raíz del proyecto esté en el PYTHONPATH
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.core.data_generator import SyntheticInstanceGenerator
from src.experiments.benchmark_runner import BenchmarkRunner
from src.experiments.plot_generator import PlotGenerator
from src.variantes.v1_costos_distintos.khuller_greedy import KhullerBudgetedSelector
from src.variantes.v2_multi_ronda_fallas.multi_round_sim import MultiRoundSimulator
from src.variantes.v3_nodos_relacionados.network_effects import NetworkEffectsModeler


def print_header(title: str) -> None:
    print("\n" + "=" * 78)
    print(f" {title.center(76)} ")
    print("=" * 78)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print_header("PROYECTO SEMESTRAL 2026-B: ANÁLISIS Y DISEÑO DE ALGORITMOS")
    print(" Subproyecto 2 — Reparto de Presupuesto y Selección de Participantes")
    print(" Ejecutando pipeline completo de validación formal y experimental...")

    # -----------------------------------------------------------------
    # FASE 1: Verificación de Optimalidad Exacta de la Parte 1
    # -----------------------------------------------------------------
    print_header("FASE 1: PARTE 1 — VERIFICACIÓN DE OPTIMALIDAD EXACTA DEL VORAZ")
    p1_check = BenchmarkRunner.verify_optimality_parte1(num_nodes=8, budget=25, seed=42)
    print(f" • Parámetros de prueba: N = {p1_check['num_nodes']} nodos, Presupuesto B = {p1_check['budget']} unidades")
    print(f" • Utilidad Algoritmo Voraz (Max-Heap): {p1_check['greedy_utility']:.6f}")
    print(f" • Utilidad Programación Dinámica Exacta:  {p1_check['dp_utility']:.6f}")
    print(f" • Diferencia Absoluta:                   {p1_check['absolute_difference']:.8e}")
    if p1_check["is_exact_optimal"]:
        print(" [RESULTADO]: ¡OPTIMALIDAD VERIFICADA AL 100%! El voraz alcanza exactamente el optimo global.")
    else:
        print(" [ALERTA]: Discrepancia detectada.")

    # -----------------------------------------------------------------
    # FASE 2: Verificación de la Cota de Aproximación (1 - 1/e) Parte 2
    # -----------------------------------------------------------------
    print_header("FASE 2: PARTE 2 — VERIFICACIÓN DE LA COTA SUBMODULAR (1 - 1/e)")
    submod_records = BenchmarkRunner.verify_submodular_ratio_parte2(
        num_instances=30,
        n=14,
        k=4,
        universe_size=25,
        base_seed=123
    )
    bound_val = submod_records[0]["nemhauser_bound"]
    print(f" • Cota Teórica de Nemhauser et al. (1978): (1 - 1/e) >= {bound_val:.4f} (63.21%)")
    print(f" {'Instancia':<10} | {'f(Voraz)':<10} | {'f(Optimo)':<10} | {'Ratio':<10} | {'Cota Cumplida':<15}")
    print(" " + "-" * 65)

    all_passed = True
    for rec in submod_records:
        passed = rec["satisfies_bound"]
        all_passed = all_passed and passed
        status = "SI (OK)" if passed else "NO (FALLA)"
        print(f" #{rec['instance_id']:<9} | {rec['f_greedy']:<10} | {rec['f_optimal']:<10} | {rec['empirical_ratio']:<10.4f} | {status:<15}")

    ratios = [rec["empirical_ratio"] for rec in submod_records]
    print(f" • Resumen: {len(ratios)} instancias, {sum(r < 1 - 1e-12 for r in ratios)} con voraz < óptimo, "
          f"razón mínima {min(ratios):.4f}, razón media {sum(ratios) / len(ratios):.4f}")
    if all_passed:
        print(" [RESULTADO]: ¡TODAS las instancias respetan estrictamente la cota teorica (1 - 1/e)!")
    PlotGenerator.plot_submodular_ratio_validation(submod_records)
    print(" -> Grafica guardada: results/figures/submodular_ratio_validation.png")

    # -----------------------------------------------------------------
    # FASE 3: Benchmarks de Tiempo y Ajuste contra Curvas Teóricas T(n)
    # -----------------------------------------------------------------
    print_header("FASE 3: BENCHMARKS DE ESCALABILIDAD EN >= 5 TAMAÑOS CRECIENTES")
    test_sizes = [50, 100, 200, 400, 800, 1600]

    print("\n --- Ejecutando Benchmarks de la Parte 1 (Max-Heap Voraz O(N + B log N)) ---")
    p1_bench = BenchmarkRunner.benchmark_parte1_reparto(n_sizes=test_sizes, b_multiplier=5, repetitions=3)
    print(f" {'N':<8} | {'B (5*N)':<10} | {'Tiempo Medido (ms)':<22} | {'Operaciones Heap':<18}")
    print(" " + "-" * 65)
    for n, b, t_sec, ops in zip(p1_bench["n_values"], p1_bench["b_values"], p1_bench["mean_times_seconds"], p1_bench["operations_counts"]):
        print(f" {n:<8} | {b:<10} | {t_sec * 1000.0:<22.4f} | {ops:<18}")
    PlotGenerator.plot_parte1_empirical_vs_theory(p1_bench)
    print(" -> Grafica guardada: results/figures/part1_time_vs_theory.png")

    print("\n --- Ejecutando Benchmarks de la Parte 2 (Voraz Submodular O(N * k)) ---")
    p2_bench = BenchmarkRunner.benchmark_parte2_seleccion(n_sizes=test_sizes, k_ratio=0.1, repetitions=3)
    print(f" {'N':<8} | {'k (0.1*N)':<10} | {'Tiempo Medido (ms)':<22} | {'Evaluaciones Submodulares':<25}")
    print(" " + "-" * 72)
    for n, k, t_sec, evals in zip(p2_bench["n_values"], p2_bench["k_values"], p2_bench["mean_times_seconds"], p2_bench["evaluations_counts"]):
        print(f" {n:<8} | {k:<10} | {t_sec * 1000.0:<22.4f} | {evals:<25}")
    PlotGenerator.plot_parte2_empirical_vs_theory(p2_bench)
    print(" -> Grafica guardada: results/figures/part2_time_vs_theory.png")

    # -----------------------------------------------------------------
    # FASE 4: Variante 1 — Nodos con Costos Heterogéneos (Khuller 1999)
    # -----------------------------------------------------------------
    print_header("FASE 4: VARIANTE 1 — BUDGETED MAXIMUM COVERAGE (KHULLER ET AL., 1999)")
    v1_nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=40, universe_size=80, seed=42)
    cost_budget = 30.0
    v1_res = KhullerBudgetedSelector.select(v1_nodes, cost_budget)
    print(f" • Presupuesto de Costo L: {cost_budget}")
    print(f" • Voraz por densidad: f = {v1_res.density_utility}; mejor nodo individual: f = {v1_res.singleton_utility}")
    print(f" • Estrategia Ganadora:   {v1_res.chosen_strategy}")
    print(f" • Nodos Seleccionados:   {v1_res.selected_node_ids}")
    print(f" • Utilidad Alcanzada:    {v1_res.total_utility}")
    print(f" • Costo Invertido:       {v1_res.total_cost_spent:.2f} / {v1_res.budget_limit}")

    v1_records = BenchmarkRunner.verify_khuller_ratio(num_instances=30, n=12)
    v1_ratios = [r["empirical_ratio"] for r in v1_records]
    print(f" • Validación contra el óptimo 2^N (30 instancias, N = 12, L = 30% de la suma de costos):")
    print(f"   razón mínima {min(v1_ratios):.4f}, media {sum(v1_ratios) / len(v1_ratios):.4f}, "
          f"{sum(r < 1 - 1e-12 for r in v1_ratios)} por debajo del óptimo; cota 1/2 (1 - 1/e) = {v1_records[0]['bound']:.4f}")
    if all(r["satisfies_bound"] for r in v1_records):
        print(" [RESULTADO]: todas las instancias respetan la cota de Khuller, Moss y Naor.")

    print("\n --- Medición de la Variante 1: T(N, tau) = O(N^2 tau), m = 8000 fijo (tau = 125) ---")
    v1_bench = BenchmarkRunner.benchmark_variante1(repetitions=3)
    print(f" {'N':<6} | {'nodos elegidos':<15} | {'evaluaciones':<13} | {'Tiempo (ms)':<12} | {'t / (N^2 tau) (ns)':<18}")
    print(" " + "-" * 75)
    for n, s, ev, t, term in zip(v1_bench["n_values"], v1_bench["selected_counts"], v1_bench["evaluations_counts"],
                                 v1_bench["mean_times_seconds"], v1_bench["theoretical_terms"]):
        print(f" {n:<6} | {s:<15} | {ev:<13} | {t * 1000.0:<12.3f} | {t / term * 1e9:<18.4f}")
    fit = PlotGenerator.plot_variant_time_vs_theory(
        v1_bench, "Variante 1 (Khuller): tiempo medido vs $O(N^2 \\tau)$", "Curva $c \\cdot N^2 \\tau$",
        "Número de nodos N (m = 8000, L = suma de costos)", "results/figures/variant1_time_vs_theory.png")
    print(f" -> Ajuste c = {fit['c']:.3e} s, R^2 = {fit['r2']:.4f}. Grafica: results/figures/variant1_time_vs_theory.png")

    # -----------------------------------------------------------------
    # FASE 5: Variante 2 — T Rondas con Fallas Estocásticas y Políticas
    # -----------------------------------------------------------------
    print_header("FASE 5: VARIANTE 2 — SIMULACIÓN DINÁMICA MULTI-RONDA CON FALLAS")
    v2_nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=50, default_noise_budget=200, seed=77)
    total_rounds = 12
    k_cupo = 8
    b_total = 624   # múltiplo de T = 12 y de T(T+1)/2 = 78: ninguna política pierde unidades por redondeo
    q_falla = 0.1

    sims = {}
    for pol in ("uniform", "front_loaded"):
        sims[pol] = MultiRoundSimulator.run_simulation(
            nodes=v2_nodes,
            total_rounds=total_rounds,
            k=k_cupo,
            total_budget=b_total,
            failure_prob=q_falla,
            policy=pol,
            seed=101
        )
    print(f" • Rondas evaluadas: T = {total_rounds}, Cupo k = {k_cupo}, Presupuesto Global B = {b_total}, q = {q_falla}")
    print(" • Presupuesto de ruido por nodo B_i = 200 (tope en cada ronda); lo no gastado pasa a la ronda siguiente")
    for pol, nombre in (("uniform", "Uniforme floor(B/T)"), ("front_loaded", "Concentrada (T - t + 1)")):
        s = sims[pol]
        print(f" • {nombre:<24}: B_t = {s.round_budgets}")
        print(f"   utilidad acumulada = {s.cumulative_utility_per_round[-1]:.2f}, gastado = {s.total_spent}, "
              f"no gastado = {s.unspent_budget}, no programado = {s.unscheduled_budget}")
    PlotGenerator.plot_variant2_simulation(sims["uniform"], sims["front_loaded"])
    print(" -> Grafica guardada: results/figures/variant2_multi_round_policies.png")

    print("\n --- Medición de la Variante 2: O(T (N k tau + N + B log N)), T = 5, k = 0.1N, B = 5N, m = 150 ---")
    v2_bench = BenchmarkRunner.benchmark_variante2(n_sizes=[50, 100, 200, 400, 800, 1600], repetitions=3)
    print(f" {'N':<6} | {'k':<5} | {'B':<6} | {'Tiempo (ms)':<12} | {'t / T(n) (ns)':<14}")
    print(" " + "-" * 55)
    for n, k, b, t, term in zip(v2_bench["n_values"], v2_bench["k_values"], v2_bench["b_values"],
                                v2_bench["mean_times_seconds"], v2_bench["theoretical_terms"]):
        print(f" {n:<6} | {k:<5} | {b:<6} | {t * 1000.0:<12.3f} | {t / term * 1e9:<14.4f}")
    fit = PlotGenerator.plot_variant_time_vs_theory(
        v2_bench, "Variante 2 (T rondas): tiempo medido vs $O(T(Nk\\tau + N + B\\log N))$",
        "Curva $c \\cdot T(Nk\\tau + N + B\\log N)$", "Número de nodos N (T = 5, k = 0.1N, B = 5N)",
        "results/figures/variant2_time_vs_theory.png")
    print(f" -> Ajuste c = {fit['c']:.3e} s, R^2 = {fit['r2']:.4f}. Grafica: results/figures/variant2_time_vs_theory.png")

    # -----------------------------------------------------------------
    # FASE 6: Variante 3 — Nodos Relacionados en Grafo
    # -----------------------------------------------------------------
    print_header("FASE 6: VARIANTE 3 — GRAFO DE NODOS (ADITIVO VS COMPETITIVO)")
    # Caso Aditivo
    v3_nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=10, seed=99)
    v3_graph = SyntheticInstanceGenerator.generate_graph(num_nodes=10, edge_probability=0.25, seed=99)
    res_additive = NetworkEffectsModeler.solve_additive_case(v3_nodes, v3_graph, total_budget=30, gamma=0.2)
    print(f" • Caso Aditivo (Sinergia): Utilidad Total = {res_additive.total_system_utility:.2f} (Voraz con Max-Heap es OPTIMO)")
    add_records = BenchmarkRunner.verify_additive_optimality(num_instances=10)
    print(f" • Voraz vs óptimo exhaustivo (10 grafos aleatorios, N = 4, B = 6): "
          f"{sum(r['equal'] for r in add_records)}/10 coinciden")

    # Caso de competencia: control de la guía y contraejemplo adicional
    control = NetworkEffectsModeler.run_control_case()
    print(" • Caso de control de la guía (2 nodos, gamma = 1, B = 2, u_A = (0,6,7), u_B = (0,5,9)):")
    print(f"   - Voraz por impacto neto: {control['greedy_allocation']} -> Utilidad = {control['greedy_utility']:.2f}")
    print(f"   - Heurística propuesta:   {control['heuristic_allocation']} -> Utilidad = {control['heuristic_utility']:.2f}"
          f" ({control['heuristic_strategy']})")
    print(f"   - Óptimo exhaustivo:      {control['optimal_allocation']} -> Utilidad = {control['optimal_utility']:.2f}")
    print(f"   - Voraz miope (Parte 1):  {control['greedy_miope_allocation']} -> Utilidad = {control['greedy_miope_utility']:.2f}")
    PlotGenerator.plot_variant3_counterexample(control)
    print(" -> Grafica guardada: results/figures/variant3_counterexample.png")

    star = NetworkEffectsModeler.run_counterexample()
    print(" • Contraejemplo adicional en estrella (3 nodos, gamma = 0.9, B = 2): la heurística tampoco es siempre óptima")
    print(f"   - Voraz por impacto neto: {star['greedy_allocation']} -> {star['greedy_utility']:.2f}; "
          f"heurística: {star['heuristic_allocation']} -> {star['heuristic_utility']:.2f}; "
          f"óptimo: {star['optimal_allocation']} -> {star['optimal_utility']:.2f}")

    print("\n --- Medición de la Variante 3, caso aditivo: O(N + |E| + B log N), B = 5N, grado medio 4 ---")
    v3a_bench = BenchmarkRunner.benchmark_variante3_aditivo(repetitions=5)
    print(f" {'N':<6} | {'|E|':<6} | {'B':<6} | {'Tiempo (ms)':<12} | {'t / T(n) (ns)':<14}")
    print(" " + "-" * 55)
    for n, e, b, t, term in zip(v3a_bench["n_values"], v3a_bench["edge_counts"], v3a_bench["b_values"],
                                v3a_bench["mean_times_seconds"], v3a_bench["theoretical_terms"]):
        print(f" {n:<6} | {e:<6} | {b:<6} | {t * 1000.0:<12.3f} | {t / term * 1e9:<14.4f}")
    fit = PlotGenerator.plot_variant_time_vs_theory(
        v3a_bench, "Variante 3 (aditivo): tiempo medido vs $O(N + |E| + B\\log N)$",
        "Curva $c \\cdot (N + |E| + B\\log N)$", "Número de nodos N (B = 5N, grado medio 4)",
        "results/figures/variant3_additive_time_vs_theory.png")
    print(f" -> Ajuste c = {fit['c']:.3e} s, R^2 = {fit['r2']:.4f}. Grafica: results/figures/variant3_additive_time_vs_theory.png")

    print("\n --- Medición de la Variante 3, competencia (heurística): O(B (N + |E|)), B = N, grado medio 4 ---")
    v3c_bench = BenchmarkRunner.benchmark_variante3_competencia(repetitions=3)
    print(f" {'N':<6} | {'|E|':<6} | {'B':<6} | {'unidades':<9} | {'Tiempo (ms)':<12} | {'t / T(n) (ns)':<14}")
    print(" " + "-" * 67)
    for n, e, b, u, t, term in zip(v3c_bench["n_values"], v3c_bench["edge_counts"], v3c_bench["b_values"],
                                   v3c_bench["units_spent"], v3c_bench["mean_times_seconds"],
                                   v3c_bench["theoretical_terms"]):
        print(f" {n:<6} | {e:<6} | {b:<6} | {u:<9} | {t * 1000.0:<12.3f} | {t / term * 1e9:<14.4f}")
    fit = PlotGenerator.plot_variant_time_vs_theory(
        v3c_bench, "Variante 3 (competencia): tiempo medido vs $O(B(N + |E|))$",
        "Curva $c \\cdot B(N + |E|)$", "Número de nodos N (B = N, grado medio 4)",
        "results/figures/variant3_competitive_time_vs_theory.png")
    print(f" -> Ajuste c = {fit['c']:.3e} s, R^2 = {fit['r2']:.4f}. Grafica: results/figures/variant3_competitive_time_vs_theory.png")

    print_header("¡EJECUCIÓN COMPLETADA EXITOSAMENTE!")
    print(" Todas las fases del proyecto se ejecutaron, verificaron y graficaron.")
    print(" Consulte 'results/figures/' para las visualizaciones generadas.")
    print("=" * 78 + "\n")


if __name__ == "__main__":
    main()

