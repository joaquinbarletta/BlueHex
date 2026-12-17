# DEV_LOG — errores propios detectados durante el desarrollo

Registro honesto de errores en código generado por Claude Code: qué pasó, cómo se detectó y cómo se corrigió.

| # | Fase | Qué pasó | Cómo se detectó | Corrección |
|---|------|----------|-----------------|------------|
| 1 | 1 | Los tests importaban helpers con `from .conftest import ...` pero `tests/` no era un paquete: `ImportError` al recolectar. | `pytest` falló en la recolección. | Se agregó `tests/__init__.py`. |
| 2 | 1 | En `test_dijkstra_blocked_is_infinite` escribí una línea que llenaba una *fila* con piedras `-1` con el comentario de que bloqueaba a `+1`; es falso (a `+1`, que conecta IZQUIERDA↔DERECHA, lo bloquea una *columna*). El test pasaba igual por la línea siguiente, así que la línea era ruido engañoso. | Revisión propia del diff antes del commit. | Se eliminó la línea. |
| 3 | 3 | En `test_random_games_stop_with_single_winner` agregué la aserción `empty_cells(board) or size == 1 or w != 0`, que es siempre verdadera (el bucle termina justamente cuando `w != 0`): un test que no puede fallar. | Revisión propia del diff de tests. | Se eliminó; la verificación real es `w == -player` (ganó quien movió último). |
| 4 | 4 | En `test_wilson_interval` asumí que el límite superior de Wilson con 10/10 victorias da exactamente `1.0`; en punto flotante da `0.9999999999999999`. La fórmula estaba bien; la suposición del test, no. | `pytest` (falló la aserción `high == 1.0`). | Se compara con `pytest.approx(1.0)`. |
| 5 | 5 | `cli.play(..., input_fn=input)` capturaba `input` como valor por defecto al definir la función, así que el test que parcheaba `builtins.input` (para simular EOF) seguía leyendo stdin real y pytest lo abortó con `OSError`. | `pytest` (`test_main_play_handles_eof`). | Default `None` y `input_fn = input_fn or input` en tiempo de llamada. |
