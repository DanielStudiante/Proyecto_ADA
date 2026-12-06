# Manual Técnico
## Proyecto Semestral 2026-B — Análisis y Diseño de Algoritmos
### Subproyecto 2: Reparto de Presupuesto y Selección de Participantes (Proyecto Red)

Este manual describe **cómo está implementada** la solución: arquitectura, módulos, flujo de datos entre la Parte 2 (selección) y la Parte 1 (reparto), estructuras de datos, trazas, verificación y pruebas realizadas. La justificación matemática (formalización, reducción, demostraciones y deducción de $T(n)$) está en [`DOCUMENTACION_TEORICA.md`](DOCUMENTACION_TEORICA.md). Las instrucciones de uso (formato de entrada, salida y errores) están en [`MANUAL_USUARIO.md`](MANUAL_USUARIO.md).

---

## 1. Visión general

El sistema resuelve, para una ronda, dos decisiones encadenadas:

| Orden | Componente | Problema | Algoritmo | Tipo | Complejidad |
|:---:|---|---|---|---|---|
| 1 | **Parte 2 — Selección** | Elegir $A \subseteq V$, $\|A\| \le k$, que maximice $f(A) = \|\bigcup_{i \in A} S_i\|$ | Voraz submodular | Aproximado, garantía $(1 - 1/e)$ | $O(N \cdot k \cdot \tau)$ |
| 2 | **Parte 1 — Reparto** | Repartir $B$ unidades entre los nodos de $A$ maximizando $\sum u_i(x_i)$ | Voraz por ganancia marginal con Max-Heap | Exacto (óptimo) | $O(N + B \log N)$ |

La selección es la componente **NP-difícil** (reducción desde Cobertura Máxima); el reparto es la componente **polinomial exacta**. Primero se selecciona y después se reparte el presupuesto solo entre los seleccionados.

Para cada parte existe además un **algoritmo exacto de referencia** que se usa únicamente para validar en instancias pequeñas:

| Parte | Exacto de referencia | Archivo | Complejidad |
|---|---|---|---|
| 1 | Programación dinámica $DP[i][b] = \max_x \{DP[i-1][b-x] + u_i(x)\}$ | `src/parte1_reparto/brute_force_budget.py` | $O(N \cdot B^2)$ |
| 2 | Fuerza bruta sobre los $\binom{N}{k}$ subconjuntos | `src/parte2_seleccion/brute_force_selection.py` | $O(\binom{N}{k} \cdot k \cdot \tau)$ |

---

## 2. Arquitectura por capas

```
                ┌──────────────────────────────────────────────┐
  Entradas      │ scripts/run_caso.py   scripts/run_all.py     │   Puntos de entrada
                └───────────┬──────────────────────┬───────────┘
                            │                      │
                ┌───────────▼───────────┐  ┌───────▼───────────────────┐
  Aplicación    │ (flujo de un caso)    │  │ src/experiments/          │
                │                       │  │  benchmark_runner.py      │
                │                       │  │  plot_generator.py        │
                └───────────┬───────────┘  └───────┬───────────────────┘
                            │                      │
                ┌───────────▼──────────────────────▼───────────────────┐
  Algoritmos    │ src/parte2_seleccion/   src/parte1_reparto/           │
                │ src/variantes/ (v1, v2, v3)                           │
                └───────────┬──────────────────────────────────────────┘
                            │
                ┌───────────▼──────────────────────────────────────────┐
  Dominio       │ src/core/ models.py · data_generator.py               │
                │           lector_caso.py · verificacion.py            │
                └──────────────────────────────────────────────────────┘
```

Regla de dependencias: cada capa solo usa las capas inferiores. En particular `src/core/` no importa nada de las partes ni de los experimentos; por eso `verificacion.py` trabaja con ids y diccionarios y no con las clases de resultado.

---

## 3. Módulos

### 3.1 Capa de dominio — `src/core/`

