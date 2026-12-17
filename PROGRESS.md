# PROGRESS

Registro del avance por fases. Si la sesión se corta, retomar desde acá.

## Fase 0 — Setup ✅

- `git init`, `.gitignore` (Python, `original/`, `agente.py`, `.env`, `.venv/`, `results/raw/`, bases SQLite locales).
- El archivo original estaba en `agente.py` (raíz), no en `original/hex_agent.py` como decía el prompt: se movió a `original/hex_agent.py` (ignorado por git).
- `pyproject.toml` con extras `api` y `dev` (Alembic agregado a `api` porque la Fase 6 pide migraciones). Entry point `hexai = hexai.cli:main`.
- Estructura `src/hexai`, `api/`, `tests/`, `benchmarks/`, `results/`, `docs/`.
- Entorno: Python 3.11.2 en `.venv/`, instalado con `pip install -e ".[api,dev]"`.

## Fase 1 — Refactor sin cambios de comportamiento ✅

- Módulos: `board.py` (HEX_DIRS, BRIDGE_PATTERNS, `candidate_actions`, `save_bridge`, helpers), `union_find.py` (`UnionFind`, `apply_move`, `build_uf`, `winner`, `winning_move`), `heuristics.py` (`dijkstra`, `dijkstra_score`), `mcts.py` (`Node`, `MCTS`), `agent.py` (`HexAgent`, `AgentConfig`, `MoveResult`).
- `random.Random(seed)` propio; `max_iterations` reemplaza al tiempo cuando está seteado.
- `HexAgent.search()` devuelve `MoveResult` (acción, fila, columna, iteraciones, tiempo, visitas del mejor hijo, origen: win/block/bridge/mcts/fallback); `select_move()` devuelve la acción y guarda `last_result`.
- Se eliminó la identificación personal del original (nombre de la clase / `__str__`).
- `dijkstra_score` trabaja sobre una copia.
- Representación interna: `list[list[int]]` (indexar numpy celda por celda es mucho más lento); `to_board()` acepta numpy o listas.
- **Test de equivalencia** (`tests/test_equivalence.py`): 24 posiciones (5×5 a 11×11), 300 iteraciones. El original se hace determinista sembrando `random` global y reemplazando su `time` por un reloj falso que permite exactamente N iteraciones. Coinciden las 24 jugadas. Chequeo de sensibilidad: con otra semilla difieren 14/24, y 22/24 posiciones pasan por MCTS (no solo tácticas).
- Decisión: los nodos virtuales del UF se llaman `START`/`END` (en el original `TOP`/`BOTTOM`, confuso para el jugador `+1`, que conecta izquierda-derecha).

## Fase 2 — Fixes ✅

1. **Ordenamiento Dijkstra:** `AgentConfig.dijkstra_ordering: "off" | "legacy" | "fixed"` (default `"fixed"`). En `fixed`, la raíz hace `pop()` del mejor candidato (lista ordenada ascendente); el resto de los nodos sigue con expansión aleatoria. Reemplaza al booleano `use_dijkstra_ordering` de la Fase 1 (`off` = desactivado). El test de equivalencia ahora usa `legacy`.
   - **Observación (para medir en Fase 4):** la selección se detiene en la raíz mientras tenga candidatos sin expandir, así que las primeras N iteraciones (N = cantidad de candidatos) expanden *todos* los hijos de la raíz, en cualquier modo. El orden solo cambia en qué iteración se crea cada hijo, no si se crea. Es esperable que el fix tenga un efecto chico salvo con presupuestos menores a N. No se cambió el algoritmo más allá de lo pedido; una alternativa con efecto real (prior heurístico / progressive bias) queda como decisión pendiente.
2. **Ambos colores por canonicalización:** si el agente juega como `-1`, busca sobre `-board.T` como `+1` y mapea la acción con `(r, c) → (c, r)`. Tests: `HEX_DIRS` cerrado bajo trasposición, adyacencia preservada, ganador intercambiado, involución, y `select_move(b, -1) == T(select_move(canon(b), +1))`.
3. **Validaciones:** jugador ∈ {1, -1}, tablero no vacío y cuadrado, valores en {-1, 0, 1} (se valida *antes* de convertir a `int`, para no aceptar `0.5` como `0`), sin ganador y con al menos una celda vacía. También se valida `AgentConfig`.
- `HexAgent.mcts_class` permite inyectar una variante de MCTS (se usa para el benchmark de UF reconstruido).

## Fase 3 — Tests ✅

- 355 tests, cobertura 98% de `src/hexai` (objetivo ≥ 85%).
- `test_union_find.py`: victoria por los bordes correctos para cada jugador (incluida la cadena en anti-diagonal, que es adyacente en hex, y la diagonal principal, que no), sin victoria por los bordes equivocados, `copy()` independiente, compresión de caminos, y equivalencia **UF incremental vs. reconstruido** (misma partición de celdas y mismo ganador) en 20 secuencias aleatorias completas.
- `test_board.py`: 6 patrones de puente con forma verificada, `save_bridge` ante intrusión por cada lado y puente ya muerto, candidatos.
- `test_agent.py`: gana en 1 y bloquea en 1 (ambos colores), tácticas desactivables, jugada legal en 3×3–11×11 con ambos colores, todas las variantes (RAVE on/off × off/legacy/fixed), reproducibilidad con semilla, presupuesto de tiempo, fallback, propiedad "sin empates" (200 tableros llenos al azar tienen exactamente un ganador) y partidas aleatorias que terminan con un único ganador.
- `test_canonical.py` (Fase 2) y `test_equivalence.py` (Fase 1).

## Pendiente

Fases 4–8.
