# Proyecto Semestral 2026-B: Análisis y Diseño de Algoritmos (ADA)
## Subproyecto 2 — Reparto de Presupuesto y Selección de Participantes (Proyecto Red)

Este repositorio contiene la inicialización completa, formalización matemática, código estructurado en capas por objetos, demostraciones teóricas, análisis de complejidad asintótica, implementación de variantes obligatorias, gráficos vectoriales XML y guion para video explicativo (KLM) correspondientes al **Subproyecto 2**.

---

## 1. Estructura del Repositorio

```
ADA/
├── data/
│   └── casos/                       # Casos de entrada en JSON
│       ├── entrada_G2.json          # Caso G2 de 15 nodos (k = 5, B = 30, con topes)
│       └── ejemplo_15_nodos.json    # Ejemplo sintético adicional para probar el flujo
├── docs/
│   ├── MANUAL_TECNICO.md            # Manual técnico: arquitectura, módulos, flujo, trazas, verificación y pruebas
│   ├── MANUAL_USUARIO.md            # Manual de usuario: formato JSON, salida, errores y límites
│   ├── DESGLOSE_ENTREGABLES.md      # Desglose exhaustivo de qué entregar, rúbrica (Tabla 5.2) y cronograma
│   ├── DOCUMENTACION_TEORICA.md     # Base teórica completa: definiciones, deducciones T(n), demostraciones formales
│   ├── arquitectura_problema.xml    # Gráfico y diagrama de flujo en XML estándar (abrible en draw.io)
│   └── guion_video_klm.md           # Guion y prompts escena por escena preparados para producción en KLM
├── src/
│   ├── core/                        # Capa de dominio y generación de datos sintéticos
│   │   ├── models.py                # Clases: FederatedNode, ConcaveUtilityFunction, NetworkGraph, RoundState
│   │   ├── data_generator.py        # Generador determinista con semillas de instancias sintéticas reproducibles
│   │   ├── lector_caso.py           # Lectura y validación del caso JSON
│   │   └── verificacion.py          # Verificación de restricciones sobre una ejecución
│   ├── parte1_reparto/              # Capa Parte 1: Reparto óptimo exacto
│   │   ├── greedy_budget.py         # Voraz con Max-Heap O(N + B log N)
│   │   └── brute_force_budget.py    # Verificación exacta por Programación Dinámica
│   ├── parte2_seleccion/            # Capa Parte 2: Selección submodular de participantes
│   │   ├── submodular_greedy.py     # Voraz submodular con aceleración bitset O(N * k * tau)
│   │   └── brute_force_selection.py # Fuerza bruta combinatorial C(N, k) para verificar cota (1 - 1/e)
│   ├── variantes/                   # Carpetas independientes por variante obligatoria
│   │   ├── v1_costos_distintos/     # Khuller et al. (1999) con costos heterogéneos y presupuesto L
│   │   │   ├── khuller_greedy.py
│   │   │   └── README.md
│   │   ├── v2_multi_ronda_fallas/   # T rondas con fallas independientes (probabilidad q)
│   │   │   ├── multi_round_sim.py
│   │   │   └── README.md
│   │   └── v3_nodos_relacionados/   # Red de nodos con efectos aditivos vs competitivos
│   │       ├── network_effects.py
│   │       └── README.md
│   └── experiments/                 # Benchmarking y visualización científica
│       ├── benchmark_runner.py      # Medición de tiempos reales en >= 5 tamaños crecientes
│       └── plot_generator.py        # Generación de curvas empíricas vs curvas teóricas T(n)
├── results/
│   ├── <caso>/                      # Salida de run_caso.py: salida.json y traza.txt
│   └── figures/                     # Gráficas generadas automáticamente en alta resolución
│       ├── part1_time_vs_theory.png
│       ├── part2_time_vs_theory.png
│       ├── submodular_ratio_validation.png
│       ├── variant2_multi_round_policies.png
│       └── variant3_counterexample.png
├── scripts/
│   ├── run_caso.py                  # Ejecuta UN caso JSON (p. ej. entrada_G2) con traza y verificación
│   └── run_all.py                   # Experimentos sintéticos: validaciones, benchmarks, variantes y gráficas
├── requirements.txt                 # Dependencias de las gráficas (numpy, matplotlib)
└── README.md                        # Esta guía
```

---

## 2. Requisitos y Ejecución Rápida

