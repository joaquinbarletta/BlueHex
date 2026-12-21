# PROGRESS

Registro del avance por fases. Si la sesión se corta, retomar desde acá.

## Fase 0 — Setup ✅

- `git init`, `.gitignore` (Python, `original/`, `agente.py`, `.env`, `.venv/`, `results/raw/`, bases SQLite locales).
- El archivo original estaba en `agente.py` (raíz), no en `original/hex_agent.py` como decía el prompt: se movió a `original/hex_agent.py` (ignorado por git).
- `pyproject.toml` con extras `api` y `dev` (Alembic agregado a `api` porque la Fase 6 pide migraciones). Entry point `bluehex = bluehex.cli:main`.
- Estructura `src/bluehex`, `api/`, `tests/`, `benchmarks/`, `results/`, `docs/`.
- Entorno: Python 3.11.2 en `.venv/`, instalado con `pip install -e ".[api,dev]"`.

## Fase 1 — Refactor sin cambios de comportamiento ✅

- Módulos: `board.py` (HEX_DIRS, BRIDGE_PATTERNS, `candidate_actions`, `save_bridge`, helpers), `union_find.py` (`UnionFind`, `apply_move`, `build_uf`, `winner`, `winning_move`), `heuristics.py` (`dijkstra`, `dijkstra_score`), `mcts.py` (`Node`, `MCTS`), `agent.py` (`BlueHexAgent`, `AgentConfig`, `MoveResult`).
- `random.Random(seed)` propio; `max_iterations` reemplaza al tiempo cuando está seteado.
- `BlueHexAgent.search()` devuelve `MoveResult` (acción, fila, columna, iteraciones, tiempo, visitas del mejor hijo, origen: win/block/bridge/mcts/fallback); `select_move()` devuelve la acción y guarda `last_result`.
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
- `BlueHexAgent.mcts_class` permite inyectar una variante de MCTS (se usa para el benchmark de UF reconstruido).

## Fase 3 — Tests ✅

- 355 tests, cobertura 98% de `src/bluehex` (objetivo ≥ 85%).
- `test_union_find.py`: victoria por los bordes correctos para cada jugador (incluida la cadena en anti-diagonal, que es adyacente en hex, y la diagonal principal, que no), sin victoria por los bordes equivocados, `copy()` independiente, compresión de caminos, y equivalencia **UF incremental vs. reconstruido** (misma partición de celdas y mismo ganador) en 20 secuencias aleatorias completas.
- `test_board.py`: 6 patrones de puente con forma verificada, `save_bridge` ante intrusión por cada lado y puente ya muerto, candidatos.
- `test_agent.py`: gana en 1 y bloquea en 1 (ambos colores), tácticas desactivables, jugada legal en 3×3–11×11 con ambos colores, todas las variantes (RAVE on/off × off/legacy/fixed), reproducibilidad con semilla, presupuesto de tiempo, fallback, propiedad "sin empates" (200 tableros llenos al azar tienen exactamente un ganador) y partidas aleatorias que terminan con un único ganador.
- `test_canonical.py` (Fase 2) y `test_equivalence.py` (Fase 1).

## Fase 4 — Baselines, arena y benchmarks ✅

- `baselines.py`: `RandomAgent`, `PureMCTSAgent` (UCB1 sin RAVE, sin tácticas, sin ordenamiento; mismo filtro de candidatos y rollouts con UF, para aislar esas tres piezas).
- `game.py`: `HexGame` (turnos, jugadas ilegales, detección de victoria incremental) y `play_game`.
- `arena.py`: `run_match` alterna las 4 combinaciones (color del agente A × quién empieza), paraleliza con `multiprocessing` (contexto `spawn`), IC de Wilson 95%. Semillas por partida → con presupuesto de iteraciones el resultado no depende de la cantidad de workers (testeado).
- `benchmarks/run_all.py`: ablación, escalado por tiempo y rendimiento UF; CSV + Markdown + PNG + `*_meta.json` (parámetros, comando, duración, máquina). `--quick` ≈ 30 s → `results/quick/` (ignorado por git).
- `benchmarks/uf_rebuild.py`: variante lenta (reconstruye el UF en cada estado) solo para el benchmark; un test verifica que elige exactamente las mismas jugadas que la versión incremental (comparación justa).
- Decisión: la ablación (acotada por iteraciones) se puede correr con la máquina cargada; escalado y rendimiento (miden tiempo) se corren sin otra carga y con `--time-workers` ≤ núcleos físicos.