| Archivo | Contenido | Uso |
|---|---|---|
| `models.py` | `ConcaveUtilityFunction` ($u_i(x) = \alpha \ln(1 + \beta x)$ o $\alpha(\sqrt{1 + \beta x} - 1)$), `FederatedNode` (utilidad, cobertura como bitset, costo, prob. de falla, presupuesto de ruido), `NetworkGraph`, `RoundState` | Todas las capas |
| `data_generator.py` | `SyntheticInstanceGenerator`: nodos y grafos sintéticos con semilla fija | Experimentos y variantes |
| `lector_caso.py` | `leer_caso(ruta)` → `CasoEntrada`; valida el JSON y lanza `ErrorCaso` con mensaje claro | `run_caso.py` |
| `verificacion.py` | `verificar_seleccion(...)`, `verificar_reparto(...)` → `VerificationReport` con una `CheckResult` por restricción | `run_caso.py` |

### 3.2 Parte 2 — `src/parte2_seleccion/`

| Archivo | Clase / función | Descripción |
|---|---|---|
| `submodular_greedy.py` | `SubmodularGreedySelector.select_participants(candidatos, k, record_trace=False)` | En cada uno de los $k$ pasos evalúa la ganancia $f(A \cup \{v\}) - f(A)$ de cada candidato no elegido y toma la mayor. Devuelve `SelectionResult` (ids elegidos, $f(A)$, ganancias, número de evaluaciones y, si se pide, `step_traces`). |
| `brute_force_selection.py` | `BruteForceSelector.find_optimal(candidatos, k)` | Óptimo exacto por enumeración; solo para validar la cota en instancias pequeñas. |

### 3.3 Parte 1 — `src/parte1_reparto/`

| Archivo | Clase / función | Descripción |
|---|---|---|
| `greedy_budget.py` | `GreedyBudgetAllocator.allocate(nodos, B, record_trace=False, caps=None)` | Heap con $(-\Delta u_i(x_i), i)$; extrae la mayor ganancia, asigna una unidad, recalcula la ganancia y reinserta. Con `caps`, un nodo que llega a su tope no se reinserta. Devuelve `AllocationResult` (asignaciones, utilidad, operaciones de heap, historial y, si se pide, `step_traces`). |
| `brute_force_budget.py` | `DynamicProgrammingBudgetAllocator.allocate(nodos, B)` | Óptimo exacto por programación dinámica; solo para validar. |

### 3.4 Variantes — `src/variantes/`

| Carpeta | Implementación | Garantía / tipo |
|---|---|---|
| `v1_costos_distintos/` | `KhullerBudgetedSelector.select(candidatos, L)`: voraz por densidad ganancia/costo + mejor singleton | $\frac{1}{2}(1 - 1/e)$ (Khuller et al., 1999); la cota de cardinalidad **no** se aplica aquí |
| `v2_multi_ronda_fallas/` | `MultiRoundSimulator.run_simulation(...)`: $T$ rondas; cada nodo falla con su probabilidad $q_i$ (o una $q$ global); selección y luego reparto por ronda, con tope por nodo = presupuesto restante; políticas uniforme y front-loaded | Simulación; cada nodo nunca supera $B_i^{\text{total}}$ |
| `v3_nodos_relacionados/` | `NetworkEffectsModeler`: caso aditivo con $w_i(x) = u_i(x) + \gamma \deg(i) \sqrt{x}$ resuelto con el voraz de la Parte 1; caso competitivo con heurística de impacto neto incremental y parada si $\Delta_{\text{neto}} \le 0$; contraejemplo en grafo estrella | Aditivo: exacto, $O(N + B\log N)$; competitivo: heurístico, $O(B(N + \|E\|))$ |

Cada variante tiene su propio `README.md` con el detalle.

### 3.5 Experimentos — `src/experiments/`

| Archivo | Descripción |
|---|---|
| `benchmark_runner.py` | Tiempos con `time.perf_counter` en 6 tamaños crecientes ($N = 50 \dots 1600$), verificación voraz = DP (Parte 1) y razón voraz/óptimo frente a $(1 - 1/e)$ (Parte 2). |
| `plot_generator.py` | Ajuste por mínimos cuadrados $t \approx c \cdot T(n)$, cálculo de $R^2$ y gráficas en `results/figures/`. |

---

## 4. Flujo de ejecución de un caso (`scripts/run_caso.py`)

