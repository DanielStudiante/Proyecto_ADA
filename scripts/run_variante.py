"""
Ejecución de un Caso de Control de una Variante desde Archivo JSON (segunda entrega)
Proyecto Semestral 2026-B - Subproyecto 2
Reparto de Presupuesto y Selección de Participantes (Proyecto Red)

Uso:
    python scripts/run_variante.py <archivo_caso.json> [--salida DIR] [--repeticiones R]

Acepta dos formatos de entrada (ver src/core/lector_variante.py):
    - el del equipo (data/casos/variantes/), un caso por archivo;
    - el de los datos de prueba de la profesora (data/casos/docente/), con ids de texto,
      fallas fijadas por ronda, h por tabla y topes por nodo; el archivo de la variante 3
      trae dos casos (aditivo y competencia) y se ejecutan ambos.

Flujo:
    1. Lee y valida el caso (src/core/lector_variante.py).
    2. Ejecuta la variante indicada en el campo "variante" registrando la traza:
         v1             -> Khuller, Moss y Naor (voraz por densidad vs mejor nodo individual)
         v2             -> T rondas con fallas, para cada política de gasto
         v3_aditivo     -> voraz de la Parte 1 sobre w_i (y óptimo exhaustivo de referencia)
         v3_competencia -> voraz por impacto neto, heurística propuesta y óptimo exhaustivo
    3. Mide el tiempo (sin traza, R repeticiones, se reporta la mediana).
    4. Comprueba las restricciones y, si el caso trae "esperado", los valores de control.
    5. Escribe en results/<caso>/ (o en --salida): salida.json y traza.txt; si el archivo
       trae varios casos, cada uno va en su propia subcarpeta.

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
from src.core.lector_variante import leer_casos_variante, CasoVariante
from src.core.models import TabularUtilityFunction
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


# Ids en la salida: en el formato docente se muestran los ids del archivo (N01, ...);
# en el formato del equipo los ids ya son enteros 0..N-1 y la salida no cambia.
def nombre(caso: CasoVariante, i):
    return caso.etiqueta(i) if caso.etiquetas else i


def nombres(caso: CasoVariante, lista) -> list:
    return [nombre(caso, i) for i in lista]


def por_nodo(caso: CasoVariante, d: dict) -> dict:
    return {nombre(caso, i): v for i, v in d.items()}


def asignacion_salida(caso: CasoVariante, asignacion: dict, ids):
    """Vector x en el orden de los nodos (equipo) o diccionario id_original -> x (docente)."""
    if caso.etiquetas:
        return {nombre(caso, i): asignacion.get(i, 0) for i in ids}
    return como_lista(asignacion, ids)


def x_traza(caso: CasoVariante, asignacion: dict, ids) -> str:
    if caso.etiquetas:
        return "{" + ", ".join(f"{nombre(caso, i)}: {asignacion[i]}" for i in ids if asignacion.get(i, 0)) + "}"
    return str(como_lista(asignacion, ids))


LIMITE_ENUMERACION = 100_000   # asignaciones candidatas máximas para el óptimo exhaustivo


def texto_cantidad(n: int) -> str:
    """Enteros enormes en notación científica para que la salida sea legible."""
    return f"{float(n):.1e}" if n > 10 ** 9 else str(n)


def candidatas_enumeracion(ids, B: int, topes) -> int:
    """Número de vectores x con 0 <= x_i <= min(B, tope_i) que recorre la enumeración."""
    return math.prod(min(B, topes.get(i, B)) + 1 if topes else B + 1 for i in ids)


# ---------------------------------------------------------------------------
# Variante 1
# ---------------------------------------------------------------------------
def ejecutar_v1(caso: CasoVariante, rep: int):
    L = caso.parametros["L"]
    nodos = caso.nodos
    res = KhullerBudgetedSelector.select(nodos, L, record_trace=True)
    # El óptimo exacto recorre 2^N subconjuntos: solo se calcula en instancias pequeñas.
    enumera = 2 ** len(nodos) <= LIMITE_ENUMERACION
    if enumera:
        opt_ids, opt_val, factibles = KhullerBudgetedSelector.brute_force_optimum(nodos, L)
    t_med, t_lista = medir_ms(lambda: KhullerBudgetedSelector.select(nodos, L), rep)

    by_id = {n.node_id: n for n in nodos}
    costo = sum(by_id[i].participation_cost for i in res.selected_node_ids)
    mascara = 0
    for i in res.selected_node_ids:
        mascara |= by_id[i].coverage_mask
    razon = (res.total_utility / opt_val if opt_val > 0 else 1.0) if enumera else None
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
    if enumera:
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
    if "optimo" in esp and enumera:
        check(checks, "CTRL_optimo", "óptimo exacto del caso de control", opt_val, esp["optimo"],
              opt_val == esp["optimo"])

    n = len(nodos)
    resultado = {
        "seleccion": nombres(caso, res.selected_node_ids),
        "utilidad": res.total_utility,
        "costo": costo,
        "estrategia": res.chosen_strategy,
        "voraz_densidad": {"seleccion_en_orden": nombres(caso, res.density_node_ids), "utilidad": res.density_utility,
                           "costo": res.density_cost},
        "mejor_nodo_individual": {"id": nombre(caso, res.singleton_node_id) if res.singleton_node_id is not None
                                  else None, "utilidad": res.singleton_utility},
        "optimo_exacto": ({"seleccion": nombres(caso, opt_ids), "utilidad": opt_val, "subconjuntos_factibles": factibles}
                          if enumera else {"omitido": f"2^{n} subconjuntos > {LIMITE_ENUMERACION}"}),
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
            traza.append(f"    nodo {nombre(caso, i):>3}: ganancia {g:>3}, costo {c:>6g}, densidad {d:.4f}{marca}")
        if st.chosen_node_id is None:
            traza.append("    ningún candidato que quepa tiene ganancia > 0: el voraz se detiene")
        else:
            traza.append(f"    f después = {st.utility_after}")
    traza.append("")
    traza.append(f"Voraz por densidad: {nombres(caso, res.density_node_ids)}, f = {res.density_utility}, "
                 f"costo = {res.density_cost:g}")
    traza.append("Mejor nodo individual (f({i}) de cada nodo con c_i <= L):")
    for i, v in sorted(res.singleton_values.items()):
        marca = "  <== mejor" if i == res.singleton_node_id else ""
        traza.append(f"    nodo {nombre(caso, i):>3}: f = {v}{marca}")
    if enumera:
        traza.append(f"Decisión: {res.chosen_strategy} (f = {res.total_utility}); óptimo exacto 2^N = {opt_val} "
                     f"con {nombres(caso, opt_ids)}")
    else:
        traza.append(f"Decisión: {res.chosen_strategy} (f = {res.total_utility}); óptimo exacto omitido "
                     f"(2^{n} subconjuntos > {LIMITE_ENUMERACION})")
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

    fijas = caso.fallas_fijas   # formato docente: nodos caídos dados por ronda (no se sortean)
    for pol in p["politicas"]:
        sim = MultiRoundSimulator.run_simulation(nodos, p["T"], p["k"], p["B"], failure_prob=p["q"],
                                                 policy=pol, seed=p["semilla"], fixed_failures=fijas)
        t_med, t_lista = medir_ms(lambda: MultiRoundSimulator.run_simulation(
            nodos, p["T"], p["k"], p["B"], failure_prob=p["q"], policy=pol, seed=p["semilla"],
            fixed_failures=fijas), rep)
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
                "disponible": st.available_budget, "fallan": nombres(caso, sorted(st.failed_nodes)),
                "nodos_disponibles": nombres(caso, st.available_nodes), "seleccion": nombres(caso, st.selected_nodes),
                "f_A": st.round_coverage_utility, "asignacion": por_nodo(caso, st.budget_allocations),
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
            "consumo_por_nodo": por_nodo(caso, consumo),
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
    tam = {"N": len(nodos), "m": m, "k": p["k"], "T": p["T"], "B": p["B"]}
    if fijas is not None:
        tam["fallas"] = "fijadas por ronda"
    else:
        tam["q"] = p["q"]
    return resultado, tiempos, traza, checks, tam


# ---------------------------------------------------------------------------
# Variante 3
# ---------------------------------------------------------------------------
def ejecutar_v3_aditivo(caso: CasoVariante, rep: int):
    B, gamma = caso.parametros["B"], caso.parametros["gamma"]
    nodos, grafo = caso.nodos, caso.grafo
    ids = [n.node_id for n in nodos]
    topes = caso.topes
    h = TabularUtilityFunction(caso.h_tabla).evaluate if caso.h_tabla is not None else None
    res = NetworkEffectsModeler.solve_additive_case(nodos, grafo, B, gamma, record_trace=True, h=h, caps=topes)
    pd_alloc, pd_util = NetworkEffectsModeler.dp_additive_optimum(nodos, grafo, B, gamma, h=h, caps=topes)
    candidatas = candidatas_enumeracion(ids, B, topes)
    enumera = candidatas <= LIMITE_ENUMERACION
    if enumera:
        opt_alloc, opt_util, evaluadas = NetworkEffectsModeler.exhaustive_additive_optimum(
            nodos, grafo, B, gamma, h=h, caps=topes)
    t_med, t_lista = medir_ms(lambda: NetworkEffectsModeler.solve_additive_case(
        nodos, grafo, B, gamma, h=h, caps=topes), rep)

    checks = []
    total = sum(res.allocations.values())
    objetivo = min(B, sum(min(B, topes.get(i, B)) for i in ids)) if topes else B
    if topes:
        check(checks, "V3A_presupuesto", "sum x_i = min(B, sum de topes)", total, objetivo, total == objetivo)
        ok_topes = all(res.allocations.get(i, 0) <= topes.get(i, B) for i in ids)
        check(checks, "V3A_topes", "x_i <= presupuesto_total_nodo de cada nodo", ok_topes, True, ok_topes)
    else:
        check(checks, "V3A_presupuesto", "sum x_i = B", total, B, total == B)
    check(checks, "V3A_dominio", "x_i enteros >= 0", True, True, all(v >= 0 for v in res.allocations.values()))
    if enumera:
        check(checks, "V3A_optimo", "U(voraz) = U(óptimo exhaustivo) con la fórmula original",
              round(res.total_system_utility, 9), round(opt_util, 9),
              abs(res.total_system_utility - opt_util) <= 1e-7)
    check(checks, "V3A_optimo_pd", "U(voraz) = U(óptimo por programación dinámica sobre w_i)",
          round(res.total_system_utility, 9), round(pd_util, 9), abs(res.total_system_utility - pd_util) <= 1e-7)
    if caso.esperado.get("voraz_es_optimo") is not None:
        igual = abs(res.total_system_utility - pd_util) <= 1e-7
        check(checks, "CTRL_voraz_es_optimo", "valor de control: el voraz es óptimo", igual,
              caso.esperado["voraz_es_optimo"], igual == caso.esperado["voraz_es_optimo"])

    resultado = {
        "asignacion": asignacion_salida(caso, res.allocations, ids),
        "utilidad": res.total_system_utility,
        "optimo_programacion_dinamica": {"asignacion": asignacion_salida(caso, pd_alloc, ids), "utilidad": pd_util},
        "grados": {nombre(caso, i): grafo.degree(i) for i in ids},
    }
    if enumera:
        resultado["optimo_exhaustivo"] = {"asignacion": asignacion_salida(caso, opt_alloc, ids), "utilidad": opt_util,
                                          "asignaciones_evaluadas": evaluadas}
    else:
        resultado["optimo_exhaustivo"] = {"omitido": f"{texto_cantidad(candidatas)} candidatas > {LIMITE_ENUMERACION}; "
                                                     "se usa la programación dinámica como referencia exacta"}
    if topes:
        resultado["topes"] = por_nodo(caso, topes)
    h_txt = f"h(x) dada por tabla {caso.h_tabla}" if caso.h_tabla is not None else "h(x) = sqrt(x)"
    traza = [f"Utilidad efectiva w_i(x) = u_i(x) + gamma * deg(i) * h(x), gamma = {gamma}, {h_txt}",
             "grados: " + ", ".join(f"deg({nombre(caso, i)}) = {grafo.degree(i)}" for i in ids)]
    if topes:
        traza.append("topes x_i <= " + ", ".join(f"{nombre(caso, i)}: {c}" for i, c in sorted(topes.items())))
    for st in res.allocation_traces:
        gan = ", ".join(f"{nombre(caso, i)}: {g:.4f}" for i, g in sorted(st.available_gains.items()))
        traza.append(f"Unidad {st.unit}: ganancias de w_i disponibles {{{gan}}} -> nodo "
                     f"{nombre(caso, st.chosen_node_id)} (+{st.chosen_gain:.4f}); "
                     f"x = {x_traza(caso, st.allocations_after, ids)}")
    traza.append(f"Voraz: x = {x_traza(caso, res.allocations, ids)}, U = {res.total_system_utility:.6f}")
    traza.append(f"Óptimo por programación dinámica: x = {x_traza(caso, pd_alloc, ids)}, U = {pd_util:.6f}")
    if enumera:
        traza.append(f"Óptimo exhaustivo ({evaluadas} asignaciones con sum x = {objetivo}): x = "
                     f"{x_traza(caso, opt_alloc, ids)}, U = {opt_util:.6f}")
    else:
        traza.append(f"Óptimo exhaustivo omitido: {texto_cantidad(candidatas)} candidatas > {LIMITE_ENUMERACION}")
    tam = {"N": len(nodos), "|E|": grafo.total_edges, "B": B, "gamma": gamma}
    return resultado, {"mediana_ms": t_med, "mediciones_ms": t_lista}, traza, checks, tam


def ejecutar_v3_competencia(caso: CasoVariante, rep: int):
    B, gamma = caso.parametros["B"], caso.parametros["gamma"]
    nodos, grafo = caso.nodos, caso.grafo
    ids = [n.node_id for n in nodos]
    topes = caso.topes
    res = NetworkEffectsModeler.solve_competitive_heuristic(nodos, grafo, B, gamma, record_trace=True, caps=topes)
    candidatas = candidatas_enumeracion(ids, B, topes)
    enumera = candidatas <= LIMITE_ENUMERACION
    if enumera:
        opt_alloc, opt_util, evaluadas = NetworkEffectsModeler.exhaustive_competitive_optimum(
            nodos, grafo, B, gamma, caps=topes)
    miope = GreedyBudgetAllocator.allocate(nodos, B, caps=topes).allocations
    miope_util = NetworkEffectsModeler.evaluate_competitive_utility(nodos, grafo, miope, B, gamma)
    t_med, t_lista = medir_ms(lambda: NetworkEffectsModeler.solve_competitive_heuristic(
        nodos, grafo, B, gamma, caps=topes), rep)
    t_vor, t_vor_l = medir_ms(lambda: NetworkEffectsModeler.solve_competitive_greedy(
        nodos, grafo, B, gamma, caps=topes), rep)

    checks = []
    total = sum(res.allocations.values())
    check(checks, "V3C_presupuesto", "sum x_i <= B", total, f"<= {B}", total <= B)
    if topes:
        ok_topes = all(res.allocations.get(i, 0) <= topes.get(i, B) for i in ids)
        check(checks, "V3C_topes", "x_i <= presupuesto_total_nodo de cada nodo", ok_topes, True, ok_topes)
    recalculada = NetworkEffectsModeler.evaluate_competitive_utility(nodos, grafo, res.allocations, B, gamma)
    check(checks, "V3C_utilidad", "U recalculada desde la entrada = U reportada", round(recalculada, 9),
          round(res.total_system_utility, 9), abs(recalculada - res.total_system_utility) <= TOL)
    check(checks, "V3C_no_peor_que_voraz", "U(heurística) >= U(voraz)", round(res.total_system_utility, 9),
          f">= {round(res.greedy_utility, 9)}", res.total_system_utility >= res.greedy_utility - TOL)
    esp = caso.esperado
    comparaciones = [("voraz", "del voraz", res.greedy_allocations, res.greedy_utility),
                     ("heuristica", "de la heurística", res.allocations, res.total_system_utility)]
    if enumera:
        comparaciones.insert(1, ("optimo", "del óptimo", opt_alloc, opt_util))
    for clave, desc, alloc, util in comparaciones:
        if clave not in esp:
            continue
        if "asignacion" in esp[clave]:
            obs = como_lista(alloc, ids)
            check(checks, f"CTRL_{clave}_asignacion", f"asignación {desc} en el caso de control", obs,
                  esp[clave]["asignacion"], obs == esp[clave]["asignacion"])
        if "utilidad" in esp[clave]:
            check(checks, f"CTRL_{clave}_utilidad", f"utilidad {desc} en el caso de control", round(util, 9),
                  esp[clave]["utilidad"], abs(util - esp[clave]["utilidad"]) <= 1e-7)

    resultado = {
        "voraz_impacto_neto": {"asignacion": asignacion_salida(caso, res.greedy_allocations, ids),
                               "utilidad": res.greedy_utility},
        "mejor_nodo_unico": {"asignacion": asignacion_salida(caso, res.concentration_allocations, ids),
                             "utilidad": res.concentration_utility},
        "heuristica_propuesta": {"asignacion": asignacion_salida(caso, res.allocations, ids),
                                 "utilidad": res.total_system_utility, "estrategia": res.chosen_strategy},
        "optimo_exhaustivo": ({"asignacion": asignacion_salida(caso, opt_alloc, ids), "utilidad": opt_util,
                               "asignaciones_evaluadas": evaluadas} if enumera else
                              {"omitido": f"{texto_cantidad(candidatas)} candidatas > {LIMITE_ENUMERACION}"}),
        "voraz_miope_parte1": {"asignacion": asignacion_salida(caso, miope, ids), "utilidad": miope_util},
    }
    if topes:
        resultado["topes"] = por_nodo(caso, topes)
    traza = [f"Factor de congestión F(s) = max(0, 1 - gamma * s / B), gamma = {gamma}, B = {B}",
             "Aristas: " + ", ".join(f"{nombre(caso, u)}-{nombre(caso, v)}" for u, v in caso.aristas)]
    if topes:
        traza.append("topes x_i <= " + ", ".join(f"{nombre(caso, i)}: {c}" for i, c in sorted(topes.items())))
    traza.append("1) Voraz por impacto neto:")
    for st in res.step_traces:
        gan = ", ".join(f"{nombre(caso, i)}: {g:.4f}" for i, g in sorted(st.net_gains.items()))
        if st.chosen_node_id is None:
            traza.append(f"    Unidad {st.unit}: Delta_neto {{{gan}}} -> ninguno > 0, se detiene")
        else:
            traza.append(f"    Unidad {st.unit}: Delta_neto {{{gan}}} -> nodo {nombre(caso, st.chosen_node_id)}; "
                         f"x = {x_traza(caso, st.allocations_after, ids)}")
    traza.append(f"    Resultado: x = {x_traza(caso, res.greedy_allocations, ids)}, U = {res.greedy_utility:.6f}")
    traza.append("2) Mejor concentración en un solo nodo (x = t * e_i):")
    for ct in res.concentration_traces:
        traza.append(f"    nodo {nombre(caso, ct.node_id)}: mejor t = {ct.best_t}, U = {ct.utility:.6f}")
    traza.append(f"3) Heurística propuesta = mejor de (1) y (2): {res.chosen_strategy}, "
                 f"x = {x_traza(caso, res.allocations, ids)}, U = {res.total_system_utility:.6f}")
    if enumera:
        traza.append(f"Óptimo exhaustivo ({evaluadas} asignaciones con sum x <= B): "
                     f"x = {x_traza(caso, opt_alloc, ids)}, U = {opt_util:.6f}")
    else:
        traza.append(f"Óptimo exhaustivo omitido: {texto_cantidad(candidatas)} candidatas > {LIMITE_ENUMERACION}")
    traza.append(f"Referencia, voraz miope de la Parte 1 (ignora la interferencia): "
                 f"x = {x_traza(caso, miope, ids)}, U = {miope_util:.6f}")
    regla = caso.parametros.get("regla")
    if regla:   # reglas de la sustentación sobre la asignación de la siguiente unidad
        M = NetworkEffectsModeler
        extra = {}
        if regla == 1:
            alloc, u, cambios = M.rule_move_to_neighbor(nodos, grafo, res.greedy_allocations, B, gamma, topes)
            repartos = [(alloc, u)]
            extra["cambios"] = [f"{nombre(caso, i)} -> {nombre(caso, j)}" for i, j in cambios]
            check(checks, "R1_no_peor", "U(regla 1) >= U(voraz)", round(u, 9), f">= {round(res.greedy_utility, 9)}",
                  u >= res.greedy_utility - TOL)
        elif regla == 2:
            repartos = [(a, M.evaluate_competitive_utility(nodos, grafo, a, B, gamma))
                        for a in M.rule_two_best(nodos, grafo, B, gamma, topes)]
        else:
            grupos, mitad = M.rule_split(nodos, grafo, B, gamma, topes)
            repartos = [(r.allocations, r.total_system_utility) for r in grupos]
            extra["grupos"] = [nombres(caso, ids[:mitad]), nombres(caso, ids[mitad:])]
            for k, (a, _) in enumerate(repartos):
                fuera = [i for i in ids if a[i] > 0 and nombre(caso, i) not in extra["grupos"][k]]
                check(checks, f"R3_grupo{k + 1}_solo_suyos", f"el grupo {k + 1} solo da unidades a sus nodos",
                      len(fuera), 0, not fuera)
        elegido = max(range(len(repartos)), key=lambda k: (repartos[k][1], -k))
        for k, (a, u) in enumerate(repartos, start=1):
            rec = M.evaluate_competitive_utility(nodos, grafo, a, B, gamma)
            ok = sum(a.values()) <= B and abs(rec - u) <= TOL and (not topes or all(a[i] <= topes.get(i, B) for i in ids))
            check(checks, f"R{regla}_reparto{k}", f"reparto {k}: sum x <= B, topes y U recalculada", round(rec, 9),
                  round(u, 9), ok)
            traza.append(f"Regla {regla}, reparto {k}: x = {x_traza(caso, a, ids)}, U = {u:.6f}")
        traza.append(f"Regla {regla}: se devuelve el reparto {elegido + 1}")
        resultado["regla"] = {"numero": regla, "devuelto": elegido + 1, **extra,
                              "repartos": [{"asignacion": asignacion_salida(caso, a, ids), "utilidad": u}
                                           for a, u in repartos]}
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


ESTRATEGIAS = {
    "density_greedy": "voraz por utilidad/costo",
    "best_singleton": "mejor nodo individual",
    "voraz_impacto_neto": "voraz por impacto neto",
    "mejor_nodo_unico": "mejor concentración en un solo nodo",
}
POLITICAS_TXT = {"uniform": "Gasto uniforme, B_t = floor(B/T)",
                 "front_loaded": "Gasto concentrado al inicio, B_t proporcional a T - t + 1"}


def texto_asignacion(asignacion) -> str:
    """(2, 0) para el formato del equipo; {N09: 2, ...} (solo x > 0) para el formato docente."""
    if isinstance(asignacion, dict):
        return "{" + ", ".join(f"{i}: {x}" for i, x in asignacion.items() if x) + "}"
    return "(" + ", ".join(str(x) for x in asignacion) + ")"


def texto_lista(lista) -> str:
    return "[" + ", ".join(str(i) for i in lista) + "]"


def resumen_consola(caso: CasoVariante, r: dict) -> list:
    """Líneas que se muestran en la terminal: subconjunto o asignación y valor de cada solución."""
    v = caso.variante
    if v == "v1":
        vd, mn = r["voraz_densidad"], r["mejor_nodo_individual"]
        lineas = [f"Solución 1, voraz por utilidad/costo: A = {texto_lista(vd['seleccion_en_orden'])}, "
                  f"f = {vd['utilidad']}, costo = {vd['costo']:g}",
                  f"Solución 2, mejor nodo individual:   A = [{mn['id']}], f = {mn['utilidad']}",
                  f"Se devuelve: {ESTRATEGIAS[r['estrategia']]} -> A = {texto_lista(r['seleccion'])}, f = {r['utilidad']}, "
                  f"costo = {r['costo']:g} <= L = {caso.parametros['L']:g}"]
        op = r["optimo_exacto"]
        lineas.append(f"Óptimo exacto: f = {op['utilidad']} con {texto_lista(op['seleccion'])}" if "utilidad" in op
                      else f"Óptimo exacto: omitido ({op['omitido']})")
        return lineas
    if v == "v2":
        p = caso.parametros
        fallas = ("fallas fijadas por ronda en el archivo" if caso.fallas_fijas is not None
                  else f"q = {p['q']}, semilla = {p['semilla']}")
        lineas = [f"Ambas políticas usan las mismas fallas ({fallas})."]
        for pol, d in r["politicas"].items():
            lineas.append(f"{POLITICAS_TXT.get(pol, pol)}: B_t = {d['B_t_programado']}")
            for rd in d["rondas"]:
                lineas.append(f"   Ronda {rd['ronda']}: A_t = {texto_lista(rd['seleccion'])}, f(A_t) = {rd['f_A']:g}; "
                              f"x = {texto_asignacion(rd['asignacion'])}, gastado = {rd['gastado']}, "
                              f"U_t = {rd['U_reparto']:g}; ronda = {rd['f_A'] + rd['U_reparto']:g}")
            lineas.append(f"   Utilidad total = sum(f(A_t) + U_t) = {d['utilidad_total']:g}; gastado = {d['gastado_total']}, "
                          f"no gastado = {d['no_gastado_al_final']}, no programado = {d['no_programado_por_redondeo']}")
        return lineas
    if v == "v3_aditivo":
        lineas = [f"Voraz de la Parte 1 sobre w_i: x = {texto_asignacion(r['asignacion'])}, U = {r['utilidad']:g}",
                  f"Óptimo (programación dinámica): x = "
                  f"{texto_asignacion(r['optimo_programacion_dinamica']['asignacion'])}, "
                  f"U = {r['optimo_programacion_dinamica']['utilidad']:g}"]
        return lineas
    # v3_competencia
    h = r["heuristica_propuesta"]
    lineas = [f"Voraz por impacto neto: x = {texto_asignacion(r['voraz_impacto_neto']['asignacion'])}, "
              f"U = {r['voraz_impacto_neto']['utilidad']:g}",
              f"Mejor concentración en un nodo: x = {texto_asignacion(r['mejor_nodo_unico']['asignacion'])}, "
              f"U = {r['mejor_nodo_unico']['utilidad']:g}",
              f"Heurística entregada (mejor de las dos -> {ESTRATEGIAS[h['estrategia']]}): "
              f"x = {texto_asignacion(h['asignacion'])}, U = {h['utilidad']:g}"]
    op = r["optimo_exhaustivo"]
    lineas.append(f"Óptimo exhaustivo: x = {texto_asignacion(op['asignacion'])}, U = {op['utilidad']:g}"
                  if "utilidad" in op else f"Óptimo exhaustivo: omitido ({op['omitido']})")
    if "regla" in r:
        g = r["regla"]
        nombres_regla = {1: "pasar una unidad a un vecino", 2: "dos repartos con los dos nodos de mayor ganancia",
                         3: "los nodos se parten en dos grupos"}
        lineas.append(f"Regla {g['numero']} ({nombres_regla[g['numero']]}):")
        if "cambios" in g:
            lineas.append(f"   cambios aceptados desde el voraz: {g['cambios'] or 'ninguno'}")
        for k, d in enumerate(g["repartos"], start=1):
            nombre_rep = f"grupo {k} ({len(g['grupos'][k - 1])} nodos)" if "grupos" in g else f"reparto {k}"
            lineas.append(f"   {nombre_rep}: x = {texto_asignacion(d['asignacion'])}, U = {d['utilidad']:g}")
        d = g["repartos"][g["devuelto"] - 1]
        lineas.append(f"   Se devuelve: x = {texto_asignacion(d['asignacion'])}, U = {d['utilidad']:g}")
    return lineas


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
    parser.add_argument("--regla", type=int, choices=(1, 2, 3), help="Regla de la sustentación (grafo de competencia)")
    args = parser.parse_args()
    if args.repeticiones < 1:
        print("ERROR: --repeticiones debe ser >= 1")
        return 2

    try:
        casos = leer_casos_variante(args.archivo)
    except ErrorCaso as e:
        print(f"ERROR EN EL CASO: {e}")
        return 2

    if args.regla:
        if not any(c.variante == "v3_competencia" for c in casos):
            print("ERROR: --regla solo se aplica al grafo de competencia (variante 3).")
            return 2
        for c in casos:
            c.parametros["regla"] = args.regla

    # Un archivo del formato docente puede traer varios casos (V3: aditivo y competencia).
    todas_global = True
    for caso in casos:
        todas_global &= ejecutar_caso(caso, args, len(casos) > 1)
    return 0 if todas_global else 1


def ejecutar_caso(caso: CasoVariante, args, varios: bool) -> bool:
    """Ejecuta un caso, escribe salida.json y traza.txt y devuelve True si todo se cumple."""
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
    if caso.formato == "docente":
        salida["formato"] = "docente"
        salida["nodos"] = caso.etiquetas

    if args.salida:
        carpeta = os.path.join(args.salida, caso.nombre) if varios else args.salida
    else:
        carpeta = os.path.join(project_root, "results", caso.nombre)
    os.makedirs(carpeta, exist_ok=True)
    ruta_json = os.path.join(carpeta, "salida.json")
    ruta_traza = os.path.join(carpeta, "traza.txt")
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    escribir_traza(salida, lineas_traza, ruta_traza)

    print(f"Caso '{caso.nombre}' ({caso.variante}): " + ", ".join(f"{k} = {v}" for k, v in tam.items()))
    for linea in resumen_consola(caso, resultado):
        print("  " + linea)
    fallas = [c["nombre"] for c in checks if not c["cumple"]]
    print(f"  Comprobaciones: {len(checks) - len(fallas)}/{len(checks)} cumplen"
          + (f" (fallan: {', '.join(fallas)})" if fallas else ""))
    print(f"  Salida: {ruta_json}")
    print(f"  Traza:  {ruta_traza}")
    return todas


if __name__ == "__main__":
    sys.exit(main())