## Fase 5 — CLI ✅

- `bluehex play --size 7 --time 2 --human-color red|blue [--first red|blue] [--seed N]`: tablero hex en ASCII con filas desplazadas, bordes marcados (`R|`…`|R`, `B` arriba/abajo), coordenadas `c4`, última jugada en minúscula, manejo de entradas inválidas, `q`/EOF/Ctrl-C para salir.
- `bluehex bench ...`: reenvía los argumentos a `benchmarks/run_all.py` (subproceso: evita problemas de `multiprocessing` con `spawn` al lanzar el script desde otro `__main__`).
- Red = `+1` (izquierda↔derecha), Blue = `-1` (arriba↔abajo).

## Pendiente

Ver "Estado final y pendientes" al final.

## Fase 6 — API REST ✅

- `api/`: `settings.py` (env: `DATABASE_URL`, `BLUEHEX_MAX_TIME_BUDGET`, `BLUEHEX_DEFAULT_TIME_BUDGET`, `BLUEHEX_MAX_ITERATIONS`, `BLUEHEX_EXECUTOR`, `BLUEHEX_RUN_MIGRATIONS`, `BLUEHEX_CORS_ORIGINS`; normaliza `postgres://` → `postgresql+psycopg://`), `models.py`, `db.py`, `schemas.py`, `service.py`, `main.py` (factory `create_app`).
- Endpoints: `GET /health`, `POST /v1/move`, `POST /v1/games` (201; si empieza el agente ya incluye su jugada), `POST /v1/games/{id}/moves`, `GET /v1/games/{id}`, `GET /` (página SVG), `/docs`.
- Códigos: 422 validación de esquema (tamaño 3–13, cuadrado, valores, `StrictInt` rechaza `0.5`/`true`, cantidades de piedras vs. turno, `time_budget` ∈ (0, 5]); 400 jugada fuera del tablero de *esa* partida; 404 partida inexistente; 409 partida terminada / celda ocupada / tablero con ganador / escritura concurrente.
- Persistencia: SQLAlchemy 2.0, tablas `games` y `moves`; el tablero **no se guarda**: se reconstruye repitiendo las jugadas (única fuente de verdad). `UNIQUE(game_id, ply)` → si dos requests juegan a la vez sobre la misma partida, la segunda falla con 409 en vez de corromper el estado. Alembic (`migrations/`, revisión `0001`), aplicado al iniciar (desactivable).
- MCTS fuera del event loop: `run_in_threadpool` por defecto; `BLUEHEX_EXECUTOR=process` usa un `ProcessPoolExecutor` (paraleliza de verdad, el GIL limita a los threads). Testeados ambos.
- Se agregó `first_player` (opcional) a `POST /v1/games`: el prompt no definía quién empieza.
- Bonus: `GET /` sirve `api/static/index.html` (SVG, JS vanilla), con `?game=<id>` para reanudar/compartir. Verificado con Edge headless contra `uvicorn` real.
- Tests: 32 de API con `TestClient` contra SQLite temporal migrado con Alembic, 50 iteraciones por jugada.

## Fase 7 — Docker, CI y deploy ✅ (deploy NO ejecutado)