### Requisitos Previos
- Python 3.10+.
- `scripts/run_caso.py` usa **solo la biblioteca estándar** (no requiere instalar nada).
- `scripts/run_all.py` requiere además `numpy` y `matplotlib` para las gráficas.

### Instalación de Dependencias (solo para `run_all.py`)
```bash
pip install -r requirements.txt
```

### Ejecutar el Caso G2 (`entrada_G2`, 15 nodos)
```bash
python scripts/run_caso.py data/casos/entrada_G2.json
```
El programa selecciona los nodos (Parte 2), reparte el presupuesto entre ellos (Parte 1), mide el tiempo, verifica las restricciones y escribe:
- `results/entrada_G2/salida.json`: resultado, traza por paso, conteo de operaciones, tiempos y verificación.
- `results/entrada_G2/traza.txt`: la misma información en texto legible.

Cualquier otro caso se ejecuta igual (`python scripts/run_caso.py data/casos/<archivo>.json`) y su salida queda en `results/<caso>/`. Hay también un ejemplo sintético adicional:
```bash
python scripts/run_caso.py data/casos/ejemplo_15_nodos.json
```
El formato de entrada, los campos de salida, los errores y los límites están en el [Manual de Usuario](docs/MANUAL_USUARIO.md); la implementación y el flujo interno, en el [Manual Técnico](docs/MANUAL_TECNICO.md).

### Ejecutar Suite Completa de Experimentos Sintéticos (Validación, Benchmarks y Gráficas)
Para ejecutar la verificación de optimalidad, la prueba de la cota $(1 - 1/e)$, los benchmarks de tiempo en 6 tamaños de entrada, las 3 variantes y generar las gráficas:
```bash
python scripts/run_all.py
```

---

## 3. Resumen de Entregables Generados

1. **Desglose de Entregables (`docs/DESGLOSE_ENTREGABLES.md`):**
   - Análisis pormenorizado de las exigencias del enunciado.
   - Ponderación de calificaciones (Tabla 5.2): Formalización 10%, Reducción NP 10%, Deducción $T(n)$ 10%, Algoritmo aproximado 15%, Validación experimental 10%, Sustentación 45%.
   - Cronograma de 13 semanas y lista de chequeo (checklist).

2. **Base de la Documentación Teórica (`docs/DOCUMENTACION_TEORICA.md`):**
   - Definición formal del tamaño de entrada $n$.
   - Deducción analítica de $T(N, B) = O(N + B \log N)$ y justificación de pseudo-polinomialidad frente al caso continuo (*water-filling*).
   - Demostración de optimalidad por argumento de intercambio (*exchange argument*) para la Parte 1.
   - Demostración formal de reducción polinomial desde *Maximum Coverage* para probar la NP-dureza de la Parte 2.
   - Demostración matemática paso a paso de la cota $(1 - 1/e) \approx 63.2\%$ de Nemhauser et al. (1978).
   - Análisis y deducción de complejidades para las 3 variantes obligatorias.

3. **Gráfico Arquitectural en XML (`docs/arquitectura_problema.xml`):**
   - Archivo XML estándar de diagramación para draw.io / diagrams.net.
   - Representa el macro-nivel (Selección submodular), el micro-nivel (Reparto voraz cóncavo), las estructuras de datos (*Bitsets* y *Max-Heap*), las 3 variantes y el pipeline experimental.

4. **Guion Audiovisual para KLM (`docs/guion_video_klm.md`):**
   - Guion técnico escena por escena con tiempos estimados, prompts visuales para generación por IA, locución en español formal, fórmulas KaTeX superpuestas y demostración en código.

5. **Código Fuente Modular y en Capas (`src/`):**
   - Arquitectura limpia con POO, tipado estático y docstrings explicativos.
   - Módulos independientes para cada parte y cada variante con su respectivo `README.md`.

6. **Manual Técnico (`docs/MANUAL_TECNICO.md`):**
   - Arquitectura por capas, responsabilidad de cada módulo y flujo integrado Parte 2 → Parte 1.
   - Estructuras de datos, trazas, verificación de restricciones y lista de pruebas realizadas.

7. **Manual de Usuario (`docs/MANUAL_USUARIO.md`):**
   - Pasos para ejecutar el caso G2 u otro JSON externo y ubicación de su salida y traza.
   - Esquema de entrada, campos de salida, códigos de salida, errores detectados y límites de la solución.

