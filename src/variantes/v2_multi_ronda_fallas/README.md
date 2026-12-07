# Variante 2: Repetición en T Rondas con Nodos que Fallan entre Rondas
## Subproyecto 2 — Reparto de Presupuesto y Selección de Participantes

---

## 1. Descripción del Escenario Multi-Ronda

En el entrenamiento colaborativo real, el aprendizaje no ocurre en un solo instante, sino a lo largo de un horizonte temporal finito de $T$ rondas. Durante este proceso:
1. **Fallas Estocásticas:** En cada ronda $t \in \{1, \dots, T\}$, cada nodo $i \in V$ sufre desconexión o falla de comunicación de forma independiente con probabilidad $q$, la misma para todos (`failure_prob=q`, como pide la guía). Si no se pasa `failure_prob`, cada nodo usa su propia $q_i$ = `failure_probability`.
2. **Presupuesto Finito Acumulado:** Cada nodo tiene un presupuesto de ruido total $B_i^{\text{total}}$ para todo el proyecto. En cada ronda su asignación tiene como tope lo que le queda ($x_i^{(t)} \le B_i^{\text{total}} - \text{gastado}_i$), por lo que nunca lo supera. Si lo agota, queda inhabilitado para aportar en rondas futuras.

---

## 2. Deducción de la Función de Complejidad Temporal del Flujo

En cada una de las $T$ rondas se realizan tres etapas secuenciales:
1. **Filtrado de Disponibilidad:** Evaluar la condición de falla y el presupuesto restante para los $N$ nodos candidatos:
   $$T_1 = O(N)$$
2. **Selección Voraz Submodular:** De entre los nodos disponibles ($N_{\text{disp}} \le N$), seleccionar los $k$ más representativos maximizando la cobertura con Bitsets:
   $$T_2 = O(N \cdot k \cdot \tau) = O\left( N \cdot k \cdot \left\lceil \frac{m}{64} \right\rceil \right)$$
3. **Reparto Óptimo del Presupuesto de la Ronda:** Repartir el presupuesto $B_t$ de la ronda entre los $k$ nodos elegidos mediante Max-Heap:
   $$T_3 = O(k + g_t \log k) \subseteq O(N + g_t \log N)$$
   donde $g_t \le B_t + r_{t-1}$ son las unidades que efectivamente se gastan en la ronda (con $r_{t-1}$ el arrastre de la ronda anterior).

Sumando las tres fases a lo largo de las $T$ rondas (más $O(T)$ para calcular los $B_t$):
$$T_{\text{total}} = O(T) + \sum_{t=1}^T \left[ O(N) + O(N \cdot k \cdot \tau) + O(N + g_t \log N) \right]$$
Como el arrastre solo mueve presupuesto entre rondas, $\sum_{t=1}^T g_t \le B_{\text{total}}$, y la cota consolidada que pide la guía es:
$$T(T, N, k, B, \tau) = O\left( T \cdot (N \cdot k \cdot \tau + N) + B_{\text{total}} \log N \right) \subseteq O\left( T \cdot (N \cdot k \cdot \tau + N + B \log N) \right)$$

---

## 3. Políticas de Gasto de Presupuesto y Arrastre

| Política | Definición de $B_t$ | Ventajas | Riesgos |
|----------|---------------------|----------|---------|
| **Uniforme** | $B_t = \lfloor B / T \rfloor$ | Gasto predecible y balanceado en todo el horizonte. | Si un nodo clave falla en rondas intermedias, se desaprovechan sus datos iniciales. |
| **Concentrada al inicio** (`front_loaded`) | $B_t = \lfloor B (T - t + 1) / (T(T+1)/2) \rfloor$, proporcional a $T - t + 1$ | Gasta más mientras los nodos aún no han fallado ni agotado su presupuesto. | Menor presupuesto disponible para refinamiento en rondas tardías. |

**Arrastre:** lo no gastado en una ronda pasa a la siguiente ($D_t = B_t + r_{t-1}$, $r_t = D_t - g_t$). Una ronda deja presupuesto sin gastar si no hay nodos disponibles o si los topes de los seleccionados no alcanzan. El residuo del redondeo hacia abajo, $B - \sum_t B_t$, no se programa y se reporta en `unscheduled_budget`; el arrastre que queda tras la ronda $T$, en `unspent_budget`.

**Resultado:** en `run_all.py` ($N = 50$, $T = 12$, $k = 8$, $B = 624$, $q = 0.1$) la política uniforme rinde más ($4256.58$ frente a $4091.31$), con el mismo gasto total. La utilidad óptima del reparto $V_A(b)$ es cóncava en el presupuesto $b$, y por la desigualdad de Jensen repartir el presupuesto de forma balanceada entre rondas iguales maximiza $\sum_t V_A(B_t)$. El beneficio de concentrar al inicio solo aparecería si el modelo diera más peso a las primeras rondas, lo cual no se modela (ver `docs/DOCUMENTACION_TEORICA.md`, §4.2).

Caso de control con traza: `python scripts/run_variante.py data/casos/variantes/v2_control.json`.

---

## 4. Modo de Uso

```python
from src.core.data_generator import SyntheticInstanceGenerator
from src.variantes.v2_multi_ronda_fallas.multi_round_sim import MultiRoundSimulator

nodes = SyntheticInstanceGenerator.generate_nodes(num_nodes=60, default_noise_budget=200, seed=42)
# B = 600 es múltiplo de T = 15 y de T(T+1)/2 = 120

# Simular con Política Uniforme
res_uniform = MultiRoundSimulator.run_simulation(
    nodes=nodes,
    total_rounds=15,
    k=10,
    total_budget=600,
    failure_prob=0.1,
    policy="uniform",
    seed=101
)

# Simular con la política concentrada al inicio (B_t proporcional a T - t + 1)
res_front = MultiRoundSimulator.run_simulation(
    nodes=nodes,
    total_rounds=15,
    k=10,
    total_budget=600,
    failure_prob=0.1,
    policy="front_loaded",
    seed=101
)

print(f"Utilidad Final Uniforme: {res_uniform.cumulative_utility_per_round[-1]:.2f}")
print(f"Utilidad Final Concentrada: {res_front.cumulative_utility_per_round[-1]:.2f}")
print(f"No gastado al final: {res_front.unspent_budget}, no programado: {res_front.unscheduled_budget}")
```

