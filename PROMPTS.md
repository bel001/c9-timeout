# Guía de prompts, en orden

Cada bloque `text` es un prompt para copiar y pegar tal cual. Ejecútalos en orden y no pases al siguiente
hasta que el anterior funcione.

- **Parte 0**: preparar tu PC (comandos, no prompts).
- **Parte 1**: con Kiro, ahora, mientras llegan los códigos de JetBrains.
- **Parte 2**: en PyCharm con Junie / JetBrains Air, cuando lleguen los códigos. **Esta parte es obligatoria**:
  el reglamento exige usar una herramienta de JetBrains, y los jueces evalúan cómo la usaste.
- **Parte 3**: video, texto de Devpost y envío.

Fecha límite: **12 de enero de 2027, 11:00 hora del Pacífico** (13:00 en México, 14:00 en Colombia y Perú,
16:00 en Argentina y Chile). Apunta a enviar el **10 de enero**.

---

## Parte 0: preparar tu PC (Windows)

En PowerShell:

```powershell
# 1. uv (instala Python 3.14 por ti)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# Cierra y vuelve a abrir PowerShell

# 2. Carpeta del hackathon con el proyecto y los datos lado a lado
mkdir C:\hackathon; cd C:\hackathon
git clone https://github.com/<tu-usuario>/c9-timeout.git
git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
cd stl-hackathon-2026-grid-starter; git sparse-checkout set val val-ability-supplements meta; cd ..

# 3. Construir y abrir
cd c9-timeout
uv sync
uv run python build_cache.py          # unos 5-15 min según tu PC; con --cloud9 es más rápido
uv run streamlit run app.py           # se abre http://localhost:8501
```

Si tu PC tiene poca RAM o es lento: `uv run python build_cache.py --workers 2`.

**Regla de oro:** nunca subas la carpeta `cache/` ni los archivos `.zst`. Antes de cada `git push`:

```powershell
git ls-files | Select-String -Pattern "zst|jsonl|parquet|cache/"   # no debe imprimir nada
```

---

## Parte 1: con Kiro (ahora)

### 1.1 Verificar que todo corre en tu máquina

```text
Estoy en Windows. Acabo de clonar c9-timeout y los datos de GRID al lado. Ejecuta `uv sync`,
`uv run pytest` y `uv run python build_cache.py --cloud9`, y luego arranca la app.
Si algo falla, corrige la causa en el código (no la escondas) y explícame qué pasó.
No hagas commit de nada dentro de cache/ ni de archivos .zst.
```

### 1.2 Revisar el caso de demo

```text
En la app C9 TIMEOUT, busca los 3 mejores casos de demo para el video: equipos que Cloud9 o
Cloud9 GC enfrentaron, con un mapa con al menos 8 mapas jugados en los últimos 180 días, donde la
Timeout Card muestre al menos 3 reads y al menos uno sea de tipo "Holds up" (utilidad u Operator).
Dame para cada caso: equipo, mapa, lado, compra, momentum y los reads que salen. No cambies código.
```

### 1.3 Capturas de la app para el README

```text
Arranca la app con el mejor caso de demo de 1.2 y toma capturas de cada pestaña (Timeout Card,
Situation matrix, Map, Opening utility, Can I trust this?). Guárdalas en docs/img/ reemplazando las
actuales. Revisa que no aparezcan datos crudos de GRID, solo agregados y gráficos.
```

### 1.4 Publicar la demo para los jueces (Streamlit Community Cloud, gratis)

La demo usa solo `demo/bundle.json.gz`, que contiene agregados y no datos por evento, así que no necesita los datos
de GRID en el servidor.

1. Entra en **https://share.streamlit.io** y pulsa **Continue with GitHub** con tu cuenta `bel001`.
2. Pulsa **Create app** → **Deploy a public app from GitHub**.
3. Rellena: Repository `bel001/c9-timeout`, Branch `main`, Main file path `app.py`. En App URL elige algo corto,
   por ejemplo `c9-timeout`.
4. Abre **Advanced settings**:
   - **Python version:** 3.12 o superior.
   - **Secrets:** pega esta línea, con la contraseña que tú elijas:
     ```toml
     DEMO_PASSWORD = "elige-una-contraseña"
     ```
5. Pulsa **Deploy**. La primera vez tarda unos minutos.
6. Prueba el enlace en una ventana de incógnito: debe pedir la contraseña y luego abrir la app.
7. En Devpost, en **Testing instructions**, pon el enlace y la contraseña (en inglés):
   *"Hosted demo: <link> — password: <password>. Open 'Start here' and click one of the three cases."*
8. En GitHub, en el ⚙ de **About** del repo, pega el enlace en **Website**.

La demo debe seguir en línea hasta el **3 de febrero de 2027** (fin de la evaluación). Las apps gratuitas de
Streamlit se duermen si nadie las usa; ábrela tú de vez en cuando durante esas semanas, sobre todo del 27 de enero
al 3 de febrero.

Si cambias el código del análisis, reconstruye el bundle en tu PC y súbelo:
```powershell
uv run python build_cache.py
uv run python build_demo.py
git add demo/bundle.json.gz
git commit -m "Rebuild demo bundle"
git push
```

---

## Parte 2: en PyCharm + Junie / JetBrains Air (cuando lleguen los códigos)

Antes de empezar:

