"""
Ejecución de un Caso de Control de una Variante desde Archivo JSON (segunda entrega)
Proyecto Semestral 2026-B - Subproyecto 2
Reparto de Presupuesto y Selección de Participantes (Proyecto Red)

Uso:
    python scripts/run_variante.py <archivo_caso.json> [--salida DIR] [--repeticiones R]

Flujo:
    1. Lee y valida el caso (src/core/lector_variante.py).
    2. Ejecuta la variante indicada en el campo "variante" registrando la traza:
         v1             -> Khuller, Moss y Naor (voraz por densidad vs mejor nodo individual)
         v2             -> T rondas con fallas, para cada política de gasto
         v3_aditivo     -> voraz de la Parte 1 sobre w_i (y óptimo exhaustivo de referencia)
         v3_competencia -> voraz por impacto neto, heurística propuesta y óptimo exhaustivo
    3. Mide el tiempo (sin traza, R repeticiones, se reporta la mediana).
    4. Comprueba las restricciones y, si el caso trae "esperado", los valores de control.
    5. Escribe en results/<caso>/ (o en --salida): salida.json y traza.txt.

Código de salida: 0 si todo se cumple, 1 si alguna comprobación falla, 2 si el caso es inválido.
"""

import argparse
import json
import math
import os
import statistics
import sys
import time
from datetime import datetime

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.core.lector_caso import ErrorCaso
from src.core.lector_variante import leer_caso_variante, CasoVariante
from src.variantes.v1_costos_distintos.khuller_greedy import KhullerBudgetedSelector
from src.variantes.v2_multi_ronda_fallas.multi_round_sim import MultiRoundSimulator
from src.variantes.v3_nodos_relacionados.network_effects import NetworkEffectsModeler
from src.parte1_reparto.greedy_budget import GreedyBudgetAllocator

TOL = 1e-9
COTA_KHULLER = 0.5 * (1.0 - 1.0 / math.e)


def medir_ms(funcion, repeticiones: int):
    """Ejecuta 'funcion' R veces y devuelve (mediana_ms, lista_ms)."""
    tiempos = []
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        funcion()
        tiempos.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(tiempos), tiempos


def check(lista, nombre, descripcion, observado, esperado, cumple):
    lista.append({"nombre": nombre, "descripcion": descripcion, "observado": observado,
                  "esperado": esperado, "cumple": bool(cumple)})


def como_lista(asignacion: dict, ids) -> list:
    return [asignacion.get(i, 0) for i in ids]


def fmt(v) -> str:
    return f"{v:.6f}" if isinstance(v, float) else str(v)


