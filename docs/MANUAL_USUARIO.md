# Manual de Usuario
## Proyecto Semestral 2026-B — Análisis y Diseño de Algoritmos
### Subproyecto 2: Reparto de Presupuesto y Selección de Participantes (Proyecto Red)

Este manual explica cómo **ejecutar un caso concreto** (por ejemplo, el caso G2) a partir de un archivo JSON: qué formato se acepta, qué salida se produce y dónde queda, qué errores se detectan y cuáles son los límites de la solución entregada. La implementación interna se describe en [`MANUAL_TECNICO.md`](MANUAL_TECNICO.md).

> **Formato definido por el equipo.** El esquema de la sección 3 lo define el equipo, y el caso `entrada_G2` de 15 nodos está escrito en ese formato. Si se necesitara leer otro formato, solo se adapta `src/core/lector_caso.py`; el resto del flujo y la salida no cambian.

---

## 1. Requisitos

| Uso | Requisito |
|---|---|
| Ejecutar un caso (`scripts/run_caso.py`) | Python 3.10 o superior. **Solo biblioteca estándar**: no hay que instalar nada. |
| Experimentos y gráficas (`scripts/run_all.py`) | Además `numpy` y `matplotlib`: `pip install -r requirements.txt` |

Todos los comandos se ejecutan desde la carpeta raíz del proyecto.

---

## 2. Ejecución rápida

```bash
python scripts/run_caso.py data/casos/ejemplo_15_nodos.json
```

Salida en consola:

```
Caso 'ejemplo_15_nodos': N = 15, k = 5, B = 20
  Selección A = [2, 5, 12, 6, 7], f(A) = 25
  Reparto x = {2: 1, 5: 4, 6: 3, 7: 9, 12: 3}, U = 101.617900
  Tiempo total (mediana de 5): 0.0298 ms
  Restricciones: TODAS SE CUMPLEN
  Salida: ...\results\ejemplo_15_nodos\salida.json
  Traza:  ...\results\ejemplo_15_nodos\traza.txt
```

> `data/casos/ejemplo_15_nodos.json` es un **ejemplo sintético del equipo** para probar el flujo. **No es el caso G2.** El tiempo varía según el equipo.

### Ejecutar el caso G2 (`entrada_G2`)

El caso G2 está en `data/casos/entrada_G2.json` y lo construyó el equipo (Grupo 2):

| Parámetro | Valor |
|---|---|
| Nodos | $N = 15$ |
| Universo | $m = 30$ características de datos |
| Coberturas | Nodos 0–9: bloques consecutivos que se solapan. Nodos 10–14: características transversales |
| Cupo | $k = 5$ |
| Presupuesto | $B = 30$ |
| Topes | Nodo 3: 4 · nodo 7: 3 · nodo 12: 5 |

1. Ejecutar:
   ```bash
   python scripts/run_caso.py data/casos/entrada_G2.json
   ```
2. Revisar `results/entrada_G2/salida.json` y `results/entrada_G2/traza.txt`.

Salida en consola (el tiempo varía según el equipo):

```
Caso 'entrada_G2': N = 15, k = 5, B = 30
  Selección A = [0, 3, 5, 8, 6], f(A) = 28
  Reparto x = {0: 5, 3: 4, 5: 12, 6: 3, 8: 6}, U = 124.741211
  Restricciones: TODAS SE CUMPLEN
```

En la traza se ve que el nodo 3 llega a su tope (4 unidades) y sale del heap. Para cualquier otro caso, el archivo se coloca en `data/casos/` y la salida queda en `results/<caso>/`, donde `<caso>` es el valor del campo `"caso"` del JSON.

### Opciones

| Opción | Efecto | Valor por defecto |
|---|---|---|
| `--salida CARPETA` | Escribe `salida.json` y `traza.txt` en `CARPETA` | `results/<caso>/` |
| `--repeticiones R` | Número de repeticiones para medir el tiempo (se reporta la mediana) | `5` |

---

