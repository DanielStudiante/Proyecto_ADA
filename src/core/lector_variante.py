"""
Módulo Lector de Casos de Control de las Variantes (archivo JSON)
Proyecto Semestral 2026-B - Subproyecto 2 (segunda entrega)

Lee y valida un caso de control de una variante y lo convierte en objetos de dominio.
Reutiliza las reglas del lector de la primera entrega (src/core/lector_caso.py) y agrega
los campos propios de cada variante. El formato lo define el equipo.

Esquema aceptado:
{
  "caso": "v3_competencia_control",         (texto, obligatorio; nombre de la carpeta de salida)
  "variante": "v3_competencia",             (obligatorio: v1 | v2 | v3_aditivo | v3_competencia)
  "descripcion": "...",                     (texto, opcional)
  "parametros": { ... },                    (obligatorio, depende de la variante)
      v1:             {"L": 10}                                   presupuesto de costo
      v2:             {"T": 5, "k": 3, "B": 45, "q": 0.2,
                       "semilla": 7,
                       "politicas": ["uniform", "front_loaded"]}  (politicas opcional)
      v3_aditivo:     {"B": 6, "gamma": 0.5}
      v3_competencia: {"B": 2, "gamma": 1.0}
  "aristas": [[0, 1], ...],                 (solo v3: aristas no dirigidas entre ids)
  "esperado": { ... },                      (opcional: valores de control que se comprueban)
  "nodos": [
    {
      "id": 0,                              (entero >= 0, único; en v3 los ids son 0..N-1)
      "cobertura": [1, 4, 7],               (v1 y v2: obligatoria; v3: opcional)
      "utilidad": {"tipo": "log", "alpha": 10.0, "beta": 1.0}
               o {"tipo": "tabla", "valores": [0, 6, 7]},
                                            (v2, v3: obligatoria; v1: no se usa)
      "costo": 2.5,                         (solo v1: número > 0)
      "presupuesto_ruido": 10               (solo v2, opcional: B_i^total, entero >= 0)
    }
  ]
}
"""

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src.core.lector_caso import ErrorCaso, _es_entero, _es_numero
from src.core.models import (
    ConcaveUtilityFunction,
    FederatedNode,
    NetworkGraph,
    TabularUtilityFunction,
)

VARIANTES = ("v1", "v2", "v3_aditivo", "v3_competencia")
POLITICAS = ("uniform", "front_loaded")


@dataclass
class CasoVariante:
    """Caso de control ya validado."""
    nombre: str
    variante: str
    descripcion: str
    parametros: Dict[str, Any]
    nodos: List[FederatedNode]
    grafo: Optional[NetworkGraph] = None
    aristas: List[Tuple[int, int]] = field(default_factory=list)
    esperado: Dict[str, Any] = field(default_factory=dict)
    archivo: str = ""
    datos_originales: Dict[str, Any] = field(default_factory=dict)


def leer_caso_variante(ruta: str) -> CasoVariante:
    """Lee el archivo JSON indicado y devuelve el caso validado."""
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        raise ErrorCaso(f"No existe el archivo de caso: {ruta}")
    except json.JSONDecodeError as e:
        raise ErrorCaso(f"El archivo no es un JSON válido (línea {e.lineno}, columna {e.colno}): {e.msg}")
    caso = construir_caso_variante(datos)
    caso.archivo = ruta
    return caso