- `Dockerfile` multi-stage (`python:3.11-slim`, venv copiado, usuario no root `app` uid 10001, `HEALTHCHECK`, `exec uvicorn` en `$PORT`, SQLite en `/app/data` si no hay `DATABASE_URL`). Imagen: 304 MB.
- `docker-compose.yml`: API + `postgres:16-alpine` con healthcheck y volumen. **Verificado**: `docker compose up --build` → `/health` OK, partida creada, fila en `games`, `alembic_version = 0001`, proceso corriendo como `app`.
- `alembic upgrade head` verificado dentro de la imagen (lo usa el Cloud Run job de migraciones).
- `.github/workflows/ci.yml`: `ruff check`, `ruff format --check`, pytest + cobertura (`--cov-fail-under=85`) en Python 3.11/3.12/3.13, tests de la API contra un servicio Postgres real (`TEST_DATABASE_URL`) y build + smoke test de la imagen. (No se pudo ejecutar el workflow: no hay remoto todavía.)
- `docs/DEPLOY.md`: Cloud Run + Artifact Registry + Neon o Cloud SQL, secreto en Secret Manager, migraciones como Cloud Run job, rollback y limpieza. **No se ejecutó nada en la nube.**
- `.env.example`, `.dockerignore`, `LICENSE` (MIT, titular genérico "The BlueHex authors": cambiarlo si querés tu nombre).

## Problemas durante las corridas de benchmarks