## 3. Formato de entrada (JSON)

```json
{
  "caso": "ejemplo_15_nodos",
  "descripcion": "Texto libre opcional",
  "k": 5,
  "B": 20,
  "universo": 30,
  "nodos": [
    {
      "id": 0,
      "cobertura": [10, 16, 20],
      "utilidad": { "tipo": "log", "alpha": 18.32, "beta": 0.71 },
      "tope": 6
    }
  ]
}
```

| Campo | Tipo | Obligatorio | Significado | Regla |
|---|---|:---:|---|---|
| `caso` | texto | Sí | Nombre del caso; se usa para la carpeta de salida | No vacío |
| `descripcion` | texto | No | Descripción libre | — |
| `k` | entero | Sí | Cupo de nodos a seleccionar (Parte 2) | $1 \le k \le N$ |
| `B` | entero | Sí | Presupuesto total en unidades discretas (Parte 1) | $B \ge 0$ |
| `universo` | entero | No | Tamaño $m$ del universo $U = \{0, \dots, m-1\}$ | $m > 0$; si falta, se toma (mayor elemento + 1) |
| `nodos` | lista | Sí | Los $N$ nodos candidatos | No vacía |
| `nodos[].id` | entero | Sí | Identificador del nodo | $\ge 0$ y único |
| `nodos[].cobertura` | lista de enteros | Sí | Conjunto $S_i \subseteq U$ que cubre el nodo | Enteros $\ge 0$ y $< m$ |
| `nodos[].utilidad.tipo` | texto | Sí | Forma de $u_i$ | `"log"`: $\alpha \ln(1 + \beta x)$ · `"sqrt"`: $\alpha(\sqrt{1 + \beta x} - 1)$ |
| `nodos[].utilidad.alpha` | número | Sí | Escala $\alpha$ | $> 0$ |
| `nodos[].utilidad.beta` | número | Sí | Curvatura $\beta$ | $> 0$ |
| `nodos[].tope` | entero | No | Máximo de unidades $c_i$ que puede recibir el nodo | $\ge 0$ |

Con $\alpha, \beta > 0$ las dos formas de utilidad son **crecientes y cóncavas**, que es la hipótesis de la Parte 1. La utilidad conjunta de la Parte 2 es la cobertura $f(A) = |\bigcup_{i \in A} S_i|$.

---

## 4. Salida

### 4.1 Archivos

| Archivo | Para qué |
|---|---|
| `results/<caso>/salida.json` | Resultado completo en formato estructurado (para revisar o procesar) |
| `results/<caso>/traza.txt` | Mismo contenido en texto legible, paso a paso |

Cada ejecución **sobrescribe** los archivos de la misma carpeta.

### 4.2 Campos de `salida.json`

| Campo | Contenido |
|---|---|
| `caso`, `descripcion`, `archivo_entrada`, `fecha_ejecucion` | Identificación de la ejecución y del archivo procesado |
| `parametros` | `N`, `k`, `B`, `m_universo`, `topes_declarados` |
| `seleccion.nodos_seleccionados` | $A$, en el orden en que se eligieron |
| `seleccion.utilidad_conjunta_fA` | $f(A)$ |
| `seleccion.ganancias_marginales_elegidas` | Ganancia del nodo elegido en cada paso |
| `seleccion.pasos[]` | Por paso: `paso`, `f_antes`, `ganancias_candidatos` (ganancia de **cada** candidato), `nodo_elegido`, `ganancia_elegida`, `f_despues`, `seleccion_acumulada` |
| `reparto.asignaciones` | $x_i$ por nodo seleccionado |
| `reparto.presupuesto_usado` | $\sum x_i$ |
| `reparto.utilidad_total` | $U = \sum u_i(x_i)$ |
| `reparto.pasos[]` | Por unidad: `unidad`, `ganancias_disponibles` ($\Delta u_i(x_i)$ de cada nodo con capacidad), `nodo_elegido`, `ganancia_elegida`, `nueva_prioridad_nodo` (`null` si el nodo llegó a su tope), `asignaciones_despues`, `utilidad_acumulada` |
| `conteo_operaciones` | Evaluaciones de $f$ y operaciones de heap, **medidas y teóricas**, con su fórmula |
| `tiempos_ms` | `repeticiones`; mediana de `seleccion`, `reparto` y `total`; y todas las mediciones individuales |
| `verificacion.todas_cumplen` | `true` si se cumplen todas las restricciones |
| `verificacion.comprobaciones[]` | Por restricción: `nombre`, `descripcion`, `observado`, `esperado`, `cumple` |