def _leer_utilidad(util: Any, ref: str):
    if not isinstance(util, dict):
        raise ErrorCaso(f"{ref}: 'utilidad' debe ser un objeto.")
    tipo = util.get("tipo")
    if tipo in ("log", "sqrt"):
        alpha, beta = util.get("alpha"), util.get("beta")
        if not _es_numero(alpha) or not _es_numero(beta) or alpha <= 0 or beta <= 0:
            raise ErrorCaso(f"{ref}: 'alpha' y 'beta' deben ser números > 0.")
        return ConcaveUtilityFunction(alpha=float(alpha), beta=float(beta), func_type=tipo)
    if tipo == "tabla":
        valores = util.get("valores")
        if not isinstance(valores, list) or not valores or not all(_es_numero(v) for v in valores):
            raise ErrorCaso(f"{ref}: 'valores' debe ser una lista no vacía de números.")
        ganancias = [valores[i + 1] - valores[i] for i in range(len(valores) - 1)]
        if any(g < 0 for g in ganancias):
            raise ErrorCaso(f"{ref}: la tabla de utilidad debe ser no decreciente.")
        if any(ganancias[i + 1] > ganancias[i] for i in range(len(ganancias) - 1)):
            raise ErrorCaso(f"{ref}: la tabla de utilidad debe ser cóncava (ganancias no crecientes).")
        return TabularUtilityFunction(valores)
    raise ErrorCaso(f"{ref}: tipo de utilidad {tipo!r} no soportado; use 'log', 'sqrt' o 'tabla'.")


def _entero(params: Dict[str, Any], clave: str, minimo: int) -> int:
    if clave not in params:
        raise ErrorCaso(f"Falta el parámetro obligatorio '{clave}'.")
    v = params[clave]
    if not _es_entero(v) or v < minimo:
        raise ErrorCaso(f"El parámetro '{clave}' debe ser un entero >= {minimo}; se recibió {v!r}.")
    return v


def _validar_parametros(variante: str, params: Any, n: int) -> Dict[str, Any]:
    if not isinstance(params, dict):
        raise ErrorCaso("'parametros' debe ser un objeto { ... }.")
    if variante == "v1":
        L = params.get("L")
        if not _es_numero(L) or L <= 0:
            raise ErrorCaso(f"El parámetro 'L' debe ser un número > 0; se recibió {L!r}.")
        return {"L": float(L)}
    if variante == "v2":
        out = {
            "T": _entero(params, "T", 1),
            "k": _entero(params, "k", 1),
            "B": _entero(params, "B", 0),
            "semilla": _entero(params, "semilla", 0),
        }
        if out["k"] > n:
            raise ErrorCaso(f"El parámetro 'k' debe cumplir k <= N = {n}.")
        q = params.get("q")
        if not _es_numero(q) or not (0 <= q <= 1):
            raise ErrorCaso(f"El parámetro 'q' debe ser un número en [0, 1]; se recibió {q!r}.")
        out["q"] = float(q)
        politicas = params.get("politicas", list(POLITICAS))
        if not isinstance(politicas, list) or not politicas or any(p not in POLITICAS for p in politicas):
            raise ErrorCaso(f"'politicas' debe ser una lista no vacía con valores de {POLITICAS}.")
        out["politicas"] = politicas
        return out
    # v3_aditivo y v3_competencia
    out = {"B": _entero(params, "B", 0)}
    gamma = params.get("gamma")
    if not _es_numero(gamma) or gamma < 0:
        raise ErrorCaso(f"El parámetro 'gamma' debe ser un número >= 0; se recibió {gamma!r}.")
    out["gamma"] = float(gamma)
    return out


