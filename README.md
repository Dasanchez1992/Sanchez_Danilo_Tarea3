# Comercial Andina — Portal de pedidos en contenedores (Tarea 3)

**Objetivo:** publicar la aplicación como imagen de contenedor, reutilizar la misma imagen con configuraciones distintas por entorno (dev/test) y recuperar una versión anterior sin reconstruir.

## Imágenes publicadas en GHCR (digests)

| Versión | Límite predeterminado | Imagen (por digest) | Commit | Ejecución de publicación |
|---|---|---|---|---|
| 1.0 | 10 | `ghcr.io/dasanchez1992/sanchez_danilo_tarea3@sha256:03c45eeaec04692403d7807b0f099349ddf36ee79c95149dad4084281e49d1e0` | [`63b1a1d`](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea3/commit/63b1a1df9bef6853c73b904aed3e02012bd5ded4) | [Run 50505397805](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea3/actions/runs/50505397805) |
| 2.0 | 20 | `ghcr.io/dasanchez1992/sanchez_danilo_tarea3@sha256:2b7e45ba50fd43258bb2310ccba812f410526ede42626917f7a092287af3b181` | [`905fb58`](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea3/commit/905fb58d071fad8f222698f57281243886a26312) | [Run 50505586227](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea3/actions/runs/50505586227) |

Etiquetas: `1.0-63b1a1df9bef-50505397805-1` y `2.0-905fb58d071f-50505586227-1`. Ambas referencias están también en [`despliegue/imagenes.env`](despliegue/imagenes.env).

## Ejecución de dev y test y recuperación de versión

Dos contenedores simultáneos desde las imágenes de GHCR (por digest): **dev** en el puerto `8081` y **test** en el `8082`. Resultados de `GET /pedidos/limite`:

| Escenario | Entorno | Imagen | Respuesta HTTP | Resultado |
|---|---|---|---|---|
| Inicial | dev (`:8081`, `LIMITE_PEDIDOS=5`) | v2.0 `sha256:2b7e45ba…` | 200 `{"version": "2.0", "entorno": "dev", "limite_pedidos": 5, "origen": "configurado"}` | ✅ |
| Inicial | test (`:8082`, sin variable) | v2.0 `sha256:2b7e45ba…` | 200 `{"version": "2.0", "entorno": "test", "limite_pedidos": 20, "origen": "predeterminado"}` | ✅ |
| Recuperación | dev (`:8081`, `LIMITE_PEDIDOS=5`) | v2.0 `sha256:2b7e45ba…` (mismo contenedor, sin cambios) | 200 `{"version": "2.0", "entorno": "dev", "limite_pedidos": 5, "origen": "configurado"}` | ✅ |
| Recuperación | test (`:8082`, sin variable) | v1.0 `sha256:03c45eea…` | 200 `{"version": "1.0", "entorno": "test", "limite_pedidos": 10, "origen": "predeterminado"}` | ✅ |

- **Ejecución en GitHub Actions:** [Run 50505801946 — Ejecutar entornos dev/test y recuperar versión](https://github.com/Dasanchez1992/Sanchez_Danilo_Tarea3/actions/runs/50505801946). El workflow comprueba que el contenedor de dev conserva el mismo ID y la misma hora de inicio antes y después de la recuperación.
- **Ejecución local (Docker Desktop):** mismos resultados. El contenedor de dev (`1a27e5b81617`) siguió en ejecución, y solo se reemplazó el de test (`f0496d8bd630` → `27b47dd8b3bd`).

La recuperación **no reconstruye ninguna imagen**: solo se elimina el contenedor de test y se ejecuta de nuevo desde la imagen v1.0 ya publicada (`docker rm -f portal-test` + `docker run ... @sha256:03c45eea…`). Dev no se toca.

### Reproducirlo con Docker Desktop

```bash
V1=ghcr.io/dasanchez1992/sanchez_danilo_tarea3@sha256:03c45eeaec04692403d7807b0f099349ddf36ee79c95149dad4084281e49d1e0
V2=ghcr.io/dasanchez1992/sanchez_danilo_tarea3@sha256:2b7e45ba50fd43258bb2310ccba812f410526ede42626917f7a092287af3b181

# Inicial: misma imagen v2.0, dos configuraciones
docker run -d --name portal-dev  -p 8081:8080 -e APP_ENV=dev -e LIMITE_PEDIDOS=5 "$V2"
docker run -d --name portal-test -p 8082:8080 -e APP_ENV=test "$V2"
curl http://localhost:8081/pedidos/limite   # 2.0 -> 5 configurado
curl http://localhost:8082/pedidos/limite   # 2.0 -> 20 predeterminado

# Recuperación: solo test vuelve a v1.0
docker rm -f portal-test
docker run -d --name portal-test -p 8082:8080 -e APP_ENV=test "$V1"
curl http://localhost:8081/pedidos/limite   # 2.0 -> 5 configurado (sin cambios)
curl http://localhost:8082/pedidos/limite   # 1.0 -> 10 predeterminado
```

## Requerimiento implementado

`GET /pedidos/limite` (en [`app/main.py`](app/main.py)) devuelve el límite de pedidos:

| Versión | Sin `LIMITE_PEDIDOS` | Con `LIMITE_PEDIDOS=N` | Valor inválido (`abc`, `0`) |
|---|---|---|---|
| 1.0 | 10 (`predeterminado`) | N (`configurado`) | HTTP 500 con mensaje de error |
| 2.0 | 20 (`predeterminado`) | N (`configurado`) | HTTP 500 con mensaje de error |

Se conservan las funcionalidades anteriores: `/salud` responde `200 activo` y `MAINTENANCE_MODE` sigue **desactivado** (`'false'` en el workflow). Si se activa, responde `503 mantenimiento`, como en la Tarea 2.

## Pruebas

`python -m unittest discover -s tests -v` ejecuta **17 pruebas**:
- las 4 originales y las 5 de modo de mantenimiento (Tarea 2);
- 4 pruebas de la lógica del límite: el predeterminado corresponde a la versión, la variable tiene prioridad y se rechazan valores inválidos;
- 4 pruebas HTTP: `/pedidos/limite` predeterminado, configurado e inválido, y una ruta inexistente que responde 404.

## Pipeline

**[`.github/workflows/ci.yml`](.github/workflows/ci.yml)** — se ejecuta con cada push a `main` que cambia el código:

```
validar_iac (Bicep) ─┐
                     ├─► comprobar_imagen ───────────────────► publicar_imagen (GHCR)
probar_app (17) ─────┘   - docker build                     - carga la MISMA imagen (verifica SHA256 e Image ID)
                         - contenedor sin variable:         - docker push con etiqueta versión-commit-run
                           /salud 200 activo,               - obtiene y registra el digest
                           /pedidos/limite = predeterminado
                         - contenedor LIMITE_PEDIDOS=5:
                           /pedidos/limite = 5
                         - docker save -> artefacto
```

La imagen publicada es exactamente la que superó las comprobaciones: se exporta con `docker save` y se vuelve a cargar en el job de publicación. Antes de publicarla se verifican su suma SHA256 y su Image ID; no se reconstruye. Los cambios en `README.md` y `despliegue/` no generan imágenes nuevas (`paths-ignore`).

**[`.github/workflows/entornos.yml`](.github/workflows/entornos.yml)** — se ejecuta al cambiar `despliegue/`, o manualmente. Descarga las imágenes por digest, ejecuta dev y test al mismo tiempo, verifica el escenario inicial, recupera solo test a v1.0 y verifica de nuevo con HTTP.

No despliega en Azure.
