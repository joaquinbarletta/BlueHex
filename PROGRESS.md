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

## Pendiente

Fases 2–8.
