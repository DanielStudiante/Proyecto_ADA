# Informe de la Segunda Entrega — ADAG 2026-B
## Grupo 2 · Red — Subproyecto 2: Reparto de Presupuesto y Selección de Participantes

Este informe cubre las tres variantes que la guía de la segunda entrega asigna al G2. Cada sección presenta el tamaño de la entrada, la deducción de $T(n)$, la garantía o el contraejemplo, el caso de control y la medición contra la teoría. La formalización y la reducción de la primera entrega se conservan sin cambios (`docs/DOCUMENTACION_TEORICA.md`, §1–§3), y la solución base sigue ejecutándose (`python scripts/run_caso.py data/casos/entrada_G2.json`).

**Reproducción.** Todos los números de este informe salen del código del repositorio, sin editar la lógica:

| Evidencia | Comando | Salida |
|---|---|---|
| Control V1 | `python scripts/run_variante.py data/casos/variantes/v1_control.json` | `results/v1_control/` |
| Control V2 | `python scripts/run_variante.py data/casos/variantes/v2_control.json` | `results/v2_control/` |
| Control V3 aditivo | `python scripts/run_variante.py data/casos/variantes/v3_aditivo_control.json` | `results/v3_aditivo_control/` |
| Control V3 competencia (guía) | `python scripts/run_variante.py data/casos/variantes/v3_competencia_control.json` | `results/v3_competencia_control/` |
| Datos de prueba de la profesora, V1 | `python scripts/run_variante.py data/casos/docente/g2/variante_1.json` | `results/docente_variante_1/` |
| Datos de prueba de la profesora, V2 | `python scripts/run_variante.py data/casos/docente/g2/variante_2.json` | `results/docente_variante_2/` |
| Datos de prueba de la profesora, V3 | `python scripts/run_variante.py data/casos/docente/g2/variante_3.json` | `results/docente_variante_3_aditivo/` y `results/docente_variante_3_competencia/` |
| Validaciones y mediciones | `python scripts/run_all.py` | consola (copia en `results/run_all_salida.txt`) y `results/figures/` |

Cada carpeta de control tiene `salida.json` (resultado, tiempos, comprobaciones) y `traza.txt` (traza paso a paso). Los tiempos de los controles son la mediana de 7 repeticiones sin traza (`--repeticiones 7`). Todas las instancias usan semilla fija. Los tiempos dependen de la máquina; lo que se contrasta con la teoría es su crecimiento, no su valor absoluto.

**Notación común.** $N$ = número de nodos; $m = |U|$ = tamaño del universo de datos; $\tau = \lceil m/64 \rceil$ = palabras de 64 bits de un bitset (costo de una unión y un conteo de bits); $k$ = cupo de selección; $B$ = presupuesto discreto; $|E|$ = aristas del grafo.

**Método de medición.** Para cada pieza se mide el tiempo medio (`time.perf_counter`, 3 a 5 repeticiones) en al menos cinco tamaños crecientes, se calcula el término teórico $g(n)$ y se ajusta $t \approx c \cdot g(n)$ por mínimos cuadrados a través del origen ($c = \sum g\,t / \sum g^2$). Si $T(n) = \Theta(g(n))$, la razón $t / g(n)$ debe mantenerse aproximadamente constante y el ajuste debe tener $R^2$ cercano a 1.

---

## 1. Variante 1 — Costos de Participación Distintos

**Problema.** Cada nodo $i$ tiene costo $c_i > 0$ y hay un presupuesto de costo $L$:
$$\max_{A \subseteq V} f(A) = \Big|\bigcup_{i \in A} S_i\Big| \quad \text{s.a.} \quad \sum_{i \in A} c_i \le L .$$

**Algoritmo** (`src/variantes/v1_costos_distintos/khuller_greedy.py`). Se entrega el mejor entre:
1. el **voraz por utilidad/costo**: en cada paso agrega el nodo que cabe en el presupuesto restante con mayor $\frac{f(A \cup \{v\}) - f(A)}{c_v}$, hasta que ninguno que quepa aporte ganancia positiva;
2. el **mejor nodo individual** $v^* = \arg\max_{c_i \le L} f(\{i\})$.

Desempate en ambos: el primer nodo en el orden de entrada (comparación estricta).

### 1.1 Tamaño de la entrada
$n = (N, m, L)$. La entrada ocupa $\Theta(N \tau)$ palabras (un bitset y un costo por nodo). $L$ es un número y no entra en el tiempo del algoritmo.

