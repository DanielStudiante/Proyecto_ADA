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
| `models.py` | `ConcaveUtilityFunction` ($u_i(x) = \alpha \ln(1 + \beta x)$ o $\alpha(\sqrt{1 + \beta x} - 1)$), `TabularUtilityFunction` ($u(x)$ dada por tabla, p. ej. $(0, 6, 7)$), `FederatedNode` (utilidad, cobertura como bitset, costo, prob. de falla, presupuesto de ruido), `NetworkGraph`, `RoundState` (incluye la contabilidad de presupuesto de la V2) | Todas las capas |
| `data_generator.py` | `SyntheticInstanceGenerator`: nodos y grafos sintéticos con semilla fija | Experimentos y variantes |
| `lector_caso.py` | `leer_caso(ruta)` → `CasoEntrada`; valida el JSON y lanza `ErrorCaso` con mensaje claro | `run_caso.py` |
| `verificacion.py` | `verificar_seleccion(...)`, `verificar_reparto(...)` → `VerificationReport` con una `CheckResult` por restricción | `run_caso.py` |
| `lector_variante.py` | `leer_caso_variante(ruta)` → `CasoVariante`; valida el JSON de un caso de control de una variante (§10.2) | `run_variante.py` |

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
| `v1_costos_distintos/` | `KhullerBudgetedSelector.select(candidatos, L, record_trace=False)`: voraz por densidad ganancia/costo + mejor nodo individual; `brute_force_optimum(candidatos, L)`: óptimo por $2^N$ (referencia) | $\frac{1}{2}(1 - 1/e)$ (Khuller et al., 1999); $O(N^2\tau)$ |
| `v2_multi_ronda_fallas/` | `MultiRoundSimulator.run_simulation(nodos, T, k, B, failure_prob=q, policy, seed)`: $T$ rondas; cada nodo falla con probabilidad $q$ (o su $q_i$ si `failure_prob` es `None`); selección y luego reparto por ronda, con tope por nodo = presupuesto restante; políticas `uniform` ($\lfloor B/T \rfloor$) y `front_loaded` ($\propto T - t + 1$); lo no gastado pasa a la ronda siguiente | Simulación; cada nodo nunca supera $B_i^{\text{total}}$; $O(T(Nk\tau + N + B\log N))$ |
| `v3_nodos_relacionados/` | `NetworkEffectsModeler`: caso aditivo con $w_i(x) = u_i(x) + \gamma \deg(i) \sqrt{x}$ resuelto con el voraz de la Parte 1 (`solve_additive_case`); caso de competencia con `solve_competitive_greedy` (voraz por impacto neto incremental, parada si $\Delta_{\text{neto}} \le 0$) y `solve_competitive_heuristic` (mejor entre ese voraz y `best_single_node_concentration`); óptimos exhaustivos de referencia; control de la guía (`run_control_case`) y contraejemplo en estrella (`run_counterexample`) | Aditivo: exacto, $O(N + \|E\| + B\log N)$; competencia: heurístico, $O(B(N + \|E\|))$ |

Cada variante tiene su propio `README.md` con el detalle.

### 3.5 Experimentos — `src/experiments/`