### 4.3 Restricciones verificadas

$A \subseteq V$; sin repetidos; $|A| \le k$; $f(A)$ recalculada; $x_i \in \mathbb{N}_0$; $\sum x_i \le B$; solo reciben presupuesto los nodos de $A$; $x_i \le c_i$ si hay topes; utilidad recalculada. El detalle está en el Manual Técnico, sección 7.

### 4.4 Código de salida del programa

| Código | Significado |
|:---:|---|
| `0` | Ejecución correcta y todas las restricciones se cumplen |
| `1` | Ejecución completa pero alguna restricción **no** se cumple (ver `verificacion` en la salida) |
| `2` | El caso no se pudo procesar (archivo inexistente, JSON inválido o datos fuera de las reglas) |

---

## 5. Errores detectados

Ante un error de entrada **no se genera salida**; se imprime `ERROR EN EL CASO: <mensaje>` y el programa termina con código 2.

| Situación | Mensaje (resumen) |
|---|---|
| El archivo no existe | `No existe el archivo de caso: ...` |
| JSON mal formado | `El archivo no es un JSON válido (línea L, columna C): ...` |
| La raíz no es un objeto | `La raíz del JSON debe ser un objeto { ... }.` |
| Falta `caso`, `k`, `B` o `nodos` | `Falta el campo obligatorio '...'.` |
| `nodos` vacío o no es lista | `'nodos' debe ser una lista no vacía.` |
| `k` fuera de rango o no entero | `'k' debe ser un entero con 1 <= k <= N = ...` |
| `B` negativo o no entero | `'B' debe ser un entero >= 0 (unidades discretas) ...` |
| `universo` no positivo | `'universo' debe ser un entero > 0 ...` |
| Nodo sin `id`, `cobertura` o `utilidad` | `nodos[i]: falta el campo obligatorio '...'.` |
| `id` negativo o repetido | `nodos[i]: el id X está repetido.` |
| Cobertura con valores no enteros, negativos o fuera del universo | `nodos[i]: 'cobertura' ...` |
| Tipo de utilidad no soportado | `nodos[i]: tipo de utilidad '...' no soportado; use uno de ('log', 'sqrt').` |
| `alpha` o `beta` $\le 0$ | `nodos[i]: 'alpha' y 'beta' deben ser números > 0 ...` |
| `tope` negativo o no entero | `nodos[i]: 'tope' debe ser un entero >= 0 ...` |
| `--repeticiones` menor que 1 | `ERROR: --repeticiones debe ser >= 1` |

---

## 6. Límites de la solución entregada