### 1.2 Deducción de $T(n)$
- **Voraz por densidad.** Cada iteración agrega un nodo o termina, así que hay a lo sumo $N$ iteraciones. En la iteración $j$ quedan $N - j + 1$ candidatos; para cada uno se compara el costo ($O(1)$) y, si cabe, se calcula la ganancia con una unión de bitsets y un conteo de bits ($O(\tau)$). Agregar el elegido cuesta $O(\tau)$:
$$T_{\text{dens}}(N, \tau) \le \sum_{j=1}^{N} \big[(N - j + 1)\,c_1 \tau + c_2 \tau\big] = c_1 \tau \frac{N(N+1)}{2} + c_2 N \tau = O(N^2 \tau).$$
- **Mejor nodo individual.** Un recorrido de los $N$ nodos con un conteo de bits cada uno: $O(N\tau)$.
- **Comparación final:** $O(1)$.

$$T(N, \tau) = O(N^2 \tau) + O(N \tau) = O(N^2 \tau) = O\Big(N^2 \Big\lceil \frac{m}{64} \Big\rceil\Big).$$

Conteo exacto en la implementación: el número de evaluaciones de ganancia es a lo sumo $\frac{N(N+1)}{2} + N$. En la medición con $N = 100$ el voraz agrega los 100 nodos y se cuentan $5150 = 5050 + 100$ evaluaciones, justo la cota.

### 1.3 Garantía citada
**Teorema (Khuller, Moss y Naor, 1999).** Si $A$ es la mejor entre la solución del voraz por densidad y el mejor nodo individual, entonces
$$f(A) \ge \frac{1}{2}\Big(1 - \frac{1}{e}\Big)\, f(A^*) \approx 0.316\, f(A^*).$$

**Por qué hace falta el mejor nodo individual.** El voraz por densidad solo puede ser arbitrariamente malo: con un nodo de costo $\varepsilon$ y ganancia $2\varepsilon$ y otro de costo $L$ y ganancia $L$, toma primero el de densidad $2$ y ya no le cabe el segundo, así que obtiene $2\varepsilon$ cuando el óptimo es $L$. El control de abajo es una instancia concreta de ese fenómeno.

**Validación empírica** (`run_all.py`, Fase 4): en 30 instancias aleatorias con $N = 12$ y $L$ = 30 % de la suma de costos, comparadas con el óptimo exacto por enumeración de los $2^{12}$ subconjuntos, la razón mínima fue $0.8800$ y la media $0.9830$ (7 instancias por debajo del óptimo). Todas respetan la cota $0.3161$.

### 1.4 Caso de control
`data/casos/variantes/v1_control.json` (construido por el equipo): $N = 5$, $m = 12$, $L = 10$.

| Nodo | Cobertura | Costo | Densidad inicial |
|---|---|---|---|
| 0 | $\{0, 1\}$ | 1 | 2.00 |
| 1 | $\{0, \dots, 9\}$ | 10 | 1.00 |
| 2 | $\{2, 3\}$ | 2 | 1.00 |
| 3 | $\{10, 11\}$ | 3 | 0.67 |
| 4 | $\{4, 5, 6\}$ | 4 | 0.75 |

| | Selección | $f$ | Costo |
|---|---|---|---|
| Voraz por densidad (orden de elección) | $0, 2, 4, 3$ | 9 | 10 |
| Mejor nodo individual | $1$ | 10 | 10 |
| **Salida** (`best_singleton`) | $\{1\}$ | **10** | 10 |
| Óptimo exacto ($2^5$ subconjuntos) | $\{1\}$ | 10 | 10 |

Tiempo: 0.0062 ms (mediana de 7). La traza (`results/v1_control/traza.txt`) muestra en cada paso la ganancia, el costo y la densidad de cada candidato que cabe: tras tomar el nodo 0, el nodo 1 ya no cabe (costo 10 > 9) y desaparece de la lista. Se cumplen las 9 comprobaciones: factibilidad, sin repetidos, utilidad recalculada desde la entrada, salida igual al máximo de las dos estrategias, cota de Khuller y los cuatro valores de control.

### 1.5 Medición contra $T(n)$
$m = 8000$ fijo ($\tau = 125$) y $L$ = suma de todos los costos, para que el voraz agregue $\Theta(N)$ nodos (peor caso cuadrático). Fuente: `results/run_all_salida.txt`.

