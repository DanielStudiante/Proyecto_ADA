"""
Pruebas de Aceptación de la Sustentación (G2 · Red)
Proyecto Semestral 2026-B - Subproyecto 2

Uso:
    python scripts/pruebas_aceptacion.py

Ejecuta los mismos comandos de la sustentación (scripts/run_variante.py) y comprueba cada
requisito sobre el salida.json que producen. Donde se puede, los valores se recalculan
directamente desde el JSON de entrada, sin usar el código del proyecto:

  R1  Costos de participación (data/casos/sustentacion/g2/variante_1.json):
      se reportan las dos soluciones (voraz por utilidad/costo y mejor nodo individual)
      y se devuelve la mejor de las dos.
  R2  Rondas con fallas (data/casos/sustentacion/g2/variante_2.json):
      una corrida con gasto uniforme y otra con gasto concentrado al inicio, con las
      mismas fallas; B_t, arrastre, cupo, topes y utilidades recalculados.
  R3  Grafo de competencia: control de la guía (voraz (2, 0) con 7, heurística (0, 2) con 9)
      y el caso de 50 nodos de data/casos/sustentacion/g2/variante_3.json.
  R4  Regresión: los controles del equipo y los datos de prueba anteriores siguen pasando.

Código de salida: 0 si todas las pruebas pasan, 1 si alguna falla.
"""

import json
import os
import subprocess
import sys
import tempfile

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SUST = os.path.join(RAIZ, "data", "casos", "sustentacion", "g2")
TOL = 1e-9

pruebas = []


def prueba(requisito: str, descripcion: str, cumple: bool, detalle: str = "") -> None:
    pruebas.append((requisito, descripcion, bool(cumple), detalle))
    marca = "PASA " if cumple else "FALLA"
    print(f"  [{marca}] {requisito}: {descripcion}" + (f" ({detalle})" if detalle else ""))


def correr(archivo: str, salida: str) -> int:
    """Ejecuta run_variante.py igual que en la sustentación y devuelve el código de salida."""
    cmd = [sys.executable, os.path.join(RAIZ, "scripts", "run_variante.py"), archivo,
           "--salida", salida, "--repeticiones", "1"]
    return subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8").returncode


def leer(ruta: str) -> dict:
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def tabla(valores, x: int) -> float:
    """u(x) dada por tabla; después del último índice la utilidad se mantiene."""
    return float(valores[min(x, len(valores) - 1)])


# ---------------------------------------------------------------------------
# R1. Costos de participación
# ---------------------------------------------------------------------------
def voraz_independiente(nodos: list, L: float):
    """Voraz por densidad ganancia/costo; empate: el primero en el orden del archivo."""
    elegidos, cubiertos, gastado = [], set(), 0.0
    while True:
        mejor, mejor_d = None, -1.0
        for nj in nodos:
            if nj["id"] in elegidos or gastado + nj["costo_participacion"] > L + TOL:
                continue
            ganancia = len(set(nj["cubre"]) - cubiertos)
            if ganancia > 0 and ganancia / nj["costo_participacion"] > mejor_d:
                mejor, mejor_d = nj, ganancia / nj["costo_participacion"]
        if mejor is None:
            return elegidos, len(cubiertos), gastado
        elegidos.append(mejor["id"])
        cubiertos |= set(mejor["cubre"])
        gastado += mejor["costo_participacion"]


def probar_r1(tmp: str) -> None:
    print("\nR1. Costos de participación (50 nodos)")
    archivo = os.path.join(SUST, "variante_1.json")
    datos = leer(archivo)
    codigo = correr(archivo, os.path.join(tmp, "v1"))
    prueba("R1", "run_variante.py termina con código 0", codigo == 0, f"código {codigo}")
    r = leer(os.path.join(tmp, "v1", "salida.json"))["resultado"]
    nodos, L = datos["nodos"], datos["parametros"]["presupuesto_participacion_W"]
    por_id = {nj["id"]: nj for nj in nodos}

    prueba("R1", "se reportan las dos soluciones",
           "voraz_densidad" in r and "mejor_nodo_individual" in r)
    sel, f_vor, costo_vor = voraz_independiente(nodos, L)
    prueba("R1", "solución 1 (voraz utilidad/costo) = recálculo independiente desde el JSON",
           r["voraz_densidad"]["seleccion_en_orden"] == sel and r["voraz_densidad"]["utilidad"] == f_vor,
           f"{sel}, f = {f_vor}, costo = {costo_vor:g}")
    f_ind = max(len(set(nj["cubre"])) for nj in nodos if nj["costo_participacion"] <= L)
    mn = r["mejor_nodo_individual"]
    prueba("R1", "solución 2 (mejor nodo individual) = recálculo independiente",
           mn["utilidad"] == f_ind and len(set(por_id[mn["id"]]["cubre"])) == f_ind
           and por_id[mn["id"]]["costo_participacion"] <= L, f"{mn['id']}, f = {f_ind}")
    gana = r["voraz_densidad"] if f_vor >= f_ind else None
    esperado_sel = gana["seleccion_en_orden"] if gana else [mn["id"]]
    prueba("R1", "se devuelve la mejor de las dos",
           r["utilidad"] == max(f_vor, f_ind) and sorted(r["seleccion"]) == sorted(esperado_sel),
           f"devuelve {r['estrategia']} con f = {r['utilidad']}")
    union = set().union(*(set(por_id[i]["cubre"]) for i in r["seleccion"]))
    costo = sum(por_id[i]["costo_participacion"] for i in r["seleccion"])
    prueba("R1", "f(A) y costo recalculados desde el JSON; costo <= W",
           len(union) == r["utilidad"] and abs(costo - r["costo"]) <= TOL and costo <= L + TOL,
           f"f = {len(union)}, costo = {costo:g} <= {L}")