- **Batería:** la primera corrida completa de escalado (10:54–11:14) se hizo con la notebook a batería; a las 11:15 Windows la suspendió por batería crítica (Kernel-Power 42, "Sleep Reason: Battery") en medio del benchmark de rendimiento, que quedó colgado ~2 h y se descartó. Se re-corrieron escalado y rendimiento (13:30–14:00). **Corrección:** en una primera versión de esta nota escribí que la segunda corrida fue "con la máquina enchufada"; es falso (ver DEV_LOG #9): también fue a batería (Windows, plan *Balanced*). Las duraciones de ambas corridas de escalado son casi idénticas (39/169/317/642 s vs. 38/173/323/635 s) y el throughput de 5×5 (8.069 it/s) coincide con el de las pruebas rápidas de la mañana, así que no hay señales de throttling fuerte, pero **no está verificado** que los números absolutos de it/s sean los de la máquina enchufada. Las comparaciones relativas (mismo agente, mismas condiciones) son válidas. Pendiente sugerido: re-correr `--only scaling perf throughput` enchufado. La ablación está acotada por iteraciones: no depende de la CPU y dio idéntica en tres corridas.
- Desde ahora `run_all.py` registra la alimentación (`on_ac_power`) en `*_meta.json`.
- Lección: antes de medir tiempos, verificar alimentación/plan de energía y que nada más esté corriendo.

## Resultados de benchmarks (resumen; detalle en `results/` y README)

- Ablación 1.000 it/jugada, 7×7, 200 partidas: vs. sin RAVE 74,0% [67,5–79,6]; vs. MCTS puro 66,0% [59,2–72,2]; vs. sin tácticas 48,0%, vs. orden `legacy` 46,5%, vs. orden `off` 53,0% (los tres sin efecto medible); vs. random 100%; espejo 50,5%. Quien mueve primero gana el 85,5% en el espejo.
- Escalado vs. MCTS puro: 0,1 s 82,0% → 0,5 s 64,0% → 1 s 52,5% → 2 s 40,5% [33,9–47,4].
- Investigación: con 10.000 it fijas, vs. MCTS puro 39,0% (no es velocidad: el throughput del completo es 0,87× del puro); vs. sin RAVE 51,5% y vs. sin tácticas 49,0% (ninguno lo explica por separado). **Abierto.**
- UF incremental vs. reconstruido: 2,6× (5×5), 5,3× (7×7), 8,8× (9×9), 14,3× (11×11).
- Por qué el fix del ordenamiento no cambia la fuerza: la raíz expande todos sus candidatos en las primeras N iteraciones sea cual sea el orden.

## Fase 8 — README ✅

- README en inglés: qué es + captura real (`docs/screenshot.png`, Edge headless contra `uvicorn`), quickstart (instalación, CLI con transcripción real, Docker, `curl` con respuesta real), How it works (MCTS, fórmula RAVE, UF incremental, Dijkstra, puentes, canonicalización, diagrama Mermaid de `select_move`), Results (solo números de `results/`; verificado automáticamente que los 54 números de la sección aparecen en `results/*.md`), API reference, arquitectura y decisiones, sección de IA con `TODO(Joaco)`, licencia MIT.
- `results/README.md`: índice de archivos, comandos y advertencias (batería).
- No se generó GIF (solo captura estática).

## Estado final y pendientes

- Todas las fases completas. 442 tests (tras la ronda 2), cobertura 98% (`bluehex` + `api`), ruff limpio.
- **Requiere tu decisión / acción:**
  1. Push a GitHub (no hecho). El usuario de GitHub ya figura en el badge y el `git clone` del README (ronda 6). La historia ya fue reescrita sin el apellido en contenidos (ver DEV_LOG #10); autor/committer: `Joaco` + email noreply de GitHub, fijado en `.git/config` del repo.
  2. Deploy en Cloud Run (no hecho; comandos en `docs/DEPLOY.md`).
  3. Completar "Development & use of AI tools" del README (`TODO(Joaco)`).
  4. Opcional: re-correr `python benchmarks/run_all.py --only scaling perf throughput` **enchufado** para confirmar números absolutos de tiempo.
  5. Opcional: investigar por qué MCTS puro gana con presupuestos altos (round-robin entre variantes, tuning de `K` y `C`).
  6. `LICENSE` tiene titular genérico ("The BlueHex authors"): poné tu nombre si querés.
  7. Aviso de deprecación de Starlette (`httpx` → `httpx2` en `TestClient`): solo un warning en tests.

## Ronda 2 — experimentos pedidos antes de cerrar resultados ✅

Hecho (código, commit `b050f0c`):
- `AgentConfig.use_candidate_filtering` (`MCTS.candidates`: filtro o todas las celdas vacías). Con el filtro activado el comportamiento es idéntico (equivalencia con el original sigue pasando).
- `MoveResult.value`: win rate estimado del hijo elegido (solo jugadas MCTS).
- Regla de swap en `HexGame` (`swap_rule`, `can_swap`, `swap`): la piedra de apertura en (r, c) pasa a ser del que hace swap en (c, r) — la imagen espejo bajo `-board.T` —, los colores quedan con sus jugadores y vuelve a mover quien abrió. `BlueHexAgent.decide_swap` compara dos búsquedas (jugar normal vs. swap); `RandomAgent` decide al azar; agentes sin `decide_swap` nunca hacen swap.
- `run_all.py`: suites opt-in `filter`, `swap`, `cexplore`; columnas `size`, `swapped`, `swap_rule` en los CSV por partida.
- `benchmarks/analyze.py`: winrates por color × quién abre, chequeo de simetría de color, primer jugador *efectivo* con swap, distribución de largo de partida (`game_length.png`), dispersión entre semillas (`seeds.md`).
- Test determinista de simetría de color (`tests/test_colour_symmetry.py`): una partida y su espejo (colores y apertura invertidos, mismas semillas) son idénticas jugada por jugada (transpuestas). Prueba de mutación: si se rompe la canonicalización (trasponer sin negar), el test falla. → un sesgo de color por canonicalización es imposible por construcción.

Observado con los datos existentes (antes de las corridas nuevas):
- Mediana de largo de partida en 7×7 = 13 jugadas, el mínimo posible; ~94% de las partidas espejo terminan en ≤ 15. El defensor casi nunca desvía al atacante. Hipótesis consistente con la del autor: el filtro de candidatos impide bloquear a distancia.
- Espejo, 7×7: +1 gana 80/100 abriendo vs. −1 91/100 (p = 0,027); sobre todos los emparejamientos 83,0% vs. 83,1% (p = 0,96). El test determinista descarta un bug de canonicalización; se espera que sea ruido (las semillas suman 600 partidas espejo más).

Corridas (todas con alimentación de red, 14 workers, cola de 10:48 a 14:11, todas rc=0; 12.200 partidas analizadas). Semillas 1000/2000/3000 (no 1/2/3) para que ninguna partida comparta semillas de agente con la corrida de semilla 0.

Resultados y estado de cada hipótesis (detalle en README §Results y `results/`):
- **Filtro de candidatos a 10k (hipótesis: el filtro explica la derrota contra MCTS puro) → NO confirmada.** Completo sin filtro vs. puro 17,5% [12,9–23,4] (con filtro era 39,0%); puro con filtro vs. puro sin filtro 80,5% [74,5–85,4]. El filtro ayuda también con presupuesto alto; no hay trade-off que documentar. Progressive widening queda como trabajo futuro (no implementado). La observación previa ("el filtro impide bloquear a distancia") queda refutada como explicación.
- **Sesgo de color / canonicalización → descartado** por el test determinista de espejo. En el README se presenta así, sin p-valores. Con todos los datos: el color que abre gana 75,2% como +1 y 76,1% como −1 (todos los emparejamientos salvo random).
- **Semillas → estable.** 4 semillas: mismos veredictos en todas; SD entre semillas 1,3–2,7 pp, menor que la binomial esperada (3,2–3,5 pp). Agrupado (800 partidas): sin RAVE 70,5% [67,2–73,6], puro 67,6% [64,3–70,8]; espejo, sin tácticas, `legacy`, `off`: sin diferencia significativa.
- **Largo de partida:** 7×7 mediana 13–14 (mínimo 13); 9×9 mediana 19–21 (mínimo 17); con swap algo más largas.
- **Swap (7×7 y 9×9, 1k it):** no cambia significativamente ningún winrate del agente (intervalos superpuestos en todas las filas). El agente hace swap 86% (7×7) y 61% (9×9) en espejo; quien termina con la primera piedra gana 80,0% (7×7) y 64,5% (9×9): el swap traslada la ventaja, no la elimina (la apertura es siempre el centro por el filtro).
- **Barrido de C:** a 1k, con RAVE todos los C le ganan al puro (62,0–71,5%) y sin RAVE ninguno (C=1,4 significativamente peor); intervalos superpuestos dentro de cada columna. A 10k (exploratorio, 100 partidas) también superpuestos: no se elige "mejor C".
- **Bugs:** ninguno nuevo en esta ronda (nada para DEV_LOG). Anomalía no-bug: el primer emparejamiento de `filter_10k` tardó ~7× más (mismo agente, misma cantidad de iteraciones, 37.600 s vs 4.800 s): estado de la máquina; resultados por iteraciones, no afectados. Documentado en `results/README.md`.
- Tests: 442, cobertura 98% (tras la ronda 3: 449). **Sin push** hasta revisión.

## Ronda 3 — ¿núcleo de BlueHexAgent y PureMCTSAgent equivalente?

- `PureMCTSAgent` es una subclase de `BlueHexAgent` que solo fuerza `use_rave=False`, `use_tactics=False`, `dijkstra_ordering="off"`; ambos usan la misma clase `MCTS` (selección, expansión, rollout, backprop, nodos terminales, elección final y candidatos internos son el mismo código).
- Test determinista `tests/test_pure_core_equivalence.py` (7 casos): misma jugada, iteraciones, visitas y valor en 12 posiciones aleatorias × {5×5, 7×7} × {con, sin filtro}, y partidas completas idénticas. Pasa.
- Enfrentamiento a 10k, 200 partidas (`results/core_10k`, a batería, determinista por iteraciones): 47,5% [40,7–54,4], sin diferencia significativa.
- Conclusión: no hay bug en el núcleo heredado; nada para DEV_LOG. El 80,5% era puro con filtro vs. puro **sin** filtro, no contra el puro de referencia. La brecha de 39% a 10k viene de RAVE + tácticas + ordenamiento combinados; el ordenamiento solo no se midió a 10k.
- README: limitación "el filtro fuerza la apertura en el centro y eso anula la regla de swap".
- Tests: 449 passed, cobertura 98%, ruff limpio.

## Ronda 4 — diseño add-one a 10k

- Nuevos flags `AgentConfig.tactic_win_block` y `tactic_save_bridge` (ambos `True` por defecto: comportamiento sin cambios; orden original: ganar, bloquear, salvar puente). Suites opt-in `addone` y `tactics_split` (semillas propias: base 400.000 y 500.000).
- Resultados (7×7, 10.000 it, 200 partidas, vs. MCTS puro): + RAVE 46,5% [39,7–53,4] n.s.; + ordenamiento 56,5% [49,6–63,2] n.s.; + tácticas 39,5% [33,0–46,4] **peor**. Separación (corrida porque tácticas < 50%): + solo `save_bridge` 38,0% [31,6–44,9] **peor**; + solo ganar/bloquear en 1 49,0% [42,2–55,9] n.s.
- Hallazgo: `save_bridge` perjudica con presupuesto alto. Pero quitar todas las tácticas del agente completo dio 49,0% n.s., así que no explica por sí solo el 39% del completo vs. puro: explicación parcial. Mecanismo (respuesta forzada sin búsqueda) = hipótesis. Sin arreglos.
- La cola arrancó a batería por pedido del usuario; el primer emparejamiento (8.022 s) corrió casi todo a batería; `on_ac_power` del meta se lee al final (dice `true`). Resultados por iteraciones, no afectados.
- Tests: 451 passed, cobertura 98%, ruff limpio. Sin push.

## Ronda 5 — cierre

- DEV_LOG #11: `on_ac_power` se leía al final de la corrida. Corregido: `on_ac_power_start` / `on_ac_power_end` en `*_meta.json` y en el `.md`; test de humo verifica ambas claves.
- Última corrida (`results/nobridge_10k`, a batería por pedido del usuario, 100%; 666 s): agente completo con `tactic_save_bridge=False` vs. MCTS puro, 10k, 200 partidas: **41,0% [34,4–47,9]**. Sigue perdiendo igual que con la táctica (39,0%). `save_bridge` perjudica al puro, pero no explica la derrota del completo. La pregunta queda abierta (interacciones entre componentes); README actualizado.
- No hay más experimentos. Repo listo para push. **Sin push.**
- Verificación pre-push: clon limpio (sin `original/`): ruff limpio, 426 pasan + 25 salteados (equivalencia), cobertura 98,08% (CI exige 85%). Repo local: 451 pasan. `git grep -i barletta` sin coincidencias en ese momento (desde la ronda 6 aparece solo el usuario de GitHub en el README, por decisión del autor); todos los commits con `Joaco` + noreply.
- Pendiente del autor: hacer push, deploy (opcional, `docs/DEPLOY.md`), completar `TODO(Joaco)` del README, titular de `LICENSE` (opcional), borrar el bundle de backup de la historia vieja.

## Ronda 6 — renombre a BlueHex y código legacy

- Paquete → `bluehex` (`src/bluehex/`, `pyproject.toml`, imports, comando `bluehex`), clase principal → `BlueHexAgent`, título "BlueHex" en API, página web y README, variables `BLUEHEX_*`, Dockerfile, docker-compose, CI y docs. Captura `docs/screenshot.png` regenerada. El nombre viejo no aparece en ningún archivo (solo en el historial y en la etiqueta grabada en `results/core_10k`, ver `results/README.md`).
- `legacy/agent.py`: el original byte por byte, solo con la clase renombrada a `LegacyBlueHexAgent`. Los tests de equivalencia lo usan y ya no se saltean.
- README: el usuario de GitHub (`joaquinbarletta`) reemplaza el placeholder en el badge de CI y en el `git clone`.
- Rama renombrada `master` → `main`. **Sin push.**

## Ronda 7 — nombre del autor

- README: línea "by Joaquín Barletta" bajo el título. `LICENSE`: Copyright (c) 2026 Joaquín Barletta.
- Historia reescrita: autor y committer de los 21 commits = `Joaquín Barletta` + email noreply; fechas sin cambios; UTF-8 verificado. `user.name` local actualizado. Backup previo: bundle en el scratchpad de la sesión.
- Sin legajo ni otros datos personales en archivos ni en la historia (verificado con `git grep` sobre todos los commits).
- **Pendiente:** el texto de la sección "Development & use of AI tools" (reemplaza los `TODO(Joaco)`); no llegó con el pedido. Sin push.
