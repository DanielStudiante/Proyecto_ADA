"""
Ejecución de un Caso Concreto desde Archivo JSON (p. ej. el caso entrada_G2)
Proyecto Semestral 2026-B - Subproyecto 2
Reparto de Presupuesto y Selección de Participantes (Proyecto Red)

Uso:
    python scripts/run_caso.py <archivo_caso.json> [--salida DIR] [--repeticiones R]

Flujo:
    1. Lee y valida el caso (src/core/lector_caso.py).
    2. Parte 2: selecciona A con el voraz submodular (|A| <= k) registrando la traza.
    3. Parte 1: reparte B entre los nodos de A con el voraz de ganancia marginal (Max-Heap)
       registrando la traza.
    4. Mide el tiempo de cada parte (sin traza, R repeticiones, se reporta la mediana).
    5. Verifica las restricciones sobre esta ejecución (src/core/verificacion.py).
    6. Escribe en results/<caso>/ (o en --salida):
         - salida.json : resultado completo en formato estructurado
         - traza.txt   : traza legible paso a paso

Código de salida: 0 si todo se cumple, 1 si alguna restricción falla, 2 si el caso es inválido.
"""

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.core.lector_caso import leer_caso, ErrorCaso, CasoEntrada
from src.core.verificacion import verificar_seleccion, verificar_reparto, VerificationReport
from src.parte2_seleccion.submodular_greedy import SubmodularGreedySelector, SelectionResult
from src.parte1_reparto.greedy_budget import GreedyBudgetAllocator, AllocationResult


def medir_ms(funcion, repeticiones: int):
    """Ejecuta 'funcion' R veces y devuelve (mediana_ms, lista_ms)."""
    tiempos = []
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        funcion()
        tiempos.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(tiempos), tiempos


def construir_salida(caso: CasoEntrada, sel: SelectionResult, rep: AllocationResult,
                     verif: VerificationReport, tiempos: dict) -> dict:
    n, k, b = len(caso.nodos), caso.k, caso.presupuesto
    k_ef = len(sel.selected_node_ids)
    topes = caso.topes or {}
    # Operaciones de heap esperadas: heapify de los nodos con capacidad + (extraer + reinsertar)
    # por unidad asignada, menos una reinserción por cada nodo que alcanza su tope.
    en_heap = sum(1 for i in sel.selected_node_ids if topes.get(i, 1) > 0)
    unidades = sum(rep.allocations.values())
    llegan_tope = sum(1 for i, x in rep.allocations.items() if i in topes and topes[i] > 0 and x == topes[i])
    heap_teorico = (en_heap + 2 * unidades - llegan_tope) if (k_ef > 0 and b > 0) else 0
    return {
        "caso": caso.nombre,
        "descripcion": caso.descripcion,
        "archivo_entrada": os.path.abspath(caso.archivo) if caso.archivo else "",
        "fecha_ejecucion": datetime.now().isoformat(timespec="seconds"),
        "parametros": {"N": n, "k": k, "B": b, "m_universo": caso.universo,
                       "topes_declarados": caso.topes},
        "seleccion": {
            "nodos_seleccionados": sel.selected_node_ids,
            "utilidad_conjunta_fA": sel.total_coverage_utility,
            "ganancias_marginales_elegidas": sel.marginal_gains,
            "pasos": [
                {
                    "paso": t.step,
                    "f_antes": t.utility_before,
                    "ganancias_candidatos": {str(i): g for i, g in t.candidate_gains.items()},
                    "nodo_elegido": t.chosen_node_id,
                    "ganancia_elegida": t.chosen_gain,
                    "f_despues": t.utility_after,
                    "seleccion_acumulada": t.selected_so_far,
                }
                for t in sel.step_traces
            ],
        },
        "reparto": {
            "asignaciones": {str(i): x for i, x in rep.allocations.items()},
            "presupuesto_usado": sum(rep.allocations.values()),
            "utilidad_total": rep.total_utility,
            "pasos": [
                {
                    "unidad": t.unit,
                    "ganancias_disponibles": {str(i): g for i, g in t.available_gains.items()},
                    "nodo_elegido": t.chosen_node_id,
                    "ganancia_elegida": t.chosen_gain,
                    "nueva_prioridad_nodo": t.new_priority,
                    "asignaciones_despues": {str(i): x for i, x in t.allocations_after.items()},
                    "utilidad_acumulada": t.cumulative_utility,
                }
                for t in rep.step_traces
            ],
        },
        "conteo_operaciones": {
            "evaluaciones_f_medidas": sel.evaluations_count,
            "evaluaciones_f_teoricas": sum(n - j + 1 for j in range(1, k_ef + 1)),
            "formula_evaluaciones": "sum_{j=1}^{k} (N - j + 1) = N*k - k(k-1)/2",
            "operaciones_heap_medidas": rep.heap_operations_count,
            "operaciones_heap_teoricas": heap_teorico,
            "formula_heap": ("k (heapify) + 2B (extraer + reinsertar por unidad)" if not topes else
                             "nodos con tope > 0 (heapify) + 2*Σx - nodos que alcanzan su tope"),
        },
        "tiempos_ms": tiempos,
        "verificacion": {
            "todas_cumplen": verif.todas_cumplen,
            "comprobaciones": [vars(c) for c in verif.checks],
        },
    }