# ---------------------------------------------------------------------------
# R2. Rondas con fallas
# ---------------------------------------------------------------------------
def probar_r2(tmp: str) -> None:
    print("\nR2. Rondas con fallas (50 nodos)")
    archivo = os.path.join(SUST, "variante_2.json")
    datos = leer(archivo)
    codigo = correr(archivo, os.path.join(tmp, "v2a"))
    prueba("R2", "run_variante.py termina con código 0", codigo == 0, f"código {codigo}")
    salida = leer(os.path.join(tmp, "v2a", "salida.json"))
    pol = salida["resultado"]["politicas"]
    p = datos["parametros"]
    T, k, B = p["numero_rondas"], p["cupo_participantes_por_ronda_k"], p["presupuesto_ruido_B"]
    por_id = {nj["id"]: nj for nj in datos["nodos"]}
    caidos = [set(c) for c in datos["fallas"]["por_ronda"]]

    prueba("R2", "hay una corrida uniforme y una concentrada al inicio", set(pol) == {"uniform", "front_loaded"})
    S = T * (T + 1) // 2
    prueba("R2", "uniforme: B_t = floor(B/T) en cada ronda", pol["uniform"]["B_t_programado"] == [B // T] * T,
           f"{pol['uniform']['B_t_programado']}")
    prueba("R2", "concentrado: B_t = floor(B (T - t + 1) / (T(T+1)/2))",
           pol["front_loaded"]["B_t_programado"] == [B * (T - t + 1) // S for t in range(1, T + 1)],
           f"{pol['front_loaded']['B_t_programado']}")

    for nombre, d in pol.items():
        ok_fallas = ok_cupo = ok_arrastre = ok_util = ok_gasto = True
        consumo, anterior, total = {}, 0, 0.0
        for t, rd in enumerate(d["rondas"]):
            ok_fallas &= caidos[t] <= set(rd["fallan"]) and not (set(rd["seleccion"]) & caidos[t])
            ok_cupo &= len(rd["seleccion"]) <= k
            ok_arrastre &= (rd["arrastre_entra"] == anterior and rd["disponible"] == rd["B_t"] + anterior
                            and rd["arrastre_sale"] == rd["disponible"] - rd["gastado"])
            anterior = rd["arrastre_sale"]
            f_a = len(set().union(*(set(por_id[i]["cubre"]) for i in rd["seleccion"]))) if rd["seleccion"] else 0
            u_t = sum(tabla(por_id[i]["utilidad"], x) for i, x in rd["asignacion"].items())
            ok_util &= f_a == rd["f_A"] and abs(u_t - rd["U_reparto"]) <= TOL
            ok_gasto &= sum(rd["asignacion"].values()) == rd["gastado"] <= rd["disponible"]
            ok_gasto &= set(rd["asignacion"]) <= set(rd["seleccion"])
            for i, x in rd["asignacion"].items():
                consumo[i] = consumo.get(i, 0) + x
            total += f_a + u_t
        ok_topes = all(x <= por_id[i]["presupuesto_total_nodo"] for i, x in consumo.items())
        prueba("R2", f"{nombre}: fallas del archivo respetadas y nadie caído es elegido", ok_fallas)
        prueba("R2", f"{nombre}: |A_t| <= k = {k} en cada ronda", ok_cupo)
        prueba("R2", f"{nombre}: lo no gastado pasa a la ronda siguiente", ok_arrastre)
        prueba("R2", f"{nombre}: sum x = gastado <= disponible, x solo para nodos elegidos", ok_gasto)
        prueba("R2", f"{nombre}: ningún nodo supera su presupuesto_total_nodo", ok_topes)
        prueba("R2", f"{nombre}: f(A_t), U_t y total recalculados desde el JSON", ok_util and
               abs(total - d["utilidad_total"]) <= TOL, f"total = {total:g}")

    correr(archivo, os.path.join(tmp, "v2b"))
    otra = leer(os.path.join(tmp, "v2b", "salida.json"))["resultado"]
    prueba("R2", "misma entrada, mismo resultado (dos ejecuciones idénticas)", otra == salida["resultado"])


# ---------------------------------------------------------------------------
# R3. Grafo de competencia
# ---------------------------------------------------------------------------
def utilidad_competencia(parte: dict, asignacion: dict) -> float:
    B, gamma = parte["parametros"]["presupuesto_ruido_B"], parte["parametros"]["gamma"]
    vecinos = {nj["id"]: set() for nj in parte["nodos"]}
    for a in parte["grafo"]:
        vecinos[a["u"]].add(a["v"])
        vecinos[a["v"]].add(a["u"])
    total = 0.0
    for nj in parte["nodos"]:
        s = sum(asignacion.get(j, 0) for j in vecinos[nj["id"]])
        total += tabla(nj["utilidad"], asignacion.get(nj["id"], 0)) * max(0.0, 1.0 - gamma * s / B)
    return total


def probar_r3(tmp: str) -> None:
    print("\nR3. Grafo de competencia")
    control = os.path.join(RAIZ, "data", "casos", "variantes", "v3_competencia_control.json")
    codigo = correr(control, os.path.join(tmp, "v3c"))
    prueba("R3", "control de la guía: código 0", codigo == 0, f"código {codigo}")
    r = leer(os.path.join(tmp, "v3c", "salida.json"))["resultado"]
    vor, heu = r["voraz_impacto_neto"], r["heuristica_propuesta"]
    prueba("R3", "control de la guía: el voraz da (2, 0) con utilidad 7",
           vor["asignacion"] == [2, 0] and abs(vor["utilidad"] - 7) <= TOL,
           f"{tuple(vor['asignacion'])}, U = {vor['utilidad']:g}")
    prueba("R3", "control de la guía: la heurística entregada llega a (0, 2) con utilidad 9",
           heu["asignacion"] == [0, 2] and abs(heu["utilidad"] - 9) <= TOL,
           f"{tuple(heu['asignacion'])}, U = {heu['utilidad']:g}")
    prueba("R3", "control de la guía: (0, 2) con 9 es el óptimo exhaustivo",
           r["optimo_exhaustivo"]["asignacion"] == [0, 2] and abs(r["optimo_exhaustivo"]["utilidad"] - 9) <= TOL)

    archivo = os.path.join(SUST, "variante_3.json")
    datos = leer(archivo)
    codigo = correr(archivo, os.path.join(tmp, "v3"))
    prueba("R3", "datos de 50 nodos (aditivo y competencia): código 0", codigo == 0, f"código {codigo}")
    parte = datos["competencia"]
    r = leer(os.path.join(tmp, "v3", "docente_variante_3_competencia", "salida.json"))["resultado"]
    B = parte["parametros"]["presupuesto_ruido_B"]
    topes = {nj["id"]: nj.get("presupuesto_total_nodo", B) for nj in parte["nodos"]}
    for clave, texto in (("voraz_impacto_neto", "voraz"), ("heuristica_propuesta", "heurística")):
        x = r[clave]["asignacion"]
        u = utilidad_competencia(parte, x)
        prueba("R3", f"50 nodos, {texto}: U recalculada desde el JSON, sum x <= B y x_i <= tope",
               abs(u - r[clave]["utilidad"]) <= 1e-7 and sum(x.values()) <= B
               and all(v <= topes[i] for i, v in x.items()), f"U = {u:.6f}, sum x = {sum(x.values())}")
    prueba("R3", "50 nodos: la heurística no es peor que el voraz",
           r["heuristica_propuesta"]["utilidad"] >= r["voraz_impacto_neto"]["utilidad"] - TOL)

    aditivo = leer(os.path.join(tmp, "v3", "docente_variante_3_aditivo", "salida.json"))
    prueba("R3", "50 nodos, aditivo: voraz = óptimo por programación dinámica",
           all(c["cumple"] for c in aditivo["comprobaciones"]),
           f"U = {aditivo['resultado']['utilidad']:g}")


# ---------------------------------------------------------------------------
# R4. Regresión
# ---------------------------------------------------------------------------
def probar_r4(tmp: str) -> None:
    print("\nR4. Regresión: controles del equipo y datos de prueba anteriores")
    archivos = [os.path.join("data", "casos", "variantes", f) for f in
                ("v1_control.json", "v2_control.json", "v3_aditivo_control.json", "v3_competencia_control.json")]
    archivos += [os.path.join("data", "casos", "docente", "g2", f"variante_{i}.json") for i in (1, 2, 3)]
    for i, a in enumerate(archivos):
        codigo = correr(os.path.join(RAIZ, a), os.path.join(tmp, f"reg{i}"))
        prueba("R4", f"{a.replace(os.sep, '/')} termina con código 0", codigo == 0, f"código {codigo}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("PRUEBAS DE ACEPTACIÓN - SUSTENTACIÓN G2 · RED")
    with tempfile.TemporaryDirectory() as tmp:
        probar_r1(tmp)
        probar_r2(tmp)
        probar_r3(tmp)
        probar_r4(tmp)
    fallan = [p for p in pruebas if not p[2]]
    print(f"\nResultado: {len(pruebas) - len(fallan)}/{len(pruebas)} pruebas pasan")
    return 0 if not fallan else 1


if __name__ == "__main__":
    sys.exit(main())