| $N$ | Nodos elegidos | Evaluaciones | Tiempo (ms) | $t / (N^2\tau)$ (ns) |
|---|---|---|---|---|
| 50 | 49 | 1 324 | 0.791 | 2.53 |
| 100 | 100 | 5 150 | 2.653 | 2.12 |
| 200 | 198 | 20 299 | 11.409 | 2.28 |
| 400 | 396 | 80 594 | 52.357 | 2.62 |
| 800 | 777 | 320 947 | 224.692 | 2.81 |

Ajuste $t \approx c\,N^2\tau$: $c = 2.795 \times 10^{-9}$ s, $R^2 = 0.9994$ (`results/figures/variant1_time_vs_theory.png`). Al duplicar $N$ el tiempo se multiplica por cerca de 4, como predice $N^2$, y la razón se mantiene entre 2.1 y 2.8 ns.

---

## 2. Variante 2 — $T$ Rondas con Fallas de Probabilidad $q$

**Problema.** El proceso se repite $T$ rondas. En cada ronda cada nodo falla de forma independiente con probabilidad $q$; entre los que no fallan se eligen hasta $k$ con el voraz submodular (Parte 2) y se reparte el presupuesto de la ronda entre ellos con el voraz de la Parte 1. Cada nodo tiene un presupuesto de ruido $B_i$ para todo el horizonte, que se aplica como tope en cada ronda (lo que le queda).

**Políticas de gasto** (`src/variantes/v2_multi_ronda_fallas/multi_round_sim.py`):
- **Uniforme:** $B_t = \lfloor B/T \rfloor$.
- **Concentrada al inicio:** $B_t$ proporcional a $T - t + 1$, es decir $B_t = \big\lfloor B\,(T - t + 1) / \tfrac{T(T+1)}{2} \big\rfloor$.

**Arrastre.** Lo no gastado pasa a la ronda siguiente: el disponible de la ronda $t$ es $D_t = B_t + r_{t-1}$, con $r_0 = 0$, y queda $r_t = D_t - g_t$, donde $g_t$ es lo gastado. Una ronda deja algo sin gastar si no hay nodos disponibles o si los topes de los seleccionados no alcanzan. El residuo del redondeo, $B - \sum_t B_t$, no se programa y se reporta aparte; con $B$ múltiplo de $T$ y de $T(T+1)/2$ es cero.

### 2.1 Tamaño de la entrada
$n = (N, m, k, T, B, q)$, con $\tau = \lceil m/64 \rceil$. Se lee la instancia ($\Theta(N\tau)$ palabras) y los números $k$, $T$, $B$ y $q$.

### 2.2 Deducción de $T(n)$
Calcular la secuencia $B_1, \dots, B_T$ cuesta $O(T)$. En la ronda $t$:
1. Sorteo de fallas y filtro de nodos disponibles (falla o presupuesto agotado): $O(N)$.
2. Voraz submodular con bitsets sobre $N_t \le N$ disponibles: $\sum_{j=1}^{k}(N_t - j + 1) \le Nk$ evaluaciones de $O(\tau)$, es decir $O(Nk\tau)$.
3. Reparto con Max-Heap y topes entre los $\le k$ seleccionados: $O(k)$ para construir el heap y $O(\log k)$ por unidad gastada, $O(k + g_t \log k)$. Actualizar consumos y arrastre: $O(k)$.

Sumando sobre las $T$ rondas y usando $\sum_t g_t \le B$ (el arrastre solo mueve presupuesto de una ronda a otra, no lo crea):
$$T(n) = O(T) + \sum_{t=1}^{T} O(N + Nk\tau + k + g_t \log k) = O\big(T(Nk\tau + N) + B\log N\big) \subseteq O\big(T(Nk\tau + N + B\log N)\big),$$
que es la cota que pide la guía.