```
 archivo.json
      │
      ▼
 [1] lector_caso.leer_caso ──(error)──► mensaje "ERROR EN EL CASO: ..." y código 2
      │  CasoEntrada: nodos (FederatedNode), k, B, topes
      ▼
 [2] Parte 2: SubmodularGreedySelector.select_participants(nodos, k, record_trace=True)
      │  A = nodos seleccionados, f(A), traza por paso
      ▼
 [3] Parte 1: GreedyBudgetAllocator.allocate(nodos de A, B, record_trace=True, caps=topes)
      │  x = asignaciones, U = Σ u_i(x_i), traza por unidad
      ▼
 [4] Medición de tiempos: se repiten [2], [3] y el flujo completo R veces SIN traza
      │  (mediana y todas las mediciones, en ms)
      ▼
 [5] verificacion.verificar_seleccion + verificar_reparto
      │  una comprobación por restricción (cumple / no cumple)
      ▼
 [6] Escritura: results/<caso>/salida.json y results/<caso>/traza.txt
      │
      ▼
 código de salida: 0 todo cumple · 1 alguna restricción falla
```

Decisiones de diseño:
- **La traza no cambia la decisión.** `record_trace` solo guarda datos; las pruebas comprueban que con y sin traza el resultado es idéntico.
- **El tiempo se mide sin traza.** Registrar la ganancia de todos los candidatos cuesta $O(N)$ extra por paso; si se midiera con traza, el tiempo no correspondería al $T(n)$ deducido.
- **El reparto se hace solo sobre $A$.** La verificación lo comprueba (`P1_solo_seleccionados`).
- **Conteo de operaciones.** La salida compara las evaluaciones de $f$ medidas con $\sum_{j=1}^{k}(N - j + 1) = Nk - \frac{k(k-1)}{2}$ y las operaciones de heap medidas con $k + 2B$ (o su versión con topes). Así la ejecución concreta se conecta con la deducción de $T(n)$.
- **Independencia del formato.** Toda la dependencia del formato JSON está en `lector_caso.py`; si hubiera que leer otro formato, solo se adapta ese archivo.

---

## 5. Estructuras de datos

| Estructura | Dónde | Por qué |
|---|---|---|
| **Bitset** (entero de Python) para $S_i$ | `FederatedNode.coverage_mask` | La unión es un `OR` y $\|S\|$ es `bit_count()`, con costo $\tau = O(\lceil m / 64 \rceil)$ palabras de máquina. |
| **Min-heap con prioridad negada** (`heapq`) | `greedy_budget.py` | Simula un Max-Heap: extracción e inserción en $O(\log N)$, construcción en $O(N)$. Las tuplas `(-ganancia, node_id, nodo)` desempatan por `node_id`, lo que hace el resultado determinista. |
| **Diccionario** `node_id → x_i` | Asignaciones | Acceso $O(1)$ y salida directa a JSON. |

---

## 6. Trazas

| Parte | Clase | Campos por paso |
|---|---|---|
| Selección | `SelectionStepTrace` | `step`, `utility_before` = $f(A_{j-1})$, `candidate_gains` (ganancia de **cada** candidato), `chosen_node_id`, `chosen_gain`, `utility_after` = $f(A_j)$, `selected_so_far` |
| Reparto | `AllocationStepTrace` | `unit`, `available_gains` ($\Delta u_i(x_i)$ de cada nodo con capacidad), `chosen_node_id`, `chosen_gain`, `new_priority` (`None` si el nodo llegó a su tope), `allocations_after`, `budget_used`, `cumulative_utility` |

---

## 7. Verificación de restricciones

| Identificador | Restricción | Parte |
|---|---|---|
| `P2_subconjunto` | $A \subseteq V$ | 2 |
| `P2_sin_repetidos` | Ningún nodo elegido dos veces | 2 |
| `P2_cardinalidad` | $\|A\| \le k$ | 2 |
| `P2_utilidad` | $f(A)$ reportada = $\|\bigcup_{i \in A} S_i\|$ recalculada | 2 |
| `P1_dominio` | $x_i \in \mathbb{N}_0$ | 1 |
| `P1_presupuesto` | $\sum x_i \le B$ | 1 |
| `P1_solo_seleccionados` | Solo reciben presupuesto los nodos de $A$ | 1 |
| `P1_topes` | $x_i \le c_i$ (solo si el caso declara topes) | 1 |
| `P1_utilidad` | Utilidad reportada = $\sum u_i(x_i)$ recalculada | 1 |

