# acortador-cloudrun

> Proyecto de práctica para mi portfolio. No es un servicio en producción.

Acortador de URLs chico, escrito en Python (solo librería estándar + SQLite) y
preparado para correr en **Google Cloud Run** (incluye `Dockerfile` y respeta la
variable `PORT`).

## Qué hace

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/links` | Crea un enlace. Body JSON: `{"url": "https://...", "code": "opcional"}` |
| GET | `/api/links` | Lista los enlaces con su cantidad de clics |
| GET | `/api/links/<code>` | Estadísticas de un enlace |
| DELETE | `/api/links/<code>` | Borra un enlace |
| GET | `/<code>` | Redirige (302) a la URL original y suma un clic |
| GET | `/healthz` | Chequeo de salud |

Valida que la URL sea http/https, genera códigos aleatorios de 6 caracteres si no
elegís uno y rechaza códigos repetidos (409).

## Cómo correrlo en local

```bash
python3 app.py            # escucha en :8080 (cambiar con PORT=...)
curl -XPOST localhost:8080/api/links -d '{"url":"https://cloud.google.com/run","code":"run"}'
curl -i localhost:8080/run
curl localhost:8080/api/links/run
```

Tests: `python3 -m unittest`

## Desplegar en Cloud Run

Requiere un proyecto de GCP con facturación y `gcloud` instalado. **Yo no lo
desplegué** (Cloud Run pide una cuenta de facturación); lo probé corriendo local.

```bash
gcloud run deploy acortador --source . --region us-central1 --allow-unauthenticated
```

## Limitaciones

- En Cloud Run el disco es efímero: la base SQLite (`DB_PATH`, por defecto
  `/tmp/links.db` en el contenedor) se pierde al reiniciar la instancia. Para
  uso real habría que pasar a Cloud SQL o Firestore.
- Sin autenticación: cualquiera puede crear o borrar enlaces.
