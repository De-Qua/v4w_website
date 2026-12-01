# Roadmap aggiornamento dipendenze backend

Stato di partenza: [envs/environment.yml](envs/environment.yml) (l'unico usato dal Dockerfile), Python 3.9.2, graph-tool 2.37, quasi tutto fermo al 2021–2022.
Gli altri `envs/environment_*.yml` sono storici e non vengono usati.

Obiettivo finale: **Python 3.13 + graph-tool 4.1**, Flask 3, SQLAlchemy 2, nessuna libreria abbandonata.

Non esiste una suite di test: ogni fase va verificata a mano su API percorsi (strada/acqua/VVF), ricerca/suggerimenti, login admin, generazione e uso token.

---

## Fase 1 — Aggiornamenti a basso rischio (restando su Python 3.9)

Poco lavoro, chiude la maggior parte delle CVE note.

| Libreria | Da | A | Note |
|---|---|---|---|
| gitpython | 3.1.14 | ultima 3.1.x | CVE RCE; usata solo in `app/routes.py` |
| flask-cors | 3.0.8 | 4.x | varie CVE, config minima |
| flask | 2.1.2 | 2.2.5 | CVE session cookie |
| werkzeug | 2.0.1 | 2.2.3 | CVE multipart / debugger |
| jinja2 | 3.0.3 | 3.1.x | CVE sandbox / xmlattr |
| sqlalchemy | 1.4.3 | 1.4.54 | ultima 1.4, nessun cambio di codice |
| flask-admin | 1.5.7 | 1.6.1 | fix XSS |
| flask-apscheduler | 1.12.3 | 1.13.x | controllare il cron in `app/__init__.py` |
| fuzzywuzzy | 0.18.0 | thefuzz | stesso progetto rinominato: cambiare import in `lib_search.py` e `lib_update_database.py` |
| python-dotenv, colorlog, email-validator, pyyaml, psycopg2, networkx, geopy, ipython, ipdb | — | ultime minor | rischio quasi nullo |
| git (conda) | 2.30.2 | rimuovere | usare quello di sistema |

### Server: rimozione di meinheld
- meinheld 1.0.2 è abbandonato (2020), non compila su Python ≥ 3.10 e obbliga a `greenlet==0.4.16`.
- In [docker-compose.yml](docker-compose.yml) sostituire `-k egg:meinheld#gunicorn_worker` con il worker `gthread` (o `sync`) e impostare `threads` in `backend/gunicorn_conf.py`.
- Aggiornare gunicorn 20.1.0 → 23.x (CVE request smuggling).
- Rimuovere `meinheld` e `greenlet` dall'environment.
- **Perché gthread:**
  - Il carico è dominato dal calcolo dei percorsi con graph-tool (CPU). Nessun worker asincrono accelera la CPU: il parallelismo reale viene dai **processi**.
  - meinheld (greenlet) non cede il controllo durante il calcolo né durante le query psycopg2 (non le rende asincrone): una richiesta pesante blocca l'intero worker. Con gthread blocca solo un thread.
  - Ogni processo carica i grafi in memoria: con gthread si possono usare meno processi e più thread, riducendo la RAM.
  - Nessuna dipendenza aggiuntiva; il tuning è solo `workers` / `threads` in `backend/gunicorn_conf.py`. Punto di partenza: `workers = numero di core`, `threads = 2–4`.
- **Alternative valutate:**
  - `sync`: più semplice, ma serve un processo (con i grafi in RAM) per ogni richiesta concorrente.
  - `gevent`: erede di meinheld, utile solo se le richieste passano molto tempo in attesa di servizi esterni; stesso limite sulla CPU e possibili conflitti del monkey-patching con psycopg2 e APScheduler.
  - Granian (server Rust, supporta WSGI): da considerare solo se il test di carico mostra che il collo di bottiglia è il server e non il calcolo.
  - uWSGI (solo manutenzione), waitress (più lento), bjoern (abbandonato): scartati.
- **Rischio:** basso. Il comportamento sotto molte connessioni lente/keep-alive è diverso da meinheld: fare un test di carico (es. `hey` o `locust` sulle API percorsi) prima e dopo, e regolare `workers` / `threads` di conseguenza.

---

## Fase 2 — Sostituzione librerie abbandonate e API incompatibili (ancora su Python 3.9)

Necessaria prima del salto di Python: queste librerie importano moduli rimossi in Python 3.12/3.13 (`distutils`, `imp`, `cgi`, `crypt`, …).

### 2a. flask-jwt-extended 3.19 → 4.x (+ pyjwt 1.6.1 → 2.x)
Rischio **alto** per i client esterni (es. VVF), poco codice da toccare.

- `get_raw_jwt` → `get_jwt`; `get_jwt_claims` rimosso (`app/src/api/utils.py`)
- `user_claims=` → `additional_claims=` in `create_access_token` (`app/token_helper.py`)
- `@jwt.token_in_blacklist_loader` → `@jwt.token_in_blocklist_loader`; firma dei callback cambiata in `(jwt_header, jwt_payload)` (`app/__init__.py`)
- Config: `JWT_BLACKLIST_ENABLED` / `JWT_BLACKLIST_TOKEN_CHECKS` rimossi in v4 (`config.py`)
- **Token già emessi:** contengono il campo `user_claims`, letto direttamente in `token_helper.py:77`. Serve un fallback che legga sia `decoded_token['user_claims']['type']` (vecchi) sia `decoded_token['type']` (nuovi), altrimenti i client con token vecchi smettono di funzionare.

### 2b. flask-security 3.0.0 → Flask-Security-Too
- flask-security è abbandonata e trascina Flask-BabelEx (morta); blocca Flask ≥ 2.3.
- Flask-Security-Too è quasi drop-in: `app/models.py` (`RoleMixin`, `UserMixin`), `app/views.py`, `app/__init__.py`, `flask_app.py`.
- **Da verificare:** che le password già salvate continuino a validare (`SECURITY_PASSWORD_HASH`, `SECURITY_PASSWORD_SALT`), template di login admin, colonna `fs_uniquifier` richiesta sul modello User (serve una migrazione).

### 2c. flask-track-usage 2.0.0 → rimozione
- Abbandonata, non compatibile con SQLAlchemy 2.
- Usata solo in `app/__init__.py` (bind `collected_data`).
- Sostituire con un `after_request` minimale che scrive sulla stessa tabella, oppure delegare a `dq_umami` / `dq_logs`.

### 2d. Flask: `before_first_request`
- Rimosso in Flask 2.3. In `flask_app.py:24` spostare la logica in un blocco `with app.app_context():` eseguito all'avvio.

---

## Fase 3 — Python 3.13 + graph-tool 4.1

- `python=3.9.2` → `python=3.13`, `graph-tool=2.37` → `graph-tool=4.1`.
- Ricompilare **dequa-graph**: nel suo `setup.py` `pkg_name = "graph-tool-py3.9"` → `"graph-tool-py3.13"`; rimuovere il `.so` cpython-39 committato.
- Verificare le API graph-tool usate in `app/src/interface_API.py`, `app/__init__.py` (`GraphView`) e in dequa-graph.
- Verificare che esistano build per 3.13 di `opening-hours-py` e `python-levenshtein` (se usato da thefuzz/rapidfuzz).
- **Verifica funzionale importante:** confrontare i risultati dei percorsi (strada, acqua, VVF) prima e dopo su un set di coordinate di riferimento.
- Aggiornare l'immagine base nel Dockerfile se necessario.

---

## Fase 4 — Flask 3 e SQLAlchemy 2

| Libreria | Da | A |
|---|---|---|
| flask / werkzeug | 2.2.x | 3.x |
| sqlalchemy | 1.4.54 | 2.x |
| flask-sqlalchemy | 2.5.1 | 3.1.x |
| geoalchemy2 | 0.9.2 | ultima |
| flask-migrate / alembic | 2.4.0 | 4.x |
| flask-admin | 1.6.1 | 2.x |
| flask-mail | 0.9.1 | 0.10.x |
| flask-wtf / wtforms | 1.0.1 / 3.0.1 | ultime |

Interventi sul codice:
- 5 `db.session.execute('SELECT …')` in `app/src/libpy/lib_search.py` → avvolgere in `sqlalchemy.text(...)`.
- 7 `query.get(id)` (es. `lib_update_database.py`) → `db.session.get(Model, id)`.
- `db.get_engine(bind=...)` cambia in Flask-SQLAlchemy 3 (`db.engines["collected_data"]`).
- In `migrations/env.py` si possono riattivare gli `alembic_helpers` di geoalchemy2 (commentati perché non disponibili nella versione vecchia).
- flask-admin 2.x: rivedere le personalizzazioni delle ModelView in `app/views.py`.
- flask-restful: non più sviluppata ma funziona con Flask 3; si può lasciare (eventuale migrazione futura a semplici view Flask).

---

## Riepilogo

| Fase | Rischio | Lavoro | Bloccante per |
|---|---|---|---|
| 1 — Patch sicurezza + via meinheld | basso | basso | — |
| 2 — JWT v4, Flask-Security-Too, via track-usage | alto (token client) | medio | Fase 3 |
| 3 — Python 3.13 + graph-tool 4.1 | medio-alto | medio | Fase 4 |
| 4 — Flask 3 + SQLAlchemy 2 | medio | medio | — |

Le versioni indicate come "ultime" vanno verificate su conda-forge / PyPI al momento dell'aggiornamento.