1. Canjea los dos códigos (All Products Pack y AI Ultimate) en tu cuenta de JetBrains, con el mismo correo.
2. Instala PyCharm, abre la carpeta `c9-timeout` y elige el intérprete `.venv` (PyCharm lo detecta por `uv`).
3. Prueba las configuraciones de ejecución que ya vienen en `.run/`: **Build cache** y **TIMEOUT app**.
4. **Graba la pantalla (OBS) o toma capturas mientras trabajas.** Las vas a necesitar para el video y para el bonus.

Cada tarea de abajo es trabajo real. Así tus capturas muestran lo que de verdad pasó.

### 2.1 Pestaña de Operator (lo pide la categoría)

Prompt para Junie:

```text
Add an "Operator" tab to app.py. For the selected team, map and date window, and for each side:
- Op rounds / total rounds by buy type, with the league rate for the same map, side and buy
- who holds the Op (share of Op rounds per player)
- a map (use plots.situation_map style) with the Op holder's position at the opening duel, colored
  by won/lost, only for rounds where the team had an Op
- how often the Op player dies first, and the team's round win rate when that happens vs. when it doesn't
Put the computations in a new function `operator_profile(rows)` in src/c9_timeout/analysis.py and add
unit tests with synthetic data in tests/test_core.py. Do not read GRID files in tests.
```

Revisa el diff en PyCharm antes de aceptarlo, y ejecuta los tests con el runner de PyCharm (captura).

### 2.2 Test del parser con un feed sintético

```text
Write tests/test_parse.py that builds a tiny synthetic GRID feed (3 rounds, written as .jsonl.zst into
pytest's tmp_path using compression.zstd) with game-started-round, round-ended-freezetime (full state with
inventories), player-killed-player, player-completed-plantBomb, team-won-round, and one
player-!killed-player that undoes the first kill. Assert that parse_series returns 6 team-rounds, that the
undone kill is not the first kill, that buy classes and Op holders are right, and that a game rolled back
with series-!started-game is dropped. Use a MapInfo with 3 callouts, not the downloaded file.
```

Pon un breakpoint en `parse_series` y depura el test en PyCharm (captura del depurador).

### 2.3 Probar también las reads de retake

```text
In src/c9_timeout/backtest.py add a walk-forward carryover check for the "retake" read kind
(defense: win rate after an enemy plant on a site, flagged when >= 5 plants and >= 12 pp below the
league), following the pattern of _check. Add it to carryover_table, add a label to KIND_LABELS, and
remove "retake": None from TRUST_KIND in analysis.py so the card shows its track record. Then run
build_cache.py and update the table in README.md with the new numbers.
```

### 2.4 Pool de mapas del rival

```text
Add a small "Map pool" section at the top of the sidebar: for the selected team in the date window,
list maps played (count) and map win rate, using rounds.parquet (one game = one map). Highlight maps
with fewer than 3 games as "low data". Keep it compact.
```

### 2.5 Pulido final con inspecciones

```text
Run PyCharm's code inspections on src/ and app.py and fix the real warnings (unused imports, unused
variables, shadowed names). Don't change behaviour. Then run all tests.
```

### 2.6 Documentar el uso de JetBrains (con honestidad)

Rellena `docs/JETBRAINS_WORKFLOW.md` con lo que realmente hiciste en 2.1–2.5, las fechas y tus capturas.
Cuenta también que la primera versión se hizo con Kiro. Si escribes que todo se hizo en PyCharm, sería falso, y
los jueces pueden notarlo en el historial de commits.

Si vas a participar en el bonus (**Best AI-Powered Workflow Story**, 1.000 USD), conviértelo en un post o un video
corto sobre tu experiencia con Junie / Air.

---

## Parte 3: video, Devpost y envío

### 3.1 Guion del video (máximo 3:00, apunta a 2:40)

```text
Escribe un guion de 2:40 en inglés para el video de C9 TIMEOUT con el caso de demo elegido en 1.2:
0:00-0:20 el problema (timeout de 60 s, reportes que no dicen en qué confiar);
0:20-1:30 demo en vivo de la Timeout Card cambiando compra y momentum, el mapa y la utilidad;
1:30-2:00 la pestaña "Can I trust this?" y el hallazgo (utilidad y Operator se repiten, sitio y primer duelo no);
2:00-2:30 cómo usé PyCharm y Junie (con mis capturas reales);
2:30-2:40 cierre. Frases cortas, fáciles de leer en voz alta.
```

Graba con OBS a 1080p, súbelo a YouTube (público o no listado) y revisa que dure menos de 3:00.

### 3.2 Texto de Devpost

```text
Write the Devpost submission text for C9 TIMEOUT in English, using README.md, docs/METHODOLOGY.md and
docs/JETBRAINS_WORKFLOW.md: Inspiration, What it does, How we built it, Challenges, Accomplishments,
What we learned, What's next. Use the real numbers from cache/backtest.json. Mention the GRID data
license (no data in the repo) and how judges run it. Under 900 words.
```

### 3.3 Revisión final antes de enviar

```text
Do a final submission check of c9-timeout: (1) `git ls-files` contains no .zst, .jsonl, .parquet, cache/
or GRID-derived CSV; (2) LICENSE exists and README's run steps work from a fresh clone;
(3) `uv run pytest` passes; (4) the README numbers match cache/backtest.json; (5) no TODO is left in
docs/JETBRAINS_WORKFLOW.md. Report each item as pass/fail and fix only what fails.
```

### 3.4 Enviar

En Devpost: categoría 1, enlace al repo público, enlace al video, texto de 3.2, capturas de `docs/img/` y la
lista de herramientas JetBrains que usaste. Envía al menos 48 horas antes del cierre. Puedes editar hasta el
final.
