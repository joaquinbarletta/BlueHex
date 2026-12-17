# DEV_LOG — errores propios detectados durante el desarrollo

Registro honesto de errores en código generado por Claude Code: qué pasó, cómo se detectó y cómo se corrigió.

| # | Fase | Qué pasó | Cómo se detectó | Corrección |
|---|------|----------|-----------------|------------|
| 1 | 1 | Los tests importaban helpers con `from .conftest import ...` pero `tests/` no era un paquete: `ImportError` al recolectar. | `pytest` falló en la recolección. | Se agregó `tests/__init__.py`. |
| 2 | 1 | En `test_dijkstra_blocked_is_infinite` escribí una línea que llenaba una *fila* con piedras `-1` con el comentario de que bloqueaba a `+1`; es falso (a `+1`, que conecta IZQUIERDA↔DERECHA, lo bloquea una *columna*). El test pasaba igual por la línea siguiente, así que la línea era ruido engañoso. | Revisión propia del diff antes del commit. | Se eliminó la línea. |