### 2.3 Argumento: comparación de políticas
Para un conjunto fijo $A$, sea $V_A(b)$ la utilidad del reparto óptimo de $b$ unidades entre los nodos de $A$. $V_A$ es cóncava en $b$, porque $V_A(b+1) - V_A(b)$ es la ganancia de la unidad $b+1$ del voraz y esas ganancias son no crecientes (el heap siempre saca el máximo y, por la concavidad de las $u_i$, lo que se reinserta es menor o igual). Si todas las rondas tuvieran el mismo $A$, la utilidad del reparto sería $\sum_t V_A(B_t)$ con $\sum_t B_t$ fijo, y por la concavidad (Jensen discreto) es máxima cuando los $B_t$ están balanceados: pasar una unidad de una ronda con más presupuesto a una con menos no disminuye la suma. **Por eso se espera que la política uniforme rinda más.** Con fallas, topes y arrastre las rondas no son idénticas y el argumento explica la tendencia, pero no es un teorema para cada ejecución. Concentrar el gasto al inicio solo convendría si el modelo diera más peso a las primeras rondas, lo cual no se modela. Desarrollo completo en `docs/DOCUMENTACION_TEORICA.md`, §4.2.

**Resultado** (`run_all.py`, Fase 5; $N = 50$, $T = 12$, $k = 8$, $B = 624$, $q = 0.1$, $B_i = 200$, semilla 101; ambas políticas ven las mismas fallas):

| Política | $B_t$ | Utilidad acumulada | Gastado |
|---|---|---|---|
| Uniforme | 52 en cada ronda | **4256.58** | 624 |
| Concentrada al inicio | 96, 88, 80, …, 16, 8 | 4091.31 | 624 |

Gráfica: `results/figures/variant2_multi_round_policies.png`.

### 2.4 Caso de control
`data/casos/variantes/v2_control.json` (construido por el equipo): $N = 8$, $m = 16$, $T = 5$, $k = 3$, $B = 45$, $q = 0.2$, semilla 7 y $B_i = 8$ por nodo, para que los topes y el arrastre se activen. $B = 45$ es múltiplo de 5 y de 15, así que no hay residuo de redondeo.

| Política | $B_t$ | Utilidad total | Gastado | No gastado al final | Participaciones |
|---|---|---|---|---|---|
| Uniforme | 9, 9, 9, 9, 9 | 282.094619 | 43 | 2 | 15 |
| Concentrada | 15, 12, 9, 6, 3 | 281.328870 | 45 | 0 | 15 |

La traza (`results/v2_control/traza.txt`) registra en cada ronda $B_t$, el arrastre que entra, el disponible, los nodos que fallan, los disponibles, $A_t$, $f(A_t)$, el reparto $x$, lo gastado y el arrastre que sale. Por ejemplo, con la política concentrada la ronda 3 gasta 6 de 9 (los topes de los seleccionados no alcanzan) y la ronda 4 recibe esas 3 unidades: disponible $6 + 3 = 9$. Con la uniforme, en la ronda 5 los topes dejan 2 unidades sin gastar, que ya no tienen ronda siguiente. Tiempos (mediana de 7): 0.0911 ms uniforme y 0.0902 ms concentrada. Se cumplen las 12 comprobaciones, seis por política: $|A_t| \le k$, solo nodos que no fallaron, $\sum x = g_t \le D_t$, encadenamiento del arrastre, ningún nodo supera $B_i$ y cuadre $\sum g_t + r_T + (B - \sum B_t) = B$.

### 2.5 Medición contra $T(n)$
$T = 5$, $m = 150$ fijo ($\tau = 3$), $k = 0.1N$, $B = 5N$, $q = 0.1$, política uniforme.

| $N$ | $k$ | $B$ | Tiempo (ms) | $t / T(n)$ (ns) |
|---|---|---|---|---|
| 50 | 5 | 250 | 0.496 | 44.8 |
| 100 | 10 | 500 | 1.358 | 42.3 |
| 200 | 20 | 1 000 | 3.460 | 34.9 |
| 400 | 40 | 2 000 | 9.948 | 30.3 |
| 800 | 80 | 4 000 | 38.077 | 32.9 |
| 1 600 | 160 | 8 000 | 152.335 | 35.6 |

Ajuste $t \approx c\,T(Nk\tau + N + B\log_2 N)$: $c = 3.543 \times 10^{-8}$ s, $R^2 = 0.9993$ (`results/figures/variant2_time_vs_theory.png`). Con $k = 0.1N$ domina el término $TNk\tau \propto N^2$: el tiempo se multiplica por cerca de 4 al duplicar $N$ desde $N = 400$. En los tamaños pequeños la razón es algo mayor por los costos fijos de cada ronda.

---

## 3. Variante 3 — Nodos Unidos por un Grafo