Las comprobaciones **recalculan** los valores desde la entrada; no confían en lo que reporta el algoritmo.

---

## 8. Pruebas realizadas

| # | Prueba | Alcance | Resultado |
|---|---|---|---|
| 1 | Voraz de la Parte 1 contra programación dinámica | `run_all.py`, Fase 1 ($N = 8$, $B = 25$) | Diferencia $\approx 10^{-14}$ |
| 2 | Voraz con topes contra programación dinámica con topes | 300 instancias aleatorias ($N \le 7$, $B \le 25$, topes en $[0, 6]$) | Igual al óptimo en todas; 61 terminan con $\sum x < B$ por topes |
| 3 | Razón voraz / óptimo de la Parte 2 contra $(1 - 1/e)$ | `run_all.py`, Fase 2 (30 instancias, $N = 14$, $k = 4$) y caso `entrada_G2` | Todas $\ge 0.632$; en 7 de 30 el voraz queda por debajo del óptimo (razón mínima 0.947); en `entrada_G2`, 28 / 30 = 0.933 |
| 4 | Traza consistente con la decisión | 20 instancias de 15 nodos | En cada paso el elegido es el de mayor ganancia de la traza; con y sin traza el resultado es idéntico |
| 5 | Verificación de restricciones con datos válidos e inválidos | 20 instancias + casos construidos con violaciones | Cumple con datos válidos; cada violación construida se detecta |
| 6 | Validación de la entrada | JSON con $k > N$, $B < 0$, tipo de utilidad desconocido, id repetido, campo faltante, JSON mal formado, archivo inexistente | Mensaje claro y código 2 en todos |
| 7 | Conteo de operaciones medido contra teórico | Caso de ejemplo de 15 nodos y caso con topes | Coinciden (65 / 65 evaluaciones de $f$; 45 / 45 y 10 / 10 operaciones de heap) |
| 8 | Escalabilidad | `run_all.py`, Fase 3 (6 tamaños) | Curvas medidas contra $O(N + B\log N)$ y $O(N k)$ en `results/figures/` |
| 9 | Variante 2: presupuesto por nodo y fallas por nodo | 200 configuraciones aleatorias con presupuestos pequeños; 4000 rondas para medir fallas | Ningún nodo supera $B_i^{\text{total}}$ y ninguna ronda supera $B_t$; frecuencia de falla $\approx q_i$ (error máximo 0.010) |
| 10 | Variante 3 aditiva contra fuerza bruta | 120 instancias ($N \le 5$, $B \le 8$, $\gamma \le 3$) | Óptimo en todas; con $\gamma = 0$ coincide con la Parte 1 |
| 11 | Variante 3 competitiva: cálculo incremental | 300 instancias contra la versión que recalcula $U_{\text{total}}$ completa | Mismas decisiones en todas (58 con factores truncados, 28 con parada antes de $B$) |
| 12 | Variante 3 competitiva: conteo de operaciones | $N = 50 \dots 400$ | Operaciones medidas = $\text{pasos} \cdot (N + 2\|E\|) + \text{actualizaciones} + 2\|E\|$ exactamente, es decir $O(B(N + \|E\|))$ |
| 13 | Variante 1 contra el óptimo | 200 instancias ($N = 12$, $L = 15$) | Razón mínima 0.842 (cota 0.316); nunca excede $L$ |

---

## 9. Dependencias y entorno

- Python 3.10 o superior (se usa `int.bit_count()`).
- `scripts/run_caso.py` y todos los algoritmos usan **solo la biblioteca estándar** (`json`, `heapq`, `itertools`, `time`, `statistics`, `argparse`).
- `numpy` y `matplotlib` (en `requirements.txt`) solo se necesitan para las gráficas de `scripts/run_all.py`.
