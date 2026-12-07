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

Formato de los datos de prueba de la profesora (leer_casos_variante lo detecta solo):
  - V1: parametros.variante = "costos_participacion", presupuesto_participacion_W,
        nodos[{id, costo_participacion, cubre}].
  - V2: parametros.variante = "rondas_con_fallas", numero_rondas, cupo_participantes_por_ronda_k,
        presupuesto_ruido_B; fallas = {"modo": "fijadas", "por_ronda": [[ids caídos], ...]}
        (o {"q": ..., "semilla": ...} para sortearlas); nodos[{id, presupuesto_total_nodo,
        utilidad: [u(0), u(1), ...], cubre}].
  - V3: objetos "aditivo" y/o "competencia", cada uno con parametros.presupuesto_ruido_B,
        parametros.gamma, grafo [{u, v}], nodos[{id, presupuesto_total_nodo, utilidad}] y,
        en el aditivo, h = [h(0), h(1), ...].
  Los ids y los elementos de "cubre" pueden ser textos ("N01", "e1"): se numeran en el orden
  del archivo y los ids originales se conservan en CasoVariante.etiquetas para la salida.
  presupuesto_total_nodo se aplica como tope por nodo (en V2, a lo largo de todas las rondas).
"""

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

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
    formato: str = "equipo"                      # 'equipo' o 'docente'
    etiquetas: List[str] = field(default_factory=list)   # id interno -> id original del archivo
    topes: Optional[Dict[int, int]] = None       # V3: x_i <= tope_i
    h_tabla: Optional[List[float]] = None        # V3 aditivo: h dada por tabla
    fallas_fijas: Optional[List[Set[int]]] = None  # V2: nodos caídos en cada ronda

    def etiqueta(self, node_id: int) -> str:
        """Id del nodo tal como aparece en el archivo de entrada."""
        if self.etiquetas and 0 <= node_id < len(self.etiquetas):
            return self.etiquetas[node_id]
        return str(node_id)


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


# ---------------------------------------------------------------------------
# Formato de los datos de prueba de la profesora
# ---------------------------------------------------------------------------
VARIANTES_DOCENTE = {"costos_participacion": "v1", "rondas_con_fallas": "v2"}


def es_formato_docente(datos: Any) -> bool:
    """True si el JSON tiene la forma de los datos de prueba de la profesora."""
    if not isinstance(datos, dict) or "variante" in datos:
        return False
    if "aditivo" in datos or "competencia" in datos:
        return True
    params = datos.get("parametros")
    return isinstance(params, dict) and params.get("variante") in VARIANTES_DOCENTE


def leer_casos_variante(ruta: str) -> List[CasoVariante]:
    """
    Lee un archivo de caso en cualquiera de los dos formatos y devuelve la lista de casos.
    El formato del equipo da un solo caso; el de la profesora da uno, o dos en la variante 3
    (aditivo y competencia).
    """
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        raise ErrorCaso(f"No existe el archivo de caso: {ruta}")
    except json.JSONDecodeError as e:
        raise ErrorCaso(f"El archivo no es un JSON válido (línea {e.lineno}, columna {e.colno}): {e.msg}")
    casos = construir_casos_docente(datos) if es_formato_docente(datos) else [construir_caso_variante(datos)]
    for caso in casos:
        caso.archivo = ruta
    return casos


def _ids_docente(nodos_json: Any, ref: str) -> Tuple[List[str], Dict[Any, int]]:
    if not isinstance(nodos_json, list) or not nodos_json:
        raise ErrorCaso(f"{ref}: 'nodos' debe ser una lista no vacía.")
    etiquetas: List[str] = []
    indice: Dict[Any, int] = {}
    for pos, nj in enumerate(nodos_json):
        if not isinstance(nj, dict) or "id" not in nj:
            raise ErrorCaso(f"{ref}: nodos[{pos}] debe ser un objeto con 'id'.")
        nid = nj["id"]
        if not isinstance(nid, (str, int)) or isinstance(nid, bool):
            raise ErrorCaso(f"{ref}: nodos[{pos}]: 'id' debe ser texto o entero; se recibió {nid!r}.")
        if nid in indice:
            raise ErrorCaso(f"{ref}: el id {nid!r} está repetido.")
        indice[nid] = pos
        etiquetas.append(str(nid))
    return etiquetas, indice


def _numero_nodos(params: Dict[str, Any], n: int, ref: str) -> None:
    if "numero_nodos" in params and params["numero_nodos"] != n:
        raise ErrorCaso(f"{ref}: 'numero_nodos' = {params['numero_nodos']} no coincide con los {n} nodos.")


def _cobertura_docente(nj: Dict[str, Any], elementos: Dict[Any, int], ref: str) -> Tuple[int, Set[int]]:
    cubre = nj.get("cubre")
    if not isinstance(cubre, list) or not all(isinstance(e, (str, int)) and not isinstance(e, bool) for e in cubre):
        raise ErrorCaso(f"{ref}: 'cubre' debe ser una lista de elementos (texto o entero).")
    conjunto: Set[int] = set()
    for e in cubre:
        conjunto.add(elementos.setdefault(e, len(elementos)))
    mascara = 0
    for e in conjunto:
        mascara |= 1 << e
    return mascara, conjunto


def _parametro(params: Dict[str, Any], clave: str, ref: str, minimo: float = 0, entero: bool = True):
    if clave not in params:
        raise ErrorCaso(f"{ref}: falta el parámetro '{clave}'.")
    v = params[clave]
    ok = _es_entero(v) if entero else _es_numero(v)
    if not ok or v < minimo:
        tipo = "un entero" if entero else "un número"
        raise ErrorCaso(f"{ref}: '{clave}' debe ser {tipo} >= {minimo}; se recibió {v!r}.")
    return v


def construir_casos_docente(datos: Dict[str, Any]) -> List[CasoVariante]:
    """Convierte el formato de los datos de prueba de la profesora a CasoVariante."""
    nombre = str(datos.get("caso", "caso")).strip() or "caso"
    if "aditivo" in datos or "competencia" in datos:
        casos = []
        for parte, variante in (("aditivo", "v3_aditivo"), ("competencia", "v3_competencia")):
            if parte in datos:
                casos.append(_construir_v3_docente(datos[parte], f"docente_{nombre}_{parte}", variante, datos))
        return casos
    variante = VARIANTES_DOCENTE[datos["parametros"]["variante"]]
    if variante == "v1":
        return [_construir_v1_docente(datos, f"docente_{nombre}")]
    return [_construir_v2_docente(datos, f"docente_{nombre}")]


def _construir_v1_docente(datos: Dict[str, Any], nombre: str) -> CasoVariante:
    ref = nombre
    params = datos["parametros"]
    etiquetas, _ = _ids_docente(datos.get("nodos"), ref)
    _numero_nodos(params, len(etiquetas), ref)
    W = _parametro(params, "presupuesto_participacion_W", ref, minimo=0, entero=False)
    if W <= 0:
        raise ErrorCaso(f"{ref}: 'presupuesto_participacion_W' debe ser > 0.")
    elementos: Dict[Any, int] = {}
    nodos = []
    for i, nj in enumerate(datos["nodos"]):
        r = f"{ref}: nodo {etiquetas[i]}"
        mascara, conjunto = _cobertura_docente(nj, elementos, r)
        costo = nj.get("costo_participacion")
        if not _es_numero(costo) or costo <= 0:
            raise ErrorCaso(f"{r}: 'costo_participacion' debe ser un número > 0; se recibió {costo!r}.")
        nodo = FederatedNode(i, ConcaveUtilityFunction(), mascara, coverage_elements=conjunto)
        nodo.participation_cost = float(costo)
        nodos.append(nodo)
    return CasoVariante(nombre=nombre, variante="v1", descripcion="Datos de prueba de la profesora (G2, variante 1).",
                        parametros={"L": float(W)}, nodos=nodos, datos_originales=datos,
                        formato="docente", etiquetas=etiquetas)


def _construir_v2_docente(datos: Dict[str, Any], nombre: str) -> CasoVariante:
    ref = nombre
    params = datos["parametros"]
    etiquetas, indice = _ids_docente(datos.get("nodos"), ref)
    n = len(etiquetas)
    _numero_nodos(params, n, ref)
    T = _parametro(params, "numero_rondas", ref, minimo=1)
    k = _parametro(params, "cupo_participantes_por_ronda_k", ref, minimo=1)
    if k > n:
        raise ErrorCaso(f"{ref}: el cupo k = {k} supera el número de nodos N = {n}.")
    B = _parametro(params, "presupuesto_ruido_B", ref, minimo=0)

    fallas = datos.get("fallas")
    if not isinstance(fallas, dict):
        raise ErrorCaso(f"{ref}: falta el objeto 'fallas'.")
    fallas_fijas, q, semilla = None, None, None
    if fallas.get("modo") == "fijadas":
        por_ronda = fallas.get("por_ronda")
        if not isinstance(por_ronda, list) or len(por_ronda) != T:
            raise ErrorCaso(f"{ref}: 'fallas.por_ronda' debe tener una lista de nodos caídos por cada una de las {T} rondas.")
        fallas_fijas = []
        for t, caidos in enumerate(por_ronda, start=1):
            if not isinstance(caidos, list):
                raise ErrorCaso(f"{ref}: 'fallas.por_ronda[{t - 1}]' debe ser una lista de ids.")
            desconocidos = [c for c in caidos if c not in indice]
            if desconocidos:
                raise ErrorCaso(f"{ref}: en la ronda {t} fallan ids que no existen: {desconocidos}.")
            fallas_fijas.append({indice[c] for c in caidos})
    else:
        q = fallas.get("q")
        if not _es_numero(q) or not (0 <= q <= 1):
            raise ErrorCaso(f"{ref}: use fallas.modo = 'fijadas' o dé 'fallas.q' en [0, 1].")
        semilla = fallas.get("semilla", 0)
        if not _es_entero(semilla) or semilla < 0:
            raise ErrorCaso(f"{ref}: 'fallas.semilla' debe ser un entero >= 0.")

    elementos: Dict[Any, int] = {}
    nodos = []
    for i, nj in enumerate(datos["nodos"]):
        r = f"{ref}: nodo {etiquetas[i]}"
        mascara, conjunto = _cobertura_docente(nj, elementos, r)
        utilidad = _leer_utilidad({"tipo": "tabla", "valores": nj.get("utilidad")}, r)
        tope = nj.get("presupuesto_total_nodo")
        if not _es_entero(tope) or tope < 0:
            raise ErrorCaso(f"{r}: 'presupuesto_total_nodo' debe ser un entero >= 0; se recibió {tope!r}.")
        nodo = FederatedNode(i, utilidad, mascara, coverage_elements=conjunto)
        nodo.noise_budget_total = tope
        nodos.append(nodo)
    parametros = {"T": T, "k": k, "B": B, "q": float(q) if q is not None else None, "semilla": semilla,
                  "politicas": list(POLITICAS)}
    return CasoVariante(nombre=nombre, variante="v2", descripcion="Datos de prueba de la profesora (G2, variante 2).",
                        parametros=parametros, nodos=nodos, datos_originales=datos, formato="docente",
                        etiquetas=etiquetas, fallas_fijas=fallas_fijas)


def _construir_v3_docente(parte: Any, nombre: str, variante: str, datos: Dict[str, Any]) -> CasoVariante:
    ref = nombre
    if not isinstance(parte, dict) or not isinstance(parte.get("parametros"), dict):
        raise ErrorCaso(f"{ref}: debe ser un objeto con 'parametros', 'grafo' y 'nodos'.")
    params = parte["parametros"]
    etiquetas, indice = _ids_docente(parte.get("nodos"), ref)
    n = len(etiquetas)
    _numero_nodos(params, n, ref)
    B = _parametro(params, "presupuesto_ruido_B", ref, minimo=0)
    gamma = _parametro(params, "gamma", ref, minimo=0, entero=False)

    grafo = NetworkGraph(n)
    aristas: List[Tuple[int, int]] = []
    lista = parte.get("grafo", [])
    if not isinstance(lista, list):
        raise ErrorCaso(f"{ref}: 'grafo' debe ser una lista de aristas {{u, v}}.")
    for pos, a in enumerate(lista):
        if not isinstance(a, dict) or a.get("u") not in indice or a.get("v") not in indice or a["u"] == a["v"]:
            raise ErrorCaso(f"{ref}: grafo[{pos}] debe unir dos ids distintos que existan; se recibió {a!r}.")
        u, v = indice[a["u"]], indice[a["v"]]
        grafo.add_edge(u, v)
        aristas.append((u, v))

    nodos, topes = [], {}
    for i, nj in enumerate(parte["nodos"]):
        r = f"{ref}: nodo {etiquetas[i]}"
        utilidad = _leer_utilidad({"tipo": "tabla", "valores": nj.get("utilidad")}, r)
        if "presupuesto_total_nodo" in nj:
            tope = nj["presupuesto_total_nodo"]
            if not _es_entero(tope) or tope < 0:
                raise ErrorCaso(f"{r}: 'presupuesto_total_nodo' debe ser un entero >= 0; se recibió {tope!r}.")
            topes[i] = tope
        nodos.append(FederatedNode(i, utilidad, 0))

    h_tabla = None
    if variante == "v3_aditivo":
        if "h" not in parte:
            raise ErrorCaso(f"{ref}: el caso aditivo necesita la tabla 'h'.")
        h_tabla = _leer_utilidad({"tipo": "tabla", "valores": parte["h"]}, f"{ref}: h").valores
    return CasoVariante(nombre=nombre, variante=variante,
                        descripcion=f"Datos de prueba de la profesora (G2, variante 3, {variante[3:]}).",
                        parametros={"B": B, "gamma": float(gamma)}, nodos=nodos, grafo=grafo, aristas=aristas,
                        datos_originales=datos, formato="docente", etiquetas=etiquetas,
                        topes=topes or None, h_tabla=h_tabla)
