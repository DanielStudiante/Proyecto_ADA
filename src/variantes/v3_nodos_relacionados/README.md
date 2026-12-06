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
donde $\gamma \ge 0$ es la tasa de sinergia y $h(x)$ es una función cóncava y monótona creciente. En la implementación se usa $h(x) = \sqrt{x}$ (`h_sinergia`), y la utilidad reportada se calcula con la doble suma original como comprobación de la reducción.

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

**Conclusión:** El algoritmo voraz por ganancia marginal con Max-Heap sobre las funciones efectivas $w_i(x)$ **es matemáticamente óptimo**. Complejidad: $T(N, B) = O(N + B \log N)$.

---

## 3. Caso Competitivo (Interferencia y Congestión de Canal)

### Formulación
Cuando varios nodos vecinos intentan transmitir gradientes simultáneamente a través de canales compartidos, sufren congestión e interferencia mutua:
$$\tilde{u}_i(\mathbf{x}) = u_i(x_i) \left( 1 - \frac{\gamma}{B} \sum_{j \in N(i)} x_j \right)$$
La utilidad total del sistema incorpora términos bilineales cruzados no separables:
$$U_{\text{total}}(\mathbf{x}) = \sum_{i=1}^N u_i(x_i) - \frac{\gamma}{B} \sum_{(i, j) \in E} [u_i(x_i) x_j + u_j(x_j) x_i]$$

### Contraejemplo Computable: Por qué el Voraz Clásico Falla
Consideremos un grafo estrella de 3 nodos:
- Nodo 0: Hub Central conectado al Nodo 1 y al Nodo 2.
- $B = 2$ unidades de presupuesto.
- Parámetro de interferencia $\gamma = 0.9$.
- $u_0(x) = 15 \ln(1 + x)$, mientras que $u_1(x) = u_2(x) = 14 \ln(1 + x)$.

1. **Voraz Miope (el de la Parte 1):** En el paso 1 compara solo $\Delta u_i(0)$: el nodo 0 tiene mayor ganancia (10.40 frente a 9.70) y recibe la unidad. En el paso 2, $\Delta u_0(1) = 6.08 < 9.70$, así que la unidad va a una hoja. Resultado: $(1, 1, 0)$, con factores de congestión $0.55$ en el centro y en esa hoja, y utilidad total $\approx 11.06$.
2. **Asignación Óptima:** Asignar $x = (0, 1, 1)$ a las dos hojas independientes. Como no están conectadas entre sí, no generan congestión mutua ($\sum x_j = 0$), alcanzando una utilidad total de $19.41$, estrictamente superior a la solución voraz (que obtiene solo el 57% del óptimo).
3. **Heurística de impacto neto (siguiente sección):** obtiene $(2, 0, 0)$ con $15\ln 3 \approx 16.48$. Mejora al voraz miope, pero tampoco es óptima: es una heurística sin garantía de aproximación.

### Heurística Voraz Penalizada por Impacto Marginal Neto
En lugar de mirar únicamente la ganancia individual $\Delta u_i$, nuestra heurística calcula en cada paso el impacto marginal neto sobre el sistema completo:
$$\Delta_{\text{neto}}(i) = U_{\text{sistema}}(\mathbf{x} + \mathbf{e}_i) - U_{\text{sistema}}(\mathbf{x})$$
y asigna la siguiente unidad al nodo con mayor $\Delta_{\text{neto}}(i)$.

$\Delta_{\text{neto}}(i)$ se calcula de forma incremental en $O(1 + \deg(i))$, porque sumar una unidad a $i$ solo cambia $u_i(x_i)$ y el factor de congestión de sus vecinos (fórmula en `docs/DOCUMENTACION_TEORICA.md`, §4.3). Si ningún nodo tiene $\Delta_{\text{neto}} > 0$, el algoritmo se detiene ($\sum x_i \le B$).

**Complejidad:** En cada paso $b = 1 \dots B$, evaluar los $N$ nodos toma tiempo $\sum_i O(1 + \deg(i)) = O(N + |E|)$. Complejidad total:
$$T(N, B, |E|) = O(B \cdot (N + |E|))$$