# ---------------------------------------------------------------------------
# Variante 1
# ---------------------------------------------------------------------------
def ejecutar_v1(caso: CasoVariante, rep: int):
    L = caso.parametros["L"]
    nodos = caso.nodos
    res = KhullerBudgetedSelector.select(nodos, L, record_trace=True)
    opt_ids, opt_val, factibles = KhullerBudgetedSelector.brute_force_optimum(nodos, L)
    t_med, t_lista = medir_ms(lambda: KhullerBudgetedSelector.select(nodos, L), rep)

    by_id = {n.node_id: n for n in nodos}
    costo = sum(by_id[i].participation_cost for i in res.selected_node_ids)
    mascara = 0
    for i in res.selected_node_ids:
        mascara |= by_id[i].coverage_mask
    razon = res.total_utility / opt_val if opt_val > 0 else 1.0
    m = max((max(n.coverage_elements) for n in nodos if n.coverage_elements), default=-1) + 1

    checks = []
    check(checks, "V1_factible", "costo total de la selección <= L", round(costo, 6), f"<= {L}", costo <= L + TOL)
    check(checks, "V1_sin_repetidos", "la selección no repite nodos", len(res.selected_node_ids),
          len(set(res.selected_node_ids)), len(res.selected_node_ids) == len(set(res.selected_node_ids)))
    check(checks, "V1_utilidad", "f(A) recalculada desde la entrada = f(A) reportada", mascara.bit_count(),
          res.total_utility, mascara.bit_count() == res.total_utility)
    check(checks, "V1_mejor_de_dos", "f(A) = max(f(voraz por densidad), f(mejor nodo individual))",
          res.total_utility, max(res.density_utility, res.singleton_utility),
          res.total_utility == max(res.density_utility, res.singleton_utility))
    check(checks, "V1_cota", "f(A) >= 1/2 (1 - 1/e) * OPT (Khuller, Moss y Naor 1999)", round(razon, 6),
          f">= {COTA_KHULLER:.6f}", razon >= COTA_KHULLER - TOL)
    esp = caso.esperado
    if "seleccion" in esp:
        check(checks, "CTRL_seleccion", "subconjunto del caso de control", sorted(res.selected_node_ids),
              sorted(esp["seleccion"]), sorted(res.selected_node_ids) == sorted(esp["seleccion"]))
    if "utilidad" in esp:
        check(checks, "CTRL_utilidad", "utilidad del caso de control", res.total_utility, esp["utilidad"],
              res.total_utility == esp["utilidad"])
    if "estrategia" in esp:
        check(checks, "CTRL_estrategia", "estrategia ganadora del caso de control", res.chosen_strategy,
              esp["estrategia"], res.chosen_strategy == esp["estrategia"])
    if "optimo" in esp:
        check(checks, "CTRL_optimo", "óptimo exacto del caso de control", opt_val, esp["optimo"],
              opt_val == esp["optimo"])

    n = len(nodos)
    resultado = {
        "seleccion": res.selected_node_ids,
        "utilidad": res.total_utility,
        "costo": costo,
        "estrategia": res.chosen_strategy,
        "voraz_densidad": {"seleccion_en_orden": res.density_node_ids, "utilidad": res.density_utility,
                           "costo": res.density_cost},
        "mejor_nodo_individual": {"id": res.singleton_node_id, "utilidad": res.singleton_utility},
        "optimo_exacto": {"seleccion": opt_ids, "utilidad": opt_val, "subconjuntos_factibles": factibles},
        "razon_vs_optimo": razon,
        "cota_garantizada": COTA_KHULLER,
        "evaluaciones": res.evaluations_count,
        "evaluaciones_cota_superior": n * (n + 1) // 2 + n,
    }
    traza = []
    for st in res.step_traces:
        traza.append(f"Paso {st.step}: f antes = {st.utility_before}, presupuesto restante = {st.remaining_budget:g}")
        for i, (g, c, d) in sorted(st.candidates.items()):
            marca = "  <== elegido" if i == st.chosen_node_id else ""
            traza.append(f"    nodo {i:>3}: ganancia {g:>3}, costo {c:>6g}, densidad {d:.4f}{marca}")
        if st.chosen_node_id is None:
            traza.append("    ningún candidato que quepa tiene ganancia > 0: el voraz se detiene")
        else:
            traza.append(f"    f después = {st.utility_after}")
    traza.append("")
    traza.append(f"Voraz por densidad: {res.density_node_ids}, f = {res.density_utility}, costo = {res.density_cost:g}")
    traza.append("Mejor nodo individual (f({i}) de cada nodo con c_i <= L):")
    for i, v in sorted(res.singleton_values.items()):
        marca = "  <== mejor" if i == res.singleton_node_id else ""
        traza.append(f"    nodo {i:>3}: f = {v}{marca}")
    traza.append(f"Decisión: {res.chosen_strategy} (f = {res.total_utility}); óptimo exacto 2^N = {opt_val} con {opt_ids}")
    tam = {"N": n, "m": m, "L": L}
    return resultado, {"mediana_ms": t_med, "mediciones_ms": t_lista}, traza, checks, tam