| Archivo | Descripción |
|---|---|
| `benchmark_runner.py` | Tiempos con `time.perf_counter` en 6 tamaños crecientes ($N = 50 \dots 1600$), verificación voraz = DP (Parte 1) y razón voraz/óptimo frente a $(1 - 1/e)$ (Parte 2). Segunda entrega: `benchmark_variante1`, `benchmark_variante2`, `benchmark_variante3_aditivo`, `benchmark_variante3_competencia` (al menos 5 tamaños cada una, con el término teórico de cada tamaño), `verify_khuller_ratio` y `verify_additive_optimality`. |
| `plot_generator.py` | Ajuste por mínimos cuadrados $t \approx c \cdot T(n)$, cálculo de $R^2$ y gráficas en `results/figures/`. `plot_variant_time_vs_theory` hace lo mismo para cualquier variante. |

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
| 14 | Casos de control de la segunda entrega | `run_variante.py` sobre los 4 casos de `data/casos/variantes/`, en una copia limpia del repositorio | Código 0 en los 4; V3 competencia reproduce los valores de la guía (voraz $(2,0)$ con 7, óptimo $(0,2)$ con 9, heurística 9); dos ejecuciones dan el mismo `salida.json` salvo fecha y tiempos |
| 15 | Variante 3 competencia: heurística | 300 instancias ($N \le 5$, $B \le 5$, $\gamma \in \{0.3, \dots, 2.5\}$, utilidades por tabla y log/sqrt, con $u(0) \ne 0$ en algunas) | Voraz incremental = voraz que recalcula $U$ completa en 300/300; voraz $\le$ heurística $\le$ óptimo exhaustivo en 300/300 (la heurística mejora al voraz en 17); la fórmula de concentración coincide con la evaluación directa en 300/300 |
| 16 | Variante 1: traza y cota | 200 instancias ($N \le 12$, $L$ entre 10 % y 80 % de la suma de costos) | En cada paso el elegido tiene la mayor densidad y todos los candidatos caben; con y sin traza el resultado es igual; razón mínima contra el óptimo $2^N$: 0.778 (cota 0.316); nunca excede $L$ |
| 17 | Variante 2: arrastre y políticas | 200 configuraciones aleatorias ($T \le 8$, $q \in \{0, 0.2, 0.5, 0.9\}$, topes pequeños, ambas políticas) | $B_t$ igual a $\lfloor B/T \rfloor$ o $\lfloor B(T-t+1)/(T(T+1)/2) \rfloor$; arrastre encadenado, topes y cuadre $\sum g_t + r_T + (B - \sum B_t) = B$ en 200/200 (153 rondas gastan arrastre recibido) |
| 18 | Variante 2: casos extremos y frecuencia de falla | $q = 1$, $q = 0$, residuo de redondeo, $q$ inválida; 400 rondas × 40 nodos | Con $q = 1$ todo el presupuesto se arrastra hasta el final; $q = 1.5$ lanza `ValueError`; frecuencia de falla 0.302 con $q = 0.3$ y 0.083 con $q_i$ por nodo (media 0.081) |
| 19 | Variante 3 aditiva con traza | 60 instancias ($N \le 4$, $B \le 6$) | Igual al óptimo exhaustivo; con y sin traza la misma asignación; una entrada de traza por unidad |
| 20 | Validación de los casos de control | 16 archivos inválidos (sin `variante`, variante desconocida, tabla no cóncava o decreciente, ids de V3 no consecutivos, aristas inválidas, $\gamma < 0$, $k > N$, $q > 1$, política desconocida, sin semilla, sin costo, $L = 0$, JSON mal formado, archivo inexistente) y un `esperado` erróneo | Código 2 con mensaje que indica el campo en los 16; código 1 y la comprobación `CTRL_*` marcada como FALLA con el `esperado` erróneo |
| 21 | Datos de prueba de la profesora (G2) | `run_variante.py` sobre los 3 archivos de `data/casos/docente/g2/`, comparado con un cálculo independiente hecho fuera del proyecto | Código 0 en los 4 casos; V1: voraz N01, N08, N05, N02 con $f = 12$ = óptimo; V2: uniforme $(5,5,5)$ con 406, concentrada $(7,5,2)$ con 360 y residuo 1; V3 aditivo: $U = 118$ = programación dinámica; V3 competencia: voraz $\{N10: 2\}$ con 16, heurística $\{N09: 2\}$ con 18 = óptimo exhaustivo, voraz miope 11.5 |
| 22 | Regresión de los controles del equipo | Los 4 casos de `data/casos/variantes/` antes y después de agregar el formato docente | Mismo `resultado` en los 4; en el aditivo solo se agregan `optimo_programacion_dinamica` y `V3A_optimo_pd` |
| 23 | Validación del formato docente | 6 archivos inválidos (`por_ronda` con menos rondas, id inexistente en una falla, aditivo sin `h`, arista N01–N01, tope negativo, `h` no cóncava) | Código 2 con mensaje que indica el campo en los 6 |

