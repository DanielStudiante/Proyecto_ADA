# Variante 3: Nodos Relacionados entre Sí en un Grafo G
## Subproyecto 2 — Reparto de Presupuesto y Selección de Participantes

---

## 1. Motivación y Modelado en Grafo

En una topología distribuida de nodos interconectados $G = (V, E)$, la asignación de presupuesto $x_i$ a un nodo no opera en el vacío: genera externalidades sobre sus vecinos $N(i) = \{j \in V : (i, j) \in E\}$. El enunciado distingue dos casos con propiedades algorítmicas radicalmente diferentes:

---

## 2. Caso Aditivo (Sinergias y Cooperación Vecinal)

### Formulación
La utilidad de cada nodo $i$ se incrementa con la actividad de sus vecinos:
$$\tilde{u}_i(x_i, \mathbf{x}_{N(i)}) = u_i(x_i) + \gamma \sum_{j \in N(i)} h(x_j)$$
donde $\gamma \ge 0$ es la tasa de sinergia y $h(x)$ es una función cóncava y monótona creciente. En la implementación se usa por defecto $h(x) = \sqrt{x}$ (`h_sinergia`). También se puede pasar otra $h$ con el parámetro `h`; así se usa la tabla de los datos de prueba de la profesora. Con el parámetro `caps` se aplican topes por nodo $x_i \le c_i$, y la demostración siguiente se mantiene en ambos casos. La utilidad reportada se calcula con la doble suma original como comprobación de la reducción.

### Demostración Formal de Optimalidad del Voraz
Calculamos la función objetivo global sumando sobre todos los nodos $i \in V$:
$$U_{\text{total}}(\mathbf{x}) = \sum_{i=1}^N \left( u_i(x_i) + \gamma \sum_{j \in N(i)} h(x_j) \right) = \sum_{i=1}^N u_i(x_i) + \gamma \sum_{i=1}^N \sum_{j \in N(i)} h(x_j)$$

Al intercambiar el orden de sumatoria en el término de vecindad:
$$\sum_{i=1}^N \sum_{j \in N(i)} h(x_j) = \sum_{j=1}^N \left( \sum_{i \in N(j)} 1 \right) h(x_j) = \sum_{j=1}^N \deg(j) \cdot h(x_j)$$

Renombrando la variable muda $j$ por $i$:
$$U_{\text{total}}(\mathbf{x}) = \sum_{i=1}^N \left[ u_i(x_i) + \gamma \cdot \deg(i) \cdot h(x_i) \right]$$

Definiendo la función de utilidad efectiva del nodo $i$:
$$w_i(x_i) \equiv u_i(x_i) + \gamma \cdot \deg(i) \cdot h(x_i)$$

Dado que la suma ponderada de funciones cóncavas y monótonas crecientes con pesos no negativos ($\gamma \deg(i) \ge 0$) es **cóncava y monótona creciente**, la utilidad total es:
$$U_{\text{total}}(\mathbf{x}) = \sum_{i=1}^N w_i(x_i)$$
la cual es **perfectamente separable nodo por nodo**.

**Conclusión:** El algoritmo voraz por ganancia marginal con Max-Heap sobre las funciones efectivas $w_i(x)$ **es matemáticamente óptimo**. Complejidad: $O(N)$ para construir las $w_i$ (el grado es $O(1)$ por nodo), $O(N + B \log N)$ para el voraz y $O(N + |E|)$ para evaluar $U_{\text{total}}$ con la doble suma: $T(N, B, |E|) = O(N + |E| + B \log N)$.

Comprobación contra el óptimo exhaustivo: `python scripts/run_variante.py data/casos/variantes/v3_aditivo_control.json`.

---

## 3. Caso Competitivo (Interferencia y Congestión de Canal)

### Formulación
Cuando varios nodos vecinos intentan transmitir gradientes simultáneamente a través de canales compartidos, sufren congestión e interferencia mutua:
$$\tilde{u}_i(\mathbf{x}) = u_i(x_i) \left( 1 - \frac{\gamma}{B} \sum_{j \in N(i)} x_j \right)$$
La utilidad total del sistema incorpora términos bilineales cruzados no separables:
$$U_{\text{total}}(\mathbf{x}) = \sum_{i=1}^N u_i(x_i) - \frac{\gamma}{B} \sum_{(i, j) \in E} [u_i(x_i) x_j + u_j(x_j) x_i]$$

### Caso de Control de la Guía: Por qué el Voraz Falla
Dos nodos $A$ y $B$ unidos por una arista, $\gamma = 1$, $B = 2$, $u_A = (0, 6, 7)$ y $u_B = (0, 5, 9)$ (utilidades dadas por tabla, `TabularUtilityFunction`).

1. **Voraz (por impacto neto):** la primera unidad va a $A$ ($\Delta_{\text{neto}} = 6 > 5$). Con $(1, 0)$, darle otra a $A$ suma $1$ y dársela a $B$ resta $0.5$ (porque penaliza a $A$), así que elige $A$ otra vez: $(2, 0)$ con utilidad $7$.
2. **Óptimo:** $(0, 2)$ con utilidad $9$ ($B$ necesita las dos unidades para rendir).
3. **Voraz miope de la Parte 1** (referencia, ignora la interferencia): $(1, 1)$ con $6 \cdot \tfrac12 + 5 \cdot \tfrac12 = 5.5$.

Comando: `python scripts/run_variante.py data/casos/variantes/v3_competencia_control.json`.

### Heurística Propuesta
Devuelve la mejor entre dos soluciones:

1. **Voraz por impacto marginal neto:** en cada paso asigna la unidad al nodo con mayor
$$\Delta_{\text{neto}}(i) = U_{\text{sistema}}(\mathbf{x} + \mathbf{e}_i) - U_{\text{sistema}}(\mathbf{x}),$$
calculado de forma incremental en $O(1 + \deg(i))$, porque sumar una unidad a $i$ solo cambia $u_i(x_i)$ y el factor de congestión de sus vecinos (fórmula en `docs/DOCUMENTACION_TEORICA.md`, §4.3). Si ningún nodo tiene $\Delta_{\text{neto}} > 0$, se detiene ($\sum x_i \le B$).
2. **Mejor concentración en un solo nodo:** la mejor asignación $x = t\,\mathbf{e}_i$ ($1 \le t \le B$), que se evalúa en $O(NB + |E|)$ con $U(t\,\mathbf{e}_i) = U(\mathbf{0}) + u_i(t) - u_i(0) + (F(t) - 1)\sum_{j \in N(i)} u_j(0)$.

La idea es la misma que en la Variante 1 (voraz por densidad frente al mejor nodo individual). En el control, el voraz da $7$ y la concentración en $B$ da $9$: la heurística llega a $9$, que es el óptimo.

**Complejidad:** el voraz evalúa los $N$ nodos en cada uno de los $B$ pasos, $\sum_i O(1 + \deg(i)) = O(N + |E|)$ por paso, y la concentración cuesta $O(NB + |E|)$:
$$T(N, B, |E|) = O(B \cdot (N + |E|))$$

**Sin garantía de aproximación:** en un grafo estrella (centro $0$ unido a las hojas $1$ y $2$, $B = 2$, $\gamma = 0.9$, $u_0 = 15\ln(1+x)$, $u_1 = u_2 = 14\ln(1+x)$) la heurística obtiene $(2, 0, 0)$ con $16.48$, mientras que el óptimo es $(0, 1, 1)$ con $19.41$ (`run_counterexample()`).