Los nodos forman un grafo no dirigido $G = (V, E)$, con $N(i)$ el vecindario de $i$. Hay dos casos (`src/variantes/v3_nodos_relacionados/network_effects.py`).

### 3.1 Caso aditivo

**Modelo.** $\tilde u_i(\mathbf{x}) = u_i(x_i) + \gamma \sum_{j \in N(i)} h(x_j)$, con $\gamma \ge 0$ y $h$ cóncava y no decreciente. Por defecto $h(x) = \sqrt{x}$; en los datos de prueba de la profesora $h$ viene como tabla (§4), y el lector exige que sea no decreciente y cóncava. Esos datos traen además un tope por nodo, $x_i \le c_i$.

**Tamaño de la entrada.** $n = (N, |E|, B, \gamma)$: $N$ utilidades y la lista de adyacencia ($\Theta(N + |E|)$).

**Demostración de que el voraz de la Parte 1 sigue siendo óptimo.** Intercambiando el orden de la suma,
$$U(\mathbf{x}) = \sum_{i} u_i(x_i) + \gamma \sum_i \sum_{j \in N(i)} h(x_j) = \sum_i u_i(x_i) + \gamma \sum_j \deg(j)\, h(x_j) = \sum_i w_i(x_i),$$
con $w_i(x) = u_i(x) + \gamma \deg(i)\, h(x)$, porque cada $h(x_j)$ aparece una vez por cada vecino de $j$. Cada $w_i$ es suma de cóncavas crecientes con peso $\gamma\deg(i) \ge 0$, luego es cóncava y creciente, y $U$ es separable. El problema es exactamente el de la Parte 1 con $u_i$ reemplazada por $w_i$, y el argumento de intercambio de la Parte 1 (§2.3 de la documentación teórica) prueba que el voraz por ganancia marginal es óptimo. Con topes $x_i \le c_i$ el argumento no cambia: es la Parte 1 con topes, que el voraz resuelve de forma óptima descartando un nodo cuando llega a su tope. Si $\sum_i c_i < B$, el voraz gasta $\min(B, \sum_i c_i)$. $\blacksquare$

**Deducción de $T(n)$.** Construir las $w_i$ cuesta $O(N)$ ($\deg(i)$ es el tamaño de un conjunto, $O(1)$). El voraz con Max-Heap cuesta $O(N + B\log N)$ (Parte 1). La utilidad se reporta con la doble suma original como comprobación, $O(N + |E|)$:
$$T(N, B, |E|) = O(N + |E| + B\log N).$$

**Caso de control.** `data/casos/variantes/v3_aditivo_control.json`: camino $0-1-2-3$, $B = 6$, $\gamma = 0.5$. El voraz da $\mathbf{x} = (3, 1, 2, 0)$ con $U = 32.503967$, igual al óptimo exhaustivo sobre las 84 asignaciones con $\sum x_i = 6$, evaluadas con la fórmula original. También coincide con el óptimo por programación dinámica sobre las $w_i$, que no depende del voraz. La traza muestra en cada unidad las ganancias de $w_i$ y el nodo elegido. Tiempo: 0.0179 ms. Se cumplen 5 de 5 comprobaciones. Además, en `run_all.py` el voraz coincide con el óptimo exhaustivo en 10 de 10 grafos aleatorios ($N = 4$, $B = 6$).

**Medición.** $B = 5N$, grafo $G(N, p)$ con grado medio 4.

| $N$ | $\lvert E \rvert$ | $B$ | Tiempo (ms) | $t / T(n)$ (ns) |
|---|---|---|---|---|
| 100 | 175 | 500 | 1.040 | 289 |
| 200 | 376 | 1 000 | 2.226 | 271 |
| 400 | 803 | 2 000 | 3.661 | 198 |
| 800 | 1 612 | 4 000 | 7.397 | 180 |
| 1 600 | 3 179 | 8 000 | 16.220 | 180 |

Ajuste $t \approx c(N + |E| + B\log_2 N)$: $c = 1.817 \times 10^{-7}$ s, $R^2 = 0.9947$ (`results/figures/variant3_additive_time_vs_theory.png`). La razón baja en los tamaños pequeños, donde pesan los costos fijos (crear los nodos virtuales y el heap), y se estabiliza en unos 180 ns desde $N = 800$.

### 3.2 Caso de competencia