---

## 9. Dependencias y entorno

- Python 3.10 o superior (se usa `int.bit_count()`).
- `scripts/run_caso.py` y todos los algoritmos usan **solo la biblioteca estándar** (`json`, `heapq`, `itertools`, `time`, `statistics`, `argparse`).
- `numpy` y `matplotlib` (en `requirements.txt`) solo se necesitan para las gráficas de `scripts/run_all.py`.

---

## 10. Segunda entrega: módulos y formatos nuevos

### 10.1 Módulos nuevos o modificados

| Módulo | Cambio |
|---|---|
| `src/core/models.py` | `TabularUtilityFunction(valores)`: $u(x)$ = `valores[x]` (constante después del último índice), con la misma interfaz `evaluate` / `marginal_gain`. `RoundState` agrega `scheduled_budget`, `carry_in`, `available_budget`, `spent_budget`, `carry_out` y `available_nodes`. |
| `src/core/lector_variante.py` | Nuevo. Lee y valida los casos de control de las variantes (§10.2) y los datos de prueba de la profesora (§10.6); `leer_casos_variante` detecta el formato y devuelve una lista de casos. Los errores usan la misma `ErrorCaso` que `lector_caso.py`. |
| `scripts/run_variante.py` | Nuevo. Ejecuta un caso de control: corre la variante con traza, mide el tiempo sin traza (mediana de `--repeticiones`), comprueba restricciones y valores de control, y escribe `results/<caso>/salida.json` y `traza.txt`. Si el archivo trae varios casos (V3 docente: aditivo y competencia) ejecuta todos, cada uno en su carpeta. Código de salida 0 / 1 / 2 como `run_caso.py`. |
| `khuller_greedy.py` | `select(..., record_trace=False)` y nuevos campos del resultado (`density_*`, `singleton_*`, `step_traces`, `singleton_values`); `brute_force_optimum`. |
| `multi_round_sim.py` | Fallas con $q$ global, políticas $\lfloor B/T \rfloor$ y $\propto T - t + 1$, arrastre de lo no gastado; el resultado agrega `round_budgets`, `total_spent`, `unspent_budget` y `unscheduled_budget`. `fixed_failures` (opcional): lista de $T$ conjuntos con los nodos caídos en cada ronda; si se da, no se sortea. |
| `network_effects.py` | Voraz por impacto neto separado (`solve_competitive_greedy`), concentración en un nodo, heurística propuesta como la mejor de las dos, óptimos exhaustivos (aditivo y competencia), traza opcional en ambos casos y caso de control de la guía. Para los datos docentes: $h$ como parámetro (por defecto $\sqrt{x}$), topes por nodo (`caps`) en ambos casos y `dp_additive_optimum` (óptimo exacto del aditivo por programación dinámica sobre $w_i$, $O(N \cdot B \cdot c)$). |
| `benchmark_runner.py`, `plot_generator.py`, `run_all.py` | Validaciones y mediciones de las variantes (Fases 4–6). |

### 10.2 Formato de los casos de control (`data/casos/variantes/*.json`)

```json
{
  "caso": "v3_competencia_control",
  "variante": "v3_competencia",
  "descripcion": "texto libre",
  "parametros": {"B": 2, "gamma": 1.0},
  "aristas": [[0, 1]],
  "esperado": {"voraz": {"asignacion": [2, 0], "utilidad": 7},
               "optimo": {"asignacion": [0, 2], "utilidad": 9},
               "heuristica": {"utilidad": 9}},
  "nodos": [
    {"id": 0, "utilidad": {"tipo": "tabla", "valores": [0, 6, 7]}},
    {"id": 1, "utilidad": {"tipo": "tabla", "valores": [0, 5, 9]}}
  ]
}
```

