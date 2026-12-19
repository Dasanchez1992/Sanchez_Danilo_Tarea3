# Comercial Andina — Portal de pedidos con modo de mantenimiento y comprobación de entrega

**Objetivo:** detectar automáticamente problemas en la aplicación e impedir la entrega de versiones que no estén disponibles.

## Ejecuciones del pipeline (evidencia)

| Escenario | Commit | Resultado esperado | Ejecución |
|---|---|---|---|
| Mantenimiento activado (`MAINTENANCE_MODE: 'true'`) | [`ffc6f1e`](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea2/commit/ffc6f1e5f86b43a570cd2c32ed1c35b3edec0622) | Pruebas unitarias ✅, comprobación de entrega ❌ | [Ejecución #50497688344 (roja)](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea2/actions/runs/50497688344) |
| Mantenimiento desactivado (`MAINTENANCE_MODE: 'false'`) | [`ab84c86`](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea2/commit/ab84c86afb3e9cec5892daa9b7565d80b5a837e4) | Pipeline completo ✅ | [Ejecución #50497832764 (verde)](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea2/actions/runs/50497832764) |

En la ejecución fallida, el job *Ejecutar artefacto y comprobar /salud* termina con:
`Entrega bloqueada: /salud respondió HTTP 503 con estado 'mantenimiento' (se esperaba HTTP 200 y 'activo'). Revise MAINTENANCE_MODE=true.`
mientras el job de pruebas (9 pruebas) termina en verde.

El repositorio queda con el modo de mantenimiento **desactivado** (`MAINTENANCE_MODE: 'false'`).

## ¿Por qué las pruebas unitarias pasan mientras la comprobación de entrega falla?

Las pruebas unitarias verifican que el **código** se comporte correctamente: cada prueba fija por sí misma el valor de `MAINTENANCE_MODE` (con `mock.patch.dict`) y comprueba que la aplicación responda `200 activo` cuando el mantenimiento está desactivado y `503 mantenimiento` cuando está activado. Ambos comportamientos son correctos, así que las pruebas pasan sin importar la configuración del pipeline.

La comprobación de entrega, en cambio, verifica el **estado real de la aplicación desplegable**: recupera el artefacto ya probado, lo ejecuta con la configuración real del entorno y consulta `/salud`. Con `MAINTENANCE_MODE=true` la aplicación responde correctamente `503 mantenimiento`, pero eso significa que **no está disponible**, por lo que la entrega se bloquea. Es decir: el código funciona bien (pruebas verdes), pero la versión configurada no cumple el requisito de disponibilidad para ser entregada (comprobación roja). Una prueba unitaria valida la lógica de forma aislada; una comprobación posterior a la ejecución valida la combinación de artefacto + configuración.

## Requerimiento implementado

`app/main.py` lee la variable de entorno `MAINTENANCE_MODE` en cada consulta a `/salud`:

| Configuración | HTTP | Estado |
|---|---|---|
| `false` o variable no definida | 200 | `activo` |
| `true` | 503 | `mantenimiento` |

## Pruebas automatizadas (`tests/test_main.py`)

- 4 pruebas originales de `estado_por_tiempo` (se conservan).
- 3 pruebas de la función `estado_salud()`: variable no definida, `false` y `true`.
- 2 pruebas HTTP reales contra `/salud` levantando el servidor en un hilo: 200/activo y 503/mantenimiento.

Ejecución local desde la raíz del repositorio (Python 3.12+, sin dependencias):

```bash
python -m unittest discover -s tests -v
```

Resultado esperado: `Ran 9 tests ... OK`.

Prueba manual opcional:

```bash
MAINTENANCE_MODE=true python -m app.main   # http://localhost:8080/salud -> 503 mantenimiento
python -m app.main                         # http://localhost:8080/salud -> 200 activo
```

## Pipeline (`.github/workflows/ci.yml`)

```
push / pull_request / workflow_dispatch
        │
        ▼
┌─────────────────────────────┐   artefacto    ┌──────────────────────────────┐        ┌─────────────────────────┐
│ verificar                   │ aplicacion-    │ verificar_entrega            │        │ preparar_entrega        │
│ - az bicep build            │ comprobada ──► │ - descarga el MISMO artefacto│ ─────► │ (solo manual desde main)│
│ - unittest (9 pruebas)      │                │ - ejecuta python -m app.main │        │ - reutiliza el artefacto│
│ - sube aplicacion-comprobada│                │ - exige HTTP 200 + "activo"  │        │ - registra la entrega   │
└─────────────────────────────┘                └──────────────────────────────┘        └─────────────────────────┘
```

- `MAINTENANCE_MODE` se define en el bloque `env:` global del workflow, por lo que aplica a todos los jobs.
- `verificar_entrega` **no hace checkout**: solo usa el artefacto generado por `verificar` (no se vuelve a empaquetar).
- Si `/salud` no devuelve `200` y `activo`, el job falla con `::error title=Entrega bloqueada::` y `preparar_entrega` no se ejecuta (`needs`).
- No despliega en Azure; `workflow_dispatch` es un inicio manual y no sustituye una aprobación humana.

## Cómo reproducir los dos escenarios

1. En `.github/workflows/ci.yml` cambia `MAINTENANCE_MODE: 'false'` por `'true'`, haz commit y push → el job `verificar` termina en verde y `verificar_entrega` en rojo (HTTP 503, estado `mantenimiento`).
2. Vuelve a `'false'`, haz commit y push → todo el pipeline en verde.