| Aspecto | Límite |
|---|---|
| **Utilidad individual** | Solo las formas `log` y `sqrt` con parámetros $\alpha, \beta$. No se aceptan tablas de valores ni otras fórmulas. |
| **Utilidad conjunta** | Solo cobertura $f(A) = \|\bigcup S_i\|$. Otras funciones submodulares no están implementadas en el flujo de casos. |
| **Presupuesto** | Unidades **enteras**. Un presupuesto continuo debe discretizarse antes. |
| **Calidad de la selección** | El voraz garantiza $f(A) \ge (1 - 1/e) \cdot f(A^*) \approx 0.632 \cdot f(A^*)$, **no** el óptimo. El reparto sí es óptimo **para la selección obtenida**. |
| **Empates** | Si dos nodos tienen la misma ganancia, la selección elige el primero en el orden del archivo y el reparto el de menor `id`. Otra solución con el mismo valor también sería válida. |
| **Topes** | Si $\sum_i c_i < B$, el reparto termina con $\sum x_i < B$ (no puede gastar más sin violar los topes). |
| **Tamaño de la traza** | El algoritmo es rápido, pero la traza registra todos los candidatos en cada paso y crece como $O(N \cdot k + B \cdot k)$. Medido: con $N = 200$, $k = 20$, $B = 1000$ la salida ocupa ≈ 1.6 MB; con $N = 1000$, $k = 100$, $B = 10\,000$ el algoritmo tarda ≈ 28 ms pero `salida.json` ocupa ≈ 64 MB y `traza.txt` ≈ 24 MB. El flujo de casos está pensado para instancias del tamaño del caso G2; para medir escalabilidad se usa `scripts/run_all.py`. |
| **Tiempos** | Son de la máquina donde se ejecuta, se miden sin traza y se reporta la mediana de `R` repeticiones; para casos pequeños (~15 nodos) son del orden de centésimas de milisegundo y varían entre ejecuciones. |
| **Alcance** | `run_caso.py` ejecuta la solución base (Parte 2 seguida de Parte 1) para **una ronda**. Los casos de control de las variantes se ejecutan con `scripts/run_variante.py` (§8) y sus mediciones con `scripts/run_all.py`. |

---

## 7. Experimentos de escalabilidad (instancias sintéticas)

```bash
pip install -r requirements.txt
python scripts/run_all.py
```

Ejecuta las verificaciones de optimalidad y de la cota, los benchmarks en 6 tamaños crecientes, las tres variantes, y guarda las gráficas en `results/figures/`. Estas instancias son **sintéticas**, generadas con semilla fija; no corresponden al caso G2.

---

## 8. Casos de control de las variantes (segunda entrega)

```bash
python scripts/run_variante.py data/casos/variantes/v1_control.json --repeticiones 7
python scripts/run_variante.py data/casos/variantes/v2_control.json --repeticiones 7
python scripts/run_variante.py data/casos/variantes/v3_aditivo_control.json --repeticiones 7
python scripts/run_variante.py data/casos/variantes/v3_competencia_control.json --repeticiones 7
```

Cada comando escribe `results/<caso>/salida.json` y `results/<caso>/traza.txt`, imprime cuántas comprobaciones se cumplen y termina con código 0 si todas se cumplen, 1 si alguna falla y 2 si el archivo es inválido (con un mensaje que indica el campo). Las opciones `--salida DIR` y `--repeticiones R` funcionan igual que en `run_caso.py`. El formato de estos archivos está en el Manual Técnico, §10.2. Los resultados esperados y su explicación están en `docs/INFORME_SEGUNDA_ENTREGA.md`.

Datos de prueba de la profesora (G2), en su formato original:

```bash
python scripts/run_variante.py data/casos/docente/g2/variante_1.json
python scripts/run_variante.py data/casos/docente/g2/variante_2.json
python scripts/run_variante.py data/casos/docente/g2/variante_3.json
```

En estos archivos las fallas de la V2 vienen fijadas por ronda (no se sortean), la $h$ del aditivo es una tabla y cada nodo de la V3 tiene un tope `presupuesto_total_nodo`. La salida usa los ids del archivo (`N01`, ...). El de la variante 3 genera dos carpetas: `results/docente_variante_3_aditivo/` y `results/docente_variante_3_competencia/`. Cómo se lee cada campo: Manual Técnico, §10.6.

Límites: los casos de control calculan también el óptimo exacto por enumeración ($2^N$ en la V1; todas las asignaciones con $\sum x_i \le B$ en la V3) cuando hay a lo más 100 000 candidatas; en el aditivo, si hay más, la referencia exacta es la programación dinámica. Están pensados para instancias pequeñas como las entregadas. Para medir tiempos en tamaños grandes se usa `scripts/run_all.py`.