| Campo | Variante | Regla |
|---|---|---|
| `variante` | todas | `v1`, `v2`, `v3_aditivo` o `v3_competencia` |
| `parametros` | v1 | `{"L": número > 0}` |
| | v2 | `{"T": ≥ 1, "k": 1..N, "B": ≥ 0, "q": [0, 1], "semilla": ≥ 0, "politicas": ["uniform", "front_loaded"]}` (`politicas` opcional) |
| | v3 | `{"B": entero ≥ 0, "gamma": número ≥ 0}` |
| `nodos[].cobertura` | v1, v2 | obligatoria (lista de enteros ≥ 0); opcional en v3 |
| `nodos[].utilidad` | v2, v3 | `{"tipo": "log"/"sqrt", "alpha" > 0, "beta" > 0}` o `{"tipo": "tabla", "valores": [...]}`; la tabla debe ser no decreciente y cóncava |
| `nodos[].costo` | v1 | número > 0 |
| `nodos[].presupuesto_ruido` | v2 | entero ≥ 0 (opcional; por defecto 100) |
| `aristas` | v3 | pares `[u, v]` de ids distintos; en v3 los ids deben ser $0..N-1$ |
| `esperado` | opcional | v1: `seleccion`, `utilidad`, `estrategia`, `optimo`; v3 aditivo: `voraz_es_optimo`; v3 competencia: `voraz` / `optimo` / `heuristica` con `asignacion` (lista por id) y `utilidad` |

### 10.3 Salida (`results/<caso>/salida.json`)

Campos comunes: `caso`, `variante`, `descripcion`, `archivo`, `fecha`, `tamano_entrada`, `parametros`, `resultado`, `tiempos_ms` (mediana y mediciones), `comprobaciones` (lista de `{nombre, descripcion, observado, esperado, cumple}`) y `todas_cumplen`. El contenido de `resultado` depende de la variante:

| Variante | `resultado` |
|---|---|
| v1 | selección, utilidad, costo, estrategia, solución del voraz por densidad (en orden de elección), mejor nodo individual, óptimo exacto, razón contra el óptimo, evaluaciones y su cota $N(N+1)/2 + N$ |
| v2 | por política: $B_t$ programado, utilidad total y por ronda, gastado, no gastado al final, no programado, participaciones, consumo por nodo y una entrada por ronda (fallan, disponibles, $A_t$, $f(A_t)$, $x$, gastado, arrastre) |
| v3 aditivo | asignación del voraz, utilidad, óptimo por programación dinámica, óptimo exhaustivo (o el motivo por el que se omite) y grados; con topes, también `topes` |
| v3 competencia | voraz por impacto neto, mejor concentración en un nodo, heurística propuesta (con la estrategia elegida), óptimo exhaustivo y voraz miope de la Parte 1; con topes, también `topes` |

En el formato docente la salida usa los ids del archivo (`N01`, ...), las asignaciones son diccionarios `id → x` y se agregan `formato: "docente"` y `nodos` (orden interno de los ids).

### 10.4 Trazas de las variantes

| Variante | Clase | Campos por paso |
|---|---|---|
| V1 | `DensityStepTrace` | `step`, `utility_before`, `remaining_budget`, `candidates` (id → ganancia, costo, densidad de cada candidato que cabe), `chosen_node_id` (`None` si se detiene), `utility_after`; además `singleton_values` (id → $f(\{i\})$) |
| V2 | `RoundState` | `round_number`, `scheduled_budget`, `carry_in`, `available_budget`, `failed_nodes`, `available_nodes`, `selected_nodes`, `budget_allocations`, `round_coverage_utility`, `round_budget_utility`, `spent_budget`, `carry_out` |
| V3 aditivo | `AllocationStepTrace` (Parte 1) | ganancias de $w_i$ disponibles, nodo elegido y asignación tras cada unidad |
| V3 competencia | `CompetitiveStepTrace`, `ConcentrationTrace` | `unit`, `net_gains` ($\Delta_{\text{neto}}$ de cada nodo), `chosen_node_id`, `chosen_gain`, `allocations_after`; por nodo: `best_t` y `utility` de la mejor concentración |