**Modelo.** $\tilde u_i(\mathbf{x}) = u_i(x_i)\,F_i$, con $F_i = \max\big(0, 1 - \tfrac{\gamma}{B}\sum_{j \in N(i)} x_j\big)$, y $U(\mathbf{x}) = \sum_i \tilde u_i(\mathbf{x})$ con $\sum_i x_i \le B$.

**Tamaño de la entrada.** $n = (N, |E|, B, \gamma)$.

**Contraejemplo: el control de la guía.** Dos nodos unidos por una arista, $\gamma = 1$, $B = 2$, $u_A = (0, 6, 7)$ y $u_B = (0, 5, 9)$ (`data/casos/variantes/v3_competencia_control.json`; las utilidades por tabla se leen con `TabularUtilityFunction`).

| $\mathbf{x}$ | $(1,0)$ | $(0,1)$ | $(2,0)$ | $(1,1)$ | $(0,2)$ |
|---|---|---|---|---|---|
| $U$ | 6 | 5 | 7 | $3 + 2.5 = 5.5$ | **9** |

- **Voraz** (por impacto neto, $\Delta_{\text{neto}}(i) = U(\mathbf{x} + \mathbf{e}_i) - U(\mathbf{x})$): en $(0,0)$, $\Delta(A) = 6 > \Delta(B) = 5$ y elige $A$. En $(1,0)$, $\Delta(A) = 1$ y $\Delta(B) = 5.5 - 6 = -0.5$, así que elige $A$ otra vez. **Resultado $(2, 0)$ con utilidad 7.**
- **Óptimo** (enumeración de las 6 asignaciones con $\sum x_i \le 2$): **$(0, 2)$ con utilidad 9.**
- Como referencia, el voraz miope de la Parte 1, que ignora la interferencia, da $(1, 1)$ con 5.5.

El voraz falla porque la primera unidad va al nodo con mayor ganancia inicial ($A$), que casi deja de crecer ($6 \to 7$), mientras que $B$ necesita las dos unidades para rendir ($5 \to 9$). Una vez activo $A$, dar una unidad a $B$ penaliza a $A$, y el voraz no deshace la primera decisión. En general, los términos cruzados $-\tfrac{\gamma}{B}u_i(x_i)x_j$ rompen la separabilidad y el argumento de intercambio deja de valer.

**Heurística propuesta.** Devuelve la mejor entre:
1. el **voraz por impacto neto**, con $\Delta_{\text{neto}}(i)$ calculado de forma incremental:
$$\Delta_{\text{neto}}(i) = [u_i(x_i + 1) - u_i(x_i)]\,F(S_i) + \sum_{j \in N(i)} u_j(x_j)\,[F(S_j + 1) - F(S_j)],$$
con $S_j = \sum_{l \in N(j)} x_l$. Se detiene si ningún $\Delta_{\text{neto}} > 0$, y en caso de empate gana el menor id;
2. la **mejor concentración en un solo nodo**, $\mathbf{x} = t\,\mathbf{e}_i$ con $1 \le t \le B$, evaluada como $U(t\,\mathbf{e}_i) = U(\mathbf{0}) + u_i(t) - u_i(0) + (F(t) - 1)\sum_{j \in N(i)} u_j(0)$. En caso de empate gana el menor id y luego el menor $t$.

Si las dos empatan, se conserva el voraz. La idea es la misma de la Variante 1: el componente 2 cubre el caso en que el voraz se compromete con un nodo que deja de crecer. **En el control llega a 9:** el voraz da $(2,0)$ con 7, la concentración en $B$ da $(0,2)$ con 9 y la heurística devuelve $(0, 2)$ con 9, que es el óptimo.

**Deducción de $T(n)$.**
- Componente 1: a lo sumo $B$ pasos. En cada uno se evalúa $\Delta_{\text{neto}}(i)$ para todos los nodos, con costo $\sum_i O(1 + \deg(i)) = O(N + 2|E|)$, y se actualizan $u_{i^*}$ y los $S_j$ de los vecinos del elegido en $O(\deg(i^*))$: $O(B(N + |E|))$.
- Componente 2: $O(\deg(i))$ por nodo para sumar $u_j(0)$ de sus vecinos y $O(B)$ para recorrer $t$: $O(NB + |E|)$.
- Elegir la mejor y evaluar $U$: $O(N + |E|)$.