def escribir_traza(salida: dict, ruta: str) -> None:
    p = salida["parametros"]
    lineas = []
    w = lineas.append
    w("=" * 78)
    w(f" TRAZA DE EJECUCIÓN — CASO: {salida['caso']}")
    w("=" * 78)
    if salida["descripcion"]:
        w(f" Descripción: {salida['descripcion']}")
    w(f" Archivo de entrada: {salida['archivo_entrada']}")
    w(f" Fecha: {salida['fecha_ejecucion']}")
    w(f" Parámetros: N = {p['N']}, k = {p['k']}, B = {p['B']}, m = {p['m_universo']}")
    if p["topes_declarados"]:
        w(f" Topes por nodo (x_i <= c_i): {p['topes_declarados']}")

    sel = salida["seleccion"]
    w("")
    w("-" * 78)
    w(" PARTE 2 — SELECCIÓN VORAZ SUBMODULAR  (ganancia = f(A ∪ {v}) - f(A))")
    w("-" * 78)
    for paso in sel["pasos"]:
        w(f" Paso {paso['paso']}: f(A) = {paso['f_antes']}")
        gan = "  ".join(f"n{i}:{g}" for i, g in paso["ganancias_candidatos"].items())
        w(f"   Ganancias de candidatos: {gan}")
        w(f"   -> Elegido nodo {paso['nodo_elegido']} (ganancia {paso['ganancia_elegida']}), "
          f"f(A) = {paso['f_despues']}, A = {paso['seleccion_acumulada']}")
    w(f" Resultado: A = {sel['nodos_seleccionados']}, f(A) = {sel['utilidad_conjunta_fA']}")

    rep = salida["reparto"]
    w("")
    w("-" * 78)
    w(" PARTE 1 — REPARTO VORAZ DEL PRESUPUESTO  (ganancia = u_i(x_i + 1) - u_i(x_i))")
    w("-" * 78)
    for paso in rep["pasos"]:
        gan = "  ".join(f"n{i}:{g:.4f}" for i, g in paso["ganancias_disponibles"].items())
        w(f" Unidad {paso['unidad']}: disponibles {gan}")
        prioridad = (f"nueva prioridad {paso['nueva_prioridad_nodo']:.4f}"
                     if paso["nueva_prioridad_nodo"] is not None else "alcanzó su tope, sale del heap")
        w(f"   -> Nodo {paso['nodo_elegido']} (ganancia {paso['ganancia_elegida']:.4f}, {prioridad}), "
          f"x = {paso['asignaciones_despues']}, U = {paso['utilidad_acumulada']:.4f}")
    w(f" Resultado: x = {rep['asignaciones']}, Σx = {rep['presupuesto_usado']}, "
      f"U = {rep['utilidad_total']:.6f}")

    c = salida["conteo_operaciones"]
    w("")
    w("-" * 78)
    w(" CONTEO DE OPERACIONES Y TIEMPO")
    w("-" * 78)
    w(f" Evaluaciones de f: medidas = {c['evaluaciones_f_medidas']}, "
      f"teóricas = {c['evaluaciones_f_teoricas']}  [{c['formula_evaluaciones']}]")
    w(f" Operaciones de heap: medidas = {c['operaciones_heap_medidas']}, "
      f"teóricas = {c['operaciones_heap_teoricas']}  [{c['formula_heap']}]")
    t = salida["tiempos_ms"]
    w(f" Tiempo (mediana de {t['repeticiones']} repeticiones, sin traza): "
      f"selección = {t['seleccion_mediana']:.4f} ms, reparto = {t['reparto_mediana']:.4f} ms, "
      f"total = {t['total_mediana']:.4f} ms")

    v = salida["verificacion"]
    w("")
    w("-" * 78)
    w(" VERIFICACIÓN DE RESTRICCIONES")
    w("-" * 78)
    for ch in v["comprobaciones"]:
        estado = "CUMPLE" if ch["cumple"] else "NO CUMPLE"
        w(f" [{estado:^9}] {ch['descripcion']}: observado {ch['observado']} | esperado {ch['esperado']}")
    w(f" Resultado global: {'TODAS LAS RESTRICCIONES SE CUMPLEN' if v['todas_cumplen'] else 'HAY RESTRICCIONES INCUMPLIDAS'}")
    w("=" * 78)

    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Ejecuta un caso JSON (selección + reparto) con traza y verificación.")
    parser.add_argument("archivo", help="Ruta del archivo JSON del caso")
    parser.add_argument("--salida", help="Carpeta de salida (por defecto results/<caso>/)")
    parser.add_argument("--repeticiones", type=int, default=5, help="Repeticiones para medir el tiempo (defecto 5)")
    args = parser.parse_args()
    if args.repeticiones < 1:
        print("ERROR: --repeticiones debe ser >= 1")
        return 2

    try:
        caso = leer_caso(args.archivo)
    except ErrorCaso as e:
        print(f"ERROR EN EL CASO: {e}")
        return 2

    # Parte 2 y Parte 1 con traza (la decisión es idéntica con o sin traza)
    sel = SubmodularGreedySelector.select_participants(caso.nodos, caso.k, record_trace=True)
    seleccionados = [n for n in caso.nodos if n.node_id in set(sel.selected_node_ids)]
    rep = GreedyBudgetAllocator.allocate(seleccionados, caso.presupuesto, record_trace=True, caps=caso.topes)

    # Tiempos sin traza, para que el registro no altere la medición
    t_sel, l_sel = medir_ms(lambda: SubmodularGreedySelector.select_participants(caso.nodos, caso.k), args.repeticiones)
    t_rep, l_rep = medir_ms(lambda: GreedyBudgetAllocator.allocate(seleccionados, caso.presupuesto, caps=caso.topes),
                            args.repeticiones)
    def flujo_completo():
        ids = set(SubmodularGreedySelector.select_participants(caso.nodos, caso.k).selected_node_ids)
        GreedyBudgetAllocator.allocate([n for n in caso.nodos if n.node_id in ids], caso.presupuesto,
                                       caps=caso.topes)

    t_tot, l_tot = medir_ms(flujo_completo, args.repeticiones)
    tiempos = {
        "repeticiones": args.repeticiones,
        "seleccion_mediana": t_sel, "reparto_mediana": t_rep, "total_mediana": t_tot,
        "seleccion_mediciones": l_sel, "reparto_mediciones": l_rep, "total_mediciones": l_tot,
    }

    verif = verificar_seleccion(caso.nodos, sel.selected_node_ids, caso.k, sel.total_coverage_utility)
    verificar_reparto(seleccionados, rep.allocations, caso.presupuesto, rep.total_utility,
                      topes=caso.topes, reporte=verif)

    salida = construir_salida(caso, sel, rep, verif, tiempos)

    carpeta = args.salida or os.path.join(project_root, "results", caso.nombre)
    os.makedirs(carpeta, exist_ok=True)
    ruta_json = os.path.join(carpeta, "salida.json")
    ruta_traza = os.path.join(carpeta, "traza.txt")
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    escribir_traza(salida, ruta_traza)

    print(f"Caso '{caso.nombre}': N = {len(caso.nodos)}, k = {caso.k}, B = {caso.presupuesto}")
    print(f"  Selección A = {sel.selected_node_ids}, f(A) = {sel.total_coverage_utility}")
    print(f"  Reparto x = {rep.allocations}, U = {rep.total_utility:.6f}")
    print(f"  Tiempo total (mediana de {args.repeticiones}): {t_tot:.4f} ms")
    print(f"  Restricciones: {'TODAS SE CUMPLEN' if verif.todas_cumplen else 'HAY INCUMPLIMIENTOS'}")
    print(f"  Salida: {ruta_json}")
    print(f"  Traza:  {ruta_traza}")
    return 0 if verif.todas_cumplen else 1


if __name__ == "__main__":
    sys.exit(main())