### 10.5 Comprobaciones de `run_variante.py`

| Variante | Comprobaciones |
|---|---|
| V1 | `V1_factible` ($\sum c_i \le L$), `V1_sin_repetidos`, `V1_utilidad` (recalculada), `V1_mejor_de_dos`, `V1_cota` (razón contra el óptimo $\ge \tfrac12(1 - 1/e)$) y `CTRL_*` |
| V2 (por política) | `cupo` ($\lvert A_t \rvert \le k$), `disponibles` (no se eligen nodos caídos), `gasto` ($\sum x = g_t \le D_t$), `arrastre` ($r_{t-1}$ entra a la ronda $t$), `topes` (ningún nodo supera $B_i$), `cuadre` ($\sum g_t + r_T + (B - \sum B_t) = B$) |
| V3 aditivo | `V3A_presupuesto` ($\sum x = B$, o $\min(B, \sum c_i)$ con topes), `V3A_topes` (solo con topes), `V3A_dominio`, `V3A_optimo` (igual al exhaustivo con la fórmula original; solo si hay a lo más 100 000 candidatas), `V3A_optimo_pd` (igual a la programación dinámica) y `CTRL_voraz_es_optimo` |
| V3 competencia | `V3C_presupuesto` ($\sum x \le B$), `V3C_topes` (solo con topes), `V3C_utilidad` (recalculada), `V3C_no_peor_que_voraz` y `CTRL_*` (valores de la guía) |

### 10.6 Datos de prueba de la profesora (`data/casos/docente/g2/`)

`run_variante.py` lee también el formato de los datos de prueba de la segunda entrega (copiados sin cambios de los archivos de la profesora). Solo cambia la capa de entrada: los algoritmos son los mismos y no se fuerza ningún valor.

| Archivo | Caso(s) | Cómo se interpreta |
|---|---|---|
| `variante_1.json` (`costos_participacion`) | `docente_variante_1` (v1) | $L$ = `presupuesto_participacion_W`; $c_i$ = `costo_participacion`; los elementos de `cubre` (texto) se numeran en orden de aparición |
| `variante_2.json` (`rondas_con_fallas`) | `docente_variante_2` (v2) | $T$ = `numero_rondas`, $k$ = `cupo_participantes_por_ronda_k`, $B$ = `presupuesto_ruido_B`; `fallas.modo = "fijadas"` con `por_ronda` (una lista de ids por ronda, no se sortea) o, si no, `fallas.q` y `fallas.semilla`; $B_i$ = `presupuesto_total_nodo`; $u_i$ = tabla `utilidad` |
| `variante_3.json` | `docente_variante_3_aditivo` y `docente_variante_3_competencia` | $B$ = `presupuesto_ruido_B`, $\gamma$ = `gamma`, `grafo` = lista de `{u, v}`, $u_i$ = tabla `utilidad`, tope $x_i \le$ `presupuesto_total_nodo`; en el aditivo $h$ = tabla `h` |

Validaciones propias: los ids de `nodos` son únicos; `numero_nodos` coincide con la lista; `por_ronda` tiene $T$ listas con ids existentes; las aristas unen dos ids distintos existentes; las tablas `utilidad` y `h` son no decrecientes y cóncavas; los topes son enteros $\ge 0$. Cualquier violación da código 2 con el campo en el mensaje.

En el aditivo con $N = 10$, $B = 8$ y topes 3 la enumeración tendría $4^{10} = 1\,048\,576$ candidatas, por lo que se omite y la referencia exacta es la programación dinámica (la enumeración se usa solo hasta 100 000 candidatas). En competencia ($B = 2$) se enumeran las 66 asignaciones con $\sum x \le 2$.