$$T(N, B, |E|) = O\big(B(N + |E|)\big) + O(NB + |E|) = O\big(B(N + |E|)\big).$$

**Sin garantía de aproximación.** La heurística no es exacta. En un grafo estrella (centro 0 unido a las hojas 1 y 2, $B = 2$, $\gamma = 0.9$, $u_0 = 15\ln(1+x)$, $u_1 = u_2 = 14\ln(1+x)$) obtiene $(2, 0, 0)$ con $16.48$, mientras que el óptimo es $(0, 1, 1)$ con $19.41$ (`run_counterexample()`, impreso en la Fase 6 de `run_all.py`).

**Caso de control (evidencia).** `python scripts/run_variante.py data/casos/variantes/v3_competencia_control.json`. Se cumplen las 8 comprobaciones: $\sum x_i \le B$, utilidad recalculada desde la entrada, heurística $\ge$ voraz, y los cinco valores de la guía (voraz $(2,0)$ y 7; óptimo $(0,2)$ y 9; heurística 9). La traza registra $\Delta_{\text{neto}}$ de cada nodo en cada unidad, la mejor concentración de cada nodo y la decisión final. Tiempos (mediana de 7): heurística 0.0269 ms, voraz solo 0.0153 ms. Gráfica: `results/figures/variant3_counterexample.png`.

**Medición.** $B = N$, grafo $G(N, p)$ con grado medio 4 y $\gamma = 0.2$ (el factor nunca llega a 0 y el voraz gasta las $B$ unidades, así que se ejerce el término completo).

| $N$ | $\lvert E \rvert$ | $B$ | Unidades gastadas | Tiempo (ms) | $t / T(n)$ (ns) |
|---|---|---|---|---|---|
| 50 | 90 | 50 | 50 | 8.713 | 1 245 |
| 100 | 175 | 100 | 100 | 34.843 | 1 267 |
| 200 | 376 | 200 | 200 | 146.286 | 1 270 |
| 400 | 803 | 400 | 400 | 633.118 | 1 316 |
| 800 | 1 612 | 800 | 800 | 2 581.335 | 1 338 |

Ajuste $t \approx c\,B(N + |E|)$: $c = 1.336 \times 10^{-6}$ s, $R^2 = 1.0000$ (`results/figures/variant3_competitive_time_vs_theory.png`). Con $B = N$ y $|E| \approx 2N$ el término crece como $N^2$, y el tiempo se multiplica por cerca de 4 al duplicar $N$.

---

## 4. Datos de Prueba de la Profesora (G2)

Los tres archivos de prueba de la segunda entrega están en `data/casos/docente/g2/` sin cambios y se ejecutan con el mismo `run_variante.py`. Para leerlos solo se agregó la capa de entrada (fallas fijadas por ronda, $h$ por tabla y tope por nodo en la V3; Manual Técnico, §10.6). Los algoritmos son los mismos de las secciones 1–3. Los archivos no traen el resultado esperado, así que cada valor se contrasta con un óptimo exacto o con un cálculo independiente hecho fuera del proyecto.

| Caso | Resultado del código | Referencia |
|---|---|---|
| V1 ($N = 10$, $W = 12$) | Voraz por densidad N01, N08, N05, N02 con $f = 12$ (gana sobre el mejor nodo individual) | Óptimo $2^N$: 12 |
| V2 ($T = 3$, $k = 4$, $B = 15$, fallas fijadas) | Uniforme $B_t = (5, 5, 5)$: $U = 406$, gasta 15. Concentrada $B_t = (7, 5, 2)$: $U = 360$, gasta 14 | Cálculo independiente: mismos valores. La uniforme rinde más, como predice §2.3 |
| V3 aditivo ($B = 8$, $\gamma = 1$, topes 3) | Voraz sobre $w_i$: $U = 118$ | Programación dinámica: 118 (la enumeración tendría $4^{10}$ candidatas y se omite) |
| V3 competencia ($B = 2$, $\gamma = 1$, topes 3) | Voraz por impacto neto $\{N10: 2\}$ con 16; heurística $\{N09: 2\}$ con 18 (gana la concentración) | Óptimo exhaustivo (66 asignaciones): $\{N09: 2\}$ con 18. El voraz miope de la Parte 1 da 11.5 |