def construir_caso_variante(datos: Any) -> CasoVariante:
    """Valida el diccionario leído del JSON y construye el CasoVariante."""
    if not isinstance(datos, dict):
        raise ErrorCaso("La raíz del JSON debe ser un objeto { ... }.")
    for campo in ("caso", "variante", "parametros", "nodos"):
        if campo not in datos:
            raise ErrorCaso(f"Falta el campo obligatorio '{campo}'.")

    nombre = datos["caso"]
    if not isinstance(nombre, str) or not nombre.strip():
        raise ErrorCaso("'caso' debe ser un texto no vacío.")
    variante = datos["variante"]
    if variante not in VARIANTES:
        raise ErrorCaso(f"'variante' debe ser una de {VARIANTES}; se recibió {variante!r}.")

    nodos_json = datos["nodos"]
    if not isinstance(nodos_json, list) or not nodos_json:
        raise ErrorCaso("'nodos' debe ser una lista no vacía.")
    n = len(nodos_json)
    params = _validar_parametros(variante, datos["parametros"], n)
    es_v3 = variante.startswith("v3")

    nodos: List[FederatedNode] = []
    ids_vistos = set()
    for pos, nj in enumerate(nodos_json):
        ref = f"nodos[{pos}]"
        if not isinstance(nj, dict):
            raise ErrorCaso(f"{ref} debe ser un objeto {{ ... }}.")
        if "id" not in nj:
            raise ErrorCaso(f"{ref}: falta el campo obligatorio 'id'.")
        node_id = nj["id"]
        if not _es_entero(node_id) or node_id < 0:
            raise ErrorCaso(f"{ref}: 'id' debe ser un entero >= 0; se recibió {node_id!r}.")
        if node_id in ids_vistos:
            raise ErrorCaso(f"{ref}: el id {node_id} está repetido.")
        ids_vistos.add(node_id)

        cobertura = nj.get("cobertura")
        if cobertura is None:
            if not es_v3:
                raise ErrorCaso(f"{ref}: falta el campo obligatorio 'cobertura'.")
            cobertura = []
        if not isinstance(cobertura, list) or not all(_es_entero(e) and e >= 0 for e in cobertura):
            raise ErrorCaso(f"{ref}: 'cobertura' debe ser una lista de enteros >= 0.")
        elementos = set(cobertura)
        mascara = 0
        for e in elementos:
            mascara |= (1 << e)

        if "utilidad" in nj:
            utilidad = _leer_utilidad(nj["utilidad"], ref)
        elif variante == "v1":
            utilidad = ConcaveUtilityFunction()  # la V1 solo usa cobertura y costo
        else:
            raise ErrorCaso(f"{ref}: falta el campo obligatorio 'utilidad'.")

        nodo = FederatedNode(node_id=node_id, utility_func=utilidad, coverage_mask=mascara,
                             coverage_elements=elementos)
        if variante == "v1":
            costo = nj.get("costo")
            if not _es_numero(costo) or costo <= 0:
                raise ErrorCaso(f"{ref}: 'costo' debe ser un número > 0; se recibió {costo!r}.")
            nodo.participation_cost = float(costo)
        if variante == "v2" and "presupuesto_ruido" in nj:
            pr = nj["presupuesto_ruido"]
            if not _es_entero(pr) or pr < 0:
                raise ErrorCaso(f"{ref}: 'presupuesto_ruido' debe ser un entero >= 0; se recibió {pr!r}.")
            nodo.noise_budget_total = pr
        nodos.append(nodo)

    grafo, aristas = None, []
    if es_v3:
        if sorted(ids_vistos) != list(range(n)):
            raise ErrorCaso(f"En la variante 3 los ids deben ser 0..N-1 (N = {n}).")
        aristas_json = datos.get("aristas", [])
        if not isinstance(aristas_json, list):
            raise ErrorCaso("'aristas' debe ser una lista de pares [u, v].")
        grafo = NetworkGraph(n)
        for pos, par in enumerate(aristas_json):
            if (not isinstance(par, list) or len(par) != 2 or not all(_es_entero(v) for v in par)
                    or par[0] == par[1] or not all(0 <= v < n for v in par)):
                raise ErrorCaso(f"aristas[{pos}] debe ser un par [u, v] de ids distintos en 0..{n - 1}.")
            grafo.add_edge(par[0], par[1])
            aristas.append((par[0], par[1]))

    esperado = datos.get("esperado", {})
    if not isinstance(esperado, dict):
        raise ErrorCaso("'esperado' debe ser un objeto { ... }.")

    return CasoVariante(
        nombre=nombre.strip(),
        variante=variante,
        descripcion=str(datos.get("descripcion", "")),
        parametros=params,
        nodos=nodos,
        grafo=grafo,
        aristas=aristas,
        esperado=esperado,
        datos_originales=datos,
    )