# ---------------------------------------------------------------------------
# Variante 2
# ---------------------------------------------------------------------------
def ejecutar_v2(caso: CasoVariante, rep: int):
    p = caso.parametros
    nodos = caso.nodos
    topes = {n.node_id: n.noise_budget_total for n in nodos}
    resultado, tiempos, traza, checks = {"politicas": {}}, {}, [], []

    for pol in p["politicas"]:
        sim = MultiRoundSimulator.run_simulation(nodos, p["T"], p["k"], p["B"], failure_prob=p["q"],
                                                 policy=pol, seed=p["semilla"])
        t_med, t_lista = medir_ms(lambda: MultiRoundSimulator.run_simulation(
            nodos, p["T"], p["k"], p["B"], failure_prob=p["q"], policy=pol, seed=p["semilla"]), rep)
        tiempos[pol] = {"mediana_ms": t_med, "mediciones_ms": t_lista}

        rondas, consumo = [], {i: 0 for i in topes}
        ok_k = ok_disp = ok_gasto = ok_arrastre = True
        anterior = 0
        for st in sim.round_states:
            ok_k &= len(st.selected_nodes) <= p["k"]
            ok_disp &= set(st.selected_nodes) <= set(st.available_nodes)
            ok_disp &= not (set(st.selected_nodes) & st.failed_nodes)
            ok_gasto &= sum(st.budget_allocations.values()) == st.spent_budget <= st.available_budget
            ok_arrastre &= (st.carry_in == anterior and st.available_budget == st.scheduled_budget + st.carry_in
                            and st.carry_out == st.available_budget - st.spent_budget)
            anterior = st.carry_out
            for i, x in st.budget_allocations.items():
                consumo[i] += x
            rondas.append({
                "ronda": st.round_number, "B_t": st.scheduled_budget, "arrastre_entra": st.carry_in,
                "disponible": st.available_budget, "fallan": sorted(st.failed_nodes),
                "nodos_disponibles": st.available_nodes, "seleccion": st.selected_nodes,
                "f_A": st.round_coverage_utility, "asignacion": st.budget_allocations,
                "U_reparto": st.round_budget_utility, "gastado": st.spent_budget, "arrastre_sale": st.carry_out,
            })
        ok_topes = all(consumo[i] <= topes[i] for i in topes)
        cuadre = sim.total_spent + sim.unspent_budget + sim.unscheduled_budget
        check(checks, f"V2_{pol}_cupo", "en cada ronda |A_t| <= k", ok_k, True, ok_k)
        check(checks, f"V2_{pol}_disponibles", "solo se eligen nodos que no fallaron", ok_disp, True, ok_disp)
        check(checks, f"V2_{pol}_gasto", "en cada ronda sum x = gastado <= B_t + arrastre", ok_gasto, True, ok_gasto)
        check(checks, f"V2_{pol}_arrastre", "lo no gastado de la ronda t entra a la ronda t+1", ok_arrastre, True,
              ok_arrastre)
        check(checks, f"V2_{pol}_topes", "ningún nodo gasta más que su presupuesto de ruido B_i", ok_topes, True,
              ok_topes)
        check(checks, f"V2_{pol}_cuadre", "gastado + no gastado + no programado = B", cuadre, p["B"], cuadre == p["B"])

        resultado["politicas"][pol] = {
            "B_t_programado": sim.round_budgets,
            "utilidad_total": sim.cumulative_utility_per_round[-1] if sim.cumulative_utility_per_round else 0.0,
            "utilidad_por_ronda": sim.round_utilities,
            "gastado_total": sim.total_spent,
            "no_gastado_al_final": sim.unspent_budget,
            "no_programado_por_redondeo": sim.unscheduled_budget,
            "participaciones": sim.total_active_participations,
            "consumo_por_nodo": consumo,
            "rondas": rondas,
        }
        traza.append(f"--- Política {pol}: B_t = {sim.round_budgets} ---")
        for r in rondas:
            traza.append(f"Ronda {r['ronda']}: B_t = {r['B_t']}, arrastre entra = {r['arrastre_entra']}, "
                         f"disponible = {r['disponible']}")
            traza.append(f"    fallan {r['fallan']}; disponibles {r['nodos_disponibles']}")
            if r["seleccion"]:
                traza.append(f"    A_t = {r['seleccion']}, f(A_t) = {r['f_A']:g}; x = {r['asignacion']}, "
                             f"U = {r['U_reparto']:.6f}")
            else:
                traza.append("    no hay nodos o presupuesto: no se gasta nada")
            traza.append(f"    gastado = {r['gastado']}, arrastre sale = {r['arrastre_sale']}")
        traza.append(f"Utilidad total {pol}: {resultado['politicas'][pol]['utilidad_total']:.6f}; "
                     f"gastado {sim.total_spent}, no gastado {sim.unspent_budget}, "
                     f"no programado {sim.unscheduled_budget}")
        traza.append("")

    m = max((max(n.coverage_elements) for n in nodos if n.coverage_elements), default=-1) + 1
    tam = {"N": len(nodos), "m": m, "k": p["k"], "T": p["T"], "B": p["B"], "q": p["q"]}
    return resultado, tiempos, traza, checks, tam