Observaciones. En la V2 concentrada, $\lfloor 15 \cdot 3/6 \rfloor = 7$, $\lfloor 15 \cdot 2/6 \rfloor = 5$ y $\lfloor 15 \cdot 1/6 \rfloor = 2$ suman 14: queda 1 unidad sin programar (decisión 1 de §5), que se reporta como `no_programado_por_redondeo`. La guía fija el piso para la política uniforme ($\lfloor B/T \rfloor$), pero no dice cómo redondear la concentrada. Por eso se aplica el mismo piso a las dos, y abajo se muestra cuánto cambiaría el resultado con otras reglas razonables para el residuo:

| Regla para la concentrada | $B_t$ | $U$ | Gasta |
|---|---|---|---|
| Piso, el residuo no se programa (la del código) | $(7, 5, 2)$ | 360 | 14 |
| Residuo a la ronda 1 (igual a mayores restos con empates hacia el inicio) | $(8, 5, 2)$ | 372 | 15 |
| Residuo a la última ronda (igual a piso acumulado, $B_t = \lfloor B C_t/S \rfloor - \lfloor B C_{t-1}/S \rfloor$, con $C_t = \sum_{s \le t} (T - s + 1)$) | $(7, 5, 3)$ | 388 | 15 |
| *Uniforme, como referencia* | $(5, 5, 5)$ | *406* | 15 |

Las dos filas alternativas se obtuvieron reemplazando solo la regla de $B_t$ en una copia de trabajo, con las mismas fallas fijadas; el código entregado usa la primera. Con cualquiera de las tres reglas la uniforme rinde más, como predice §2.3, así que la conclusión no depende de esta decisión; solo cambia el valor exacto de la concentrada. En el experimento de `run_all.py` ($B = 624$, $T = 12$) las tres reglas dan los mismos $B_t$, porque el residuo es cero.

En la primera ronda ninguna política gasta todo su $B_t$, porque los nodos elegidos llegan a sus topes, y lo sobrante pasa a la ronda 2 por el arrastre. En competencia se repite lo que muestra el control de la guía: el voraz por ganancia no llega al óptimo y la concentración en un nodo sí.

## 5. Consistencia y Decisiones del Equipo

- **Misma versión.** El informe, los manuales, el código y las evidencias (`results/`) corresponden al mismo commit. Los controles se regeneran con los comandos de la tabla inicial y `run_all.py` con `python scripts/run_all.py`.
- **Solución base.** La primera entrega no cambió: `python scripts/run_caso.py data/casos/entrada_G2.json` sigue dando $A = [0, 3, 5, 8, 6]$, $f(A) = 28$ y $U = 124.741211$ con las 9 comprobaciones cumplidas.
- **Decisiones donde la guía no precisa el detalle** (se pueden ajustar si la profesora indica otra cosa):
  1. El residuo del redondeo $B - \sum_t B_t$ no se programa en ninguna ronda y se reporta en `unscheduled_budget`. Es el mismo piso que la guía da para la uniforme, aplicado también a la concentrada. En los experimentos se elige $B$ para que sea cero. En los datos de la profesora queda 1 unidad; §4 muestra que con otras reglas para el residuo la concentrada daría 372 o 388, siempre por debajo de la uniforme (406).
  2. La probabilidad de falla es la misma $q$ para todos los nodos. El código conserva la opción de $q_i$ por nodo si no se pasa $q$.
  3. En la V2, todos los nodos sortean su falla en todas las rondas, para que las dos políticas vean las mismas fallas con la misma semilla.
  4. Desempates: V1, el primer nodo en el orden de entrada; V3 competencia, el menor id (voraz) y el menor id y luego el menor $t$ (concentración). Ninguno se eligió para forzar los números del control: con cualquier desempate el voraz da $(2,0)$, porque en el control no hay empates.
- **Casos construidos por el equipo.** La guía fija valores solo para el control de competencia de la V3. Los controles de la V1, la V2 y el caso aditivo de la V3 los construyó el equipo; sus valores esperados se calcularon a mano (V1) o se comprueban contra un óptimo exhaustivo (V1, V3 aditivo) o con invariantes (V2).

## 6. Referencias

1. Khuller, S., Moss, A., & Naor, J. (1999). The budgeted maximum coverage problem. *Information Processing Letters*, 70(1), 39–45.
2. Nemhauser, G. L., Wolsey, L. A., & Fisher, M. L. (1978). An analysis of approximations for maximizing submodular set functions—I. *Mathematical Programming*, 14(1), 265–294.
