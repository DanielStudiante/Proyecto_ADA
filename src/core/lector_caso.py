"""
Módulo Lector de Casos Externos (archivo JSON)
Proyecto Semestral 2026-B - Subproyecto 2

Lee y valida un caso concreto (por ejemplo, entrada_G2) desde un archivo JSON
y lo convierte en los objetos de dominio que usan los algoritmos (FederatedNode).

El formato lo define el equipo (el caso data/casos/entrada_G2.json está escrito en él).
Toda la dependencia del formato está concentrada en este módulo; el resto del flujo
(selección, reparto, trazas, verificación) trabaja sobre FederatedNode y no cambia.

Esquema aceptado:
{
  "caso": "nombre_del_caso",                  (texto, obligatorio)
  "descripcion": "...",                       (texto, opcional)
  "k": 5,                                     (entero, 1 <= k <= N, obligatorio)
  "B": 20,                                    (entero >= 0, obligatorio)
  "universo": 40,                             (entero m > 0, opcional)
  "nodos": [                                  (lista no vacía, obligatoria)
    {
      "id": 0,                                (entero >= 0, único)
      "cobertura": [1, 4, 7],                 (lista de enteros en [0, m), elementos S_i)
      "utilidad": {"tipo": "log", "alpha": 10.0, "beta": 1.0},
                                              (tipo 'log':  alpha * ln(1 + beta x)
                                               tipo 'sqrt': alpha * (sqrt(1 + beta x) - 1))
      "tope": 10                              (entero >= 0, opcional: máximo x_i del nodo)
    }
  ]
}
"""

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from src.core.models import FederatedNode, ConcaveUtilityFunction

TIPOS_UTILIDAD = ("log", "sqrt")


class ErrorCaso(ValueError):
    """Error de formato o de contenido en el archivo de caso."""


@dataclass
class CasoEntrada:
    """Caso ya validado y convertido a objetos de dominio."""
    nombre: str
    descripcion: str
    k: int
    presupuesto: int
    universo: int
    nodos: List[FederatedNode]
    topes: Optional[Dict[int, int]] = None
    archivo: str = ""
    datos_originales: Dict[str, Any] = field(default_factory=dict)


def _es_entero(valor: Any) -> bool:
    # bool es subclase de int en Python; se excluye explícitamente
    return isinstance(valor, int) and not isinstance(valor, bool)


def _es_numero(valor: Any) -> bool:
    return (isinstance(valor, (int, float))) and not isinstance(valor, bool)


def leer_caso(ruta: str) -> CasoEntrada:
    """Lee el archivo JSON indicado y devuelve el caso validado."""
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        raise ErrorCaso(f"No existe el archivo de caso: {ruta}")
    except json.JSONDecodeError as e:
        raise ErrorCaso(f"El archivo no es un JSON válido (línea {e.lineno}, columna {e.colno}): {e.msg}")
    caso = construir_caso(datos)
    caso.archivo = ruta
    return caso


def construir_caso(datos: Any) -> CasoEntrada:
    """Valida el diccionario leído del JSON y construye el CasoEntrada."""
    if not isinstance(datos, dict):
        raise ErrorCaso("La raíz del JSON debe ser un objeto { ... }.")

    for campo in ("caso", "k", "B", "nodos"):
        if campo not in datos:
            raise ErrorCaso(f"Falta el campo obligatorio '{campo}'.")

    nombre = datos["caso"]
    if not isinstance(nombre, str) or not nombre.strip():
        raise ErrorCaso("'caso' debe ser un texto no vacío.")

    nodos_json = datos["nodos"]
    if not isinstance(nodos_json, list) or not nodos_json:
        raise ErrorCaso("'nodos' debe ser una lista no vacía.")
    n = len(nodos_json)

    k = datos["k"]
    if not _es_entero(k) or not (1 <= k <= n):
        raise ErrorCaso(f"'k' debe ser un entero con 1 <= k <= N = {n}; se recibió {k!r}.")

    presupuesto = datos["B"]
    if not _es_entero(presupuesto) or presupuesto < 0:
        raise ErrorCaso(f"'B' debe ser un entero >= 0 (unidades discretas); se recibió {presupuesto!r}.")

    universo = datos.get("universo")
    if universo is not None and (not _es_entero(universo) or universo <= 0):
        raise ErrorCaso(f"'universo' debe ser un entero > 0; se recibió {universo!r}.")

    nodos: List[FederatedNode] = []
    topes: Dict[int, int] = {}
    ids_vistos = set()
    max_elemento = -1

    for pos, nj in enumerate(nodos_json):
        ref = f"nodos[{pos}]"
        if not isinstance(nj, dict):
            raise ErrorCaso(f"{ref} debe ser un objeto {{ ... }}.")
        for campo in ("id", "cobertura", "utilidad"):
            if campo not in nj:
                raise ErrorCaso(f"{ref}: falta el campo obligatorio '{campo}'.")

        node_id = nj["id"]
        if not _es_entero(node_id) or node_id < 0:
            raise ErrorCaso(f"{ref}: 'id' debe ser un entero >= 0; se recibió {node_id!r}.")
        if node_id in ids_vistos:
            raise ErrorCaso(f"{ref}: el id {node_id} está repetido.")
        ids_vistos.add(node_id)

        cobertura = nj["cobertura"]
        if not isinstance(cobertura, list) or not all(_es_entero(e) and e >= 0 for e in cobertura):
            raise ErrorCaso(f"{ref}: 'cobertura' debe ser una lista de enteros >= 0.")
        if universo is not None and any(e >= universo for e in cobertura):
            raise ErrorCaso(f"{ref}: 'cobertura' tiene elementos fuera del universo [0, {universo}).")
        elementos = set(cobertura)
        if elementos:
            max_elemento = max(max_elemento, max(elementos))

        util = nj["utilidad"]
        if not isinstance(util, dict):
            raise ErrorCaso(f"{ref}: 'utilidad' debe ser un objeto con 'tipo', 'alpha' y 'beta'.")
        tipo = util.get("tipo")
        if tipo not in TIPOS_UTILIDAD:
            raise ErrorCaso(f"{ref}: tipo de utilidad {tipo!r} no soportado; use uno de {TIPOS_UTILIDAD}.")
        alpha, beta = util.get("alpha"), util.get("beta")
        if not _es_numero(alpha) or not _es_numero(beta) or alpha <= 0 or beta <= 0:
            raise ErrorCaso(f"{ref}: 'alpha' y 'beta' deben ser números > 0 (garantizan u_i cóncava y creciente).")

        if "tope" in nj:
            tope = nj["tope"]
            if not _es_entero(tope) or tope < 0:
                raise ErrorCaso(f"{ref}: 'tope' debe ser un entero >= 0; se recibió {tope!r}.")
            topes[node_id] = tope

        mascara = 0
        for e in elementos:
            mascara |= (1 << e)

        nodos.append(FederatedNode(
            node_id=node_id,
            utility_func=ConcaveUtilityFunction(alpha=float(alpha), beta=float(beta), func_type=tipo),
            coverage_mask=mascara,
            coverage_elements=elementos,
        ))

    return CasoEntrada(
        nombre=nombre.strip(),
        descripcion=str(datos.get("descripcion", "")),
        k=k,
        presupuesto=presupuesto,
        universo=universo if universo is not None else max_elemento + 1,
        nodos=nodos,
        topes=topes or None,
        datos_originales=datos,
    )