# ---------------------------------------------------------------------------
# Variante 3
# ---------------------------------------------------------------------------
def ejecutar_v3_aditivo(caso: CasoVariante, rep: int):
    B, gamma = caso.parametros["B"], caso.parametros["gamma"]
    nodos, grafo = caso.nodos, caso.grafo
    ids = [n.node_id for n in nodos]
    res = NetworkEffectsModeler.solve_additive_case(nodos, grafo, B, gamma, record_trace=True)
    opt_alloc, opt_util, evaluadas = NetworkEffectsModeler.exhaustive_additive_optimum(nodos, grafo, B, gamma)
    t_med, t_lista = medir_ms(lambda: NetworkEffectsModeler.solve_additive_case(nodos, grafo, B, gamma), rep)

    checks = []
    total = sum(res.allocations.values())
    check(checks, "V3A_presupuesto", "sum x_i = B", total, B, total == B)
    check(checks, "V3A_dominio", "x_i enteros >= 0", True, True, all(v >= 0 for v in res.allocations.values()))
    check(checks, "V3A_optimo", "U(voraz) = U(óptimo exhaustivo) con la fórmula original",
          round(res.total_system_utility, 9), round(opt_util, 9), abs(res.total_system_utility - opt_util) <= 1e-7)
    if caso.esperado.get("voraz_es_optimo") is not None:
        igual = abs(res.total_system_utility - opt_util) <= 1e-7
        check(checks, "CTRL_voraz_es_optimo", "valor de control: el voraz es óptimo", igual,
              caso.esperado["voraz_es_optimo"], igual == caso.esperado["voraz_es_optimo"])

    resultado = {
        "asignacion": como_lista(res.allocations, ids),
        "utilidad": res.total_system_utility,
        "optimo_exhaustivo": {"asignacion": como_lista(opt_alloc, ids), "utilidad": opt_util,
                              "asignaciones_evaluadas": evaluadas},
        "grados": {i: grafo.degree(i) for i in ids},
    }
    traza = [f"Utilidad efectiva w_i(x) = u_i(x) + gamma * deg(i) * sqrt(x), gamma = {gamma}",
             "grados: " + ", ".join(f"deg({i}) = {grafo.degree(i)}" for i in ids)]
    for st in res.allocation_traces:
        gan = ", ".join(f"{i}: {g:.4f}" for i, g in sorted(st.available_gains.items()))
        traza.append(f"Unidad {st.unit}: ganancias de w_i disponibles {{{gan}}} -> nodo {st.chosen_node_id} "
                     f"(+{st.chosen_gain:.4f}); x = {como_lista(st.allocations_after, ids)}")
    traza.append(f"Voraz: x = {resultado['asignacion']}, U = {res.total_system_utility:.6f}")
    traza.append(f"Óptimo exhaustivo ({evaluadas} asignaciones con sum x = B): x = "
                 f"{resultado['optimo_exhaustivo']['asignacion']}, U = {opt_util:.6f}")
    tam = {"N": len(nodos), "|E|": grafo.total_edges, "B": B, "gamma": gamma}
    return resultado, {"mediana_ms": t_med, "mediciones_ms": t_lista}, traza, checks, tam


def ejecutar_v3_competencia(caso: CasoVariante, rep: int):
    B, gamma = caso.parametros["B"], caso.parametros["gamma"]
    nodos, grafo = caso.nodos, caso.grafo
    ids = [n.node_id for n in nodos]
    res = NetworkEffectsModeler.solve_competitive_heuristic(nodos, grafo, B, gamma, record_trace=True)
    opt_alloc, opt_util, evaluadas = NetworkEffectsModeler.exhaustive_competitive_optimum(nodos, grafo, B, gamma)
    miope = GreedyBudgetAllocator.allocate(nodos, B).allocations
    miope_util = NetworkEffectsModeler.evaluate_competitive_utility(nodos, grafo, miope, B, gamma)
    t_med, t_lista = medir_ms(lambda: NetworkEffectsModeler.solve_competitive_heuristic(nodos, grafo, B, gamma), rep)
    t_vor, t_vor_l = medir_ms(lambda: NetworkEffectsModeler.solve_competitive_greedy(nodos, grafo, B, gamma), rep)

    checks = []
    total = sum(res.allocations.values())
    check(checks, "V3C_presupuesto", "sum x_i <= B", total, f"<= {B}", total <= B)
    recalculada = NetworkEffectsModeler.evaluate_competitive_utility(nodos, grafo, res.allocations, B, gamma)
    check(checks, "V3C_utilidad", "U recalculada desde la entrada = U reportada", round(recalculada, 9),
          round(res.total_system_utility, 9), abs(recalculada - res.total_system_utility) <= TOL)
    check(checks, "V3C_no_peor_que_voraz", "U(heurística) >= U(voraz)", round(res.total_system_utility, 9),
          f">= {round(res.greedy_utility, 9)}", res.total_system_utility >= res.greedy_utility - TOL)
    esp = caso.esperado
    for clave, nombre, alloc, util in (("voraz", "del voraz", res.greedy_allocations, res.greedy_utility),
                                       ("optimo", "del óptimo", opt_alloc, opt_util),
                                       ("heuristica", "de la heurística", res.allocations,
                                        res.total_system_utility)):
        if clave not in esp:
            continue
        if "asignacion" in esp[clave]:
            obs = como_lista(alloc, ids)
            check(checks, f"CTRL_{clave}_asignacion", f"asignación {nombre} en el caso de control", obs,
                  esp[clave]["asignacion"], obs == esp[clave]["asignacion"])
        if "utilidad" in esp[clave]:
            check(checks, f"CTRL_{clave}_utilidad", f"utilidad {nombre} en el caso de control", round(util, 9),
                  esp[clave]["utilidad"], abs(util - esp[clave]["utilidad"]) <= 1e-7)

    resultado = {
        "voraz_impacto_neto": {"asignacion": como_lista(res.greedy_allocations, ids), "utilidad": res.greedy_utility},
        "mejor_nodo_unico": {"asignacion": como_lista(res.concentration_allocations, ids),
                             "utilidad": res.concentration_utility},
        "heuristica_propuesta": {"asignacion": como_lista(res.allocations, ids), "utilidad": res.total_system_utility,
                                 "estrategia": res.chosen_strategy},
        "optimo_exhaustivo": {"asignacion": como_lista(opt_alloc, ids), "utilidad": opt_util,
                              "asignaciones_evaluadas": evaluadas},
        "voraz_miope_parte1": {"asignacion": como_lista(miope, ids), "utilidad": miope_util},
    }
    traza = [f"Factor de congestión F(s) = max(0, 1 - gamma * s / B), gamma = {gamma}, B = {B}",
             "Aristas: " + ", ".join(f"{u}-{v}" for u, v in caso.aristas),
             "1) Voraz por impacto neto:"]
    for st in res.step_traces:
        gan = ", ".join(f"{i}: {g:.4f}" for i, g in sorted(st.net_gains.items()))
        if st.chosen_node_id is None:
            traza.append(f"    Unidad {st.unit}: Delta_neto {{{gan}}} -> ninguno > 0, se detiene")
        else:
            traza.append(f"    Unidad {st.unit}: Delta_neto {{{gan}}} -> nodo {st.chosen_node_id}; "
                         f"x = {como_lista(st.allocations_after, ids)}")
    traza.append(f"    Resultado: x = {resultado['voraz_impacto_neto']['asignacion']}, U = {res.greedy_utility:.6f}")
    traza.append("2) Mejor concentración en un solo nodo (x = t * e_i):")
    for ct in res.concentration_traces:
        traza.append(f"    nodo {ct.node_id}: mejor t = {ct.best_t}, U = {ct.utility:.6f}")
    traza.append(f"3) Heurística propuesta = mejor de (1) y (2): {res.chosen_strategy}, "
                 f"x = {resultado['heuristica_propuesta']['asignacion']}, U = {res.total_system_utility:.6f}")
    traza.append(f"Óptimo exhaustivo ({evaluadas} asignaciones con sum x <= B): "
                 f"x = {resultado['optimo_exhaustivo']['asignacion']}, U = {opt_util:.6f}")
    traza.append(f"Referencia, voraz miope de la Parte 1 (ignora la interferencia): "
                 f"x = {resultado['voraz_miope_parte1']['asignacion']}, U = {miope_util:.6f}")
    tam = {"N": len(nodos), "|E|": grafo.total_edges, "B": B, "gamma": gamma}
    tiempos = {"heuristica_mediana_ms": t_med, "heuristica_mediciones_ms": t_lista,
               "voraz_mediana_ms": t_vor, "voraz_mediciones_ms": t_vor_l}
    return resultado, tiempos, traza, checks, tam


EJECUTORES = {
    "v1": ejecutar_v1,
    "v2": ejecutar_v2,
    "v3_aditivo": ejecutar_v3_aditivo,
    "v3_competencia": ejecutar_v3_competencia,
}


def escribir_traza(salida: dict, lineas_traza: list, ruta: str) -> None:
    lineas = ["=" * 78,
              f" TRAZA DEL CASO DE CONTROL '{salida['caso']}' ({salida['variante']})",
              "=" * 78,
              f" Archivo: {salida['archivo']}",
              f" Fecha:   {salida['fecha']}",
              f" Tamaño de la entrada: " + ", ".join(f"{k} = {v}" for k, v in salida["tamano_entrada"].items())]
    if salida["descripcion"]:
        lineas.append(f" Descripción: {salida['descripcion']}")
    lineas.append("-" * 78)
    lineas.extend(lineas_traza)
    lineas.append("-" * 78)
    lineas.append(" Tiempos (mediana, ms): " + ", ".join(
        f"{k} = {fmt(v)}" for k, v in salida["tiempos_ms"].items() if not isinstance(v, (list, dict))))
    for nombre, t in salida["tiempos_ms"].items():
        if isinstance(t, dict):
            lineas.append(f"   {nombre}: mediana = {t['mediana_ms']:.4f} ms")
    lineas.append("-" * 78)
    lineas.append(" Comprobaciones:")
    for c in salida["comprobaciones"]:
        lineas.append(f"   [{'CUMPLE' if c['cumple'] else 'FALLA '}] {c['nombre']}: {c['descripcion']} "
                      f"(observado {c['observado']}, esperado {c['esperado']})")
    lineas.append(f" Resultado global: {'TODAS LAS COMPROBACIONES SE CUMPLEN' if salida['todas_cumplen'] else 'HAY COMPROBACIONES QUE FALLAN'}")
    lineas.append("=" * 78)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Ejecuta un caso de control de una variante con traza.")
    parser.add_argument("archivo", help="Ruta del archivo JSON del caso de control")
    parser.add_argument("--salida", help="Carpeta de salida (por defecto results/<caso>/)")
    parser.add_argument("--repeticiones", type=int, default=5, help="Repeticiones para medir el tiempo (defecto 5)")
    args = parser.parse_args()
    if args.repeticiones < 1:
        print("ERROR: --repeticiones debe ser >= 1")
        return 2

    try:
        caso = leer_caso_variante(args.archivo)
    except ErrorCaso as e:
        print(f"ERROR EN EL CASO: {e}")
        return 2

    resultado, tiempos, lineas_traza, checks, tam = EJECUTORES[caso.variante](caso, args.repeticiones)
    todas = all(c["cumple"] for c in checks)
    salida = {
        "caso": caso.nombre,
        "variante": caso.variante,
        "descripcion": caso.descripcion,
        "archivo": os.path.relpath(os.path.abspath(caso.archivo), project_root).replace("\\", "/"),
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "tamano_entrada": tam,
        "parametros": caso.parametros,
        "resultado": resultado,
        "tiempos_ms": {"repeticiones": args.repeticiones, **tiempos},
        "comprobaciones": checks,
        "todas_cumplen": todas,
    }

    carpeta = args.salida or os.path.join(project_root, "results", caso.nombre)
    os.makedirs(carpeta, exist_ok=True)
    ruta_json = os.path.join(carpeta, "salida.json")
    ruta_traza = os.path.join(carpeta, "traza.txt")
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    escribir_traza(salida, lineas_traza, ruta_traza)

    print(f"Caso '{caso.nombre}' ({caso.variante}): " + ", ".join(f"{k} = {v}" for k, v in tam.items()))
    for linea in lineas_traza[-4:]:
        if linea:
            print("  " + linea.strip())
    fallas = [c["nombre"] for c in checks if not c["cumple"]]
    print(f"  Comprobaciones: {len(checks) - len(fallas)}/{len(checks)} cumplen"
          + (f" (fallan: {', '.join(fallas)})" if fallas else ""))
    print(f"  Salida: {ruta_json}")
    print(f"  Traza:  {ruta_traza}")
    return 0 if todas else 1


if __name__ == "__main__":
    sys.exit(main())
