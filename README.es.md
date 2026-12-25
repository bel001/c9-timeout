[English](README.md) · **Español**

[![tests](https://github.com/bel001/c9-timeout/actions/workflows/tests.yml/badge.svg)](https://github.com/bel001/c9-timeout/actions/workflows/tests.yml)

# C9 TIMEOUT

> La versión de referencia es el [README en inglés](README.md). Esta es su traducción al español.

**La lectura del rival en 30 segundos para un tiempo muerto táctico, y una respuesta honesta a "¿seguirá siendo cierto en el próximo partido?"**

Creado para el Cloud9 x JetBrains *Sky's The Limit* Hackathon 2026, Categoría 1: VALORANT Tactical Scouting, Utility
Placement & Operator Profiler. La compilación completa de GRID contiene 817 series de VALORANT con rondas utilizables,
81,190 rondas de equipo y 160 equipos de VCT Americas, Masters y Game Changers (2025–2026).

![Timeout card with the round situation, league comparisons and ranked scouting reads](docs/img/1-card.png)

## El problema

Los informes de scouting describen lo que un equipo hizo en promedio. Pero un entrenador pide un tiempo muerto en un
momento concreto: ronda 8, el rival está en una compra forzada tras perder dos rondas seguidas, y el entrenador tiene
60 segundos. "Atacan B el 55% de las veces" no ayuda mucho en ese momento.

Hay un segundo problema. Los hábitos que parecen fuertes en un informe a menudo desaparecen en el siguiente partido.
Nadie le dice al entrenador en cuáles confiar.

## Qué hace TIMEOUT

1. **Timeout Card.** (Cuando el rival ataca, la sección **Early tells** lista indicios de los primeros 15 segundos
   que predicen su sitio de planta, también marcados en el Tactical map. La sección **What changed recently** marca hábitos que cambiaron 20+ puntos en las
   últimas 2 series del equipo en el mapa frente al resto del periodo, lo que puede indicar una estrategia o plantilla nueva.) Introduce lo que ves en el tiempo muerto: su lado, la ronda, el marcador, el tipo de compra y los
   resultados recientes. La tarjeta muestra lo que este equipo hace *en esa situación exacta*: porcentaje de victorias,
   probabilidad de Operator y quién lo lleva, resultado del primer duelo, reparto de plantas por sitio o la retoma más
   débil. Debajo hay hasta cuatro lecturas ordenadas, cada una con un contraplán. Cada número muestra su tamaño de
   muestra y la tasa de la liga en la misma situación. Si hay muy pocas rondas, la tarjeta amplía la situación e
   indica qué filtro eliminó.
2. **Tactical map.** La vista Map muestra calor de duelos de apertura, utilidad o plantas, además de rutas inferidas
   entre callouts. La versión completa puede mostrar duelos de apertura y plantas individuales. La vista Replay anima
   juntas las rondas coincidentes en pasos de cinco segundos.
3. **Operator.** Compara las rondas con Op por tipo de compra con la liga, muestra quién lleva el Op, y muestra las
   zonas de duelo de apertura y el porcentaje de victorias del equipo cuando un portador muere primero. Weapon buys
   compara las armas principales, los segundos francotiradores y las escopetas.
4. **Opening utility.** Muestra qué agente lanza qué habilidad y desde dónde en los primeros 40 segundos, frente a
   otros jugadores del mismo agente en el mismo mapa y lado.
5. **Situation matrix.** Compara tipos de compra y momentum lado a lado, equipo frente a liga.
6. **Can I trust this?** Muestra el historial en el siguiente partido de cada tipo de lectura. La misma evidencia
   determina el orden de la tarjeta.

El **Map pool** de la barra lateral muestra partidas y porcentaje de victorias por mapa en el periodo elegido, y marca
los mapas con menos de tres partidas. También puedes hacer scouting de Cloud9 y Cloud9 GC, exportar una tarjeta HTML
imprimible o cambiar a español (`?lang=es`).

![Tactical map with opening-duel heat and routes on the generated Ascent silhouette](docs/img/2-tactical-map.png)

<details>
<summary>Más capturas de la demo</summary>

![Start here with ready-made scouting cases](docs/img/0-start-here.png)

![Round replay with the opening utility and duel timeline](docs/img/3-round-replay.png)

![Operator buy rates, holders and first-death impact](docs/img/7-operator.png)

![Opening utility by agent, ability and cast zone](docs/img/4-opening-utility.png)

![Situation matrix comparing team and league rates by buy](docs/img/5-situation-matrix.png)

</details>

## El hallazgo: qué lecturas se mantienen

Para cada equipo, mapa y serie del corpus, marcamos los hábitos que mostraría la app usando solo los 180 días
anteriores, y luego comprobamos la siguiente serie del equipo en la misma situación. *Carryover* es la proporción de la
ventaja sobre la liga que se mantuvo.

![Can I trust this? Chart comparing historical, next-series and league rates](docs/img/6-can-i-trust-this-.png)

| Tipo de lectura | Marcas probadas | Últimos 180 días | Siguiente serie | Liga | Carryover |
|---|---:|---:|---:|---:|---:|
| Señal temprana (indicio en los primeros 15 s → sitio de planta) | 1,372 | 81.3% | 64.7% | 46.1% | **52.9%** |
| Opening utility (agente + habilidad + zona de lanzamiento) | 5,780 | 55.9% | 37.2% | 21.7% | **45.4%** |
| Compra de Operator (por lado y tipo de compra) | 964 | 56.4% | 39.4% | 27.1% | **42.0%** |
| Tempo de ejecución (planta antes de 0:40) | 613 | 74.5% | 57.2% | 52.6% | 20.9% |
| Porcentaje de victorias de ronda en la situación | 2,266 | 72.5% | 54.4% | 51.8% | 12.7% |
| Elección de sitio (por tipo de compra) | 606 | 66.2% | 49.0% | 47.0% | 10.5% |
| Perder tras la primera muerte | 556 | 87.9% | 72.8% | 71.1% | 10.3% |
| Ubicación del primer duelo | 2,071 | 30.1% | 10.7% | 10.0% | 3.6% |
| Perder tras una planta enemiga (por sitio) | 786 | 91.8% | 72.0% | 71.5% | 2.9% |

**Qué significa para un entrenador.** Las configuraciones de utilidad y los hábitos de Operator se mantienen, así que
conviene planificar lineups y contras de Op en torno a ellos. La elección de sitio y los puntos del primer duelo
tienden a volver al promedio de la liga en el siguiente partido. Los equipos los varían, así que hay que comprobarlos
pronto en el mapa en lugar de basar el plan de juego en ellos. Las señales dentro de la ronda funcionan mejor: las
**Early tells** de la Timeout card (un lanzamiento de habilidad o la zona del primer duelo en los primeros 15 segundos
que apunta al sitio de la planta) mantuvieron el 52.9% de su ventaja. La base de esa fila es el reparto de sitios de la
liga, más laxa que en las otras filas, así que es una señal fuerte, no una garantía.

Los números de arriba provienen de `cache/backtest.json` tras una compilación completa. Son agregados, no datos de GRID.

## Evidencia

En la prueba walk-forward de 180 días, **1,372 marcas de señales tempranas** conservaron **52.9%** de su ventaja histórica;
Opening utility conservó **45.4%** (5,780 marcas), las compras de Operator **42.0%** (964), la elección de sitio
**10.5%** (606) y la ubicación del primer duelo **3.6%** (2,071). Carryover es la ventaja retenida frente a la liga,
no la precisión bruta de una predicción.

En los tres casos reservados, los resultados observados (sin contar los no observados) fueron: lecturas **6 aciertos / 6 fallos**;
Early tells **4 aciertos / 1 fallo**; cambios recientes **5 aciertos / 3 fallos**.

Tres comprobaciones reservadas, en el mismo mapa y lado, muestran tanto aciertos como límites:
- **Cloud9 GC vs. SEN Otters**, ataque en Summit, 2026-08-17: la lectura de no comprar Op se mantuvo en **12/12** rondas; la lectura del sitio A falló (**3/9** plantas); las dos señales tempranas acertaron (**4/5** y **2/2** rondas con señal y planta). No hubo cambios recientes que pasaran los filtros.
- **Cloud9 vs. NRG**, ataque en Haven, 2025-08-30: la lectura del sitio C acertó (**4/7** plantas); la señal de Viper acertó (**4/4** rondas con señal y planta, además de una ronda con señal sin planta); no se observaron otras tres señales. Los cambios recientes de utilidad fueron mixtos (**2 aciertos, 2 fallos**).
- **Cloud9 vs. 100 Thieves**, ataque en Haven, 2025-08-25: la lectura del sitio C acertó (**6/11** plantas); una señal de Viper acertó (**3/3**), mientras que la señal basada en el primer duelo falló (**0/2**). Los cambios recientes de utilidad incluyeron **3 aciertos y 1 fallo**.

Son tres ejemplos, no una estimación general de precisión. Los conteos agregados completos, incluidos todos los fallos y
casos no observados, están en [docs/CASE_STUDIES.md](docs/CASE_STUDIES.md).

## Pruébalo

**Video de la demo (en inglés):** <https://www.youtube.com/watch?v=E2rq9wgL-0Y>

**Demo alojada (sin instalar):** <https://c9-timeout.streamlit.app>. No hace falta contraseña. Si Streamlit muestra
"This app has gone to sleep", pulsa "Yes, get this app back up" y espera unos 30 segundos. La demo funciona con
`demo/bundle.json.gz`, un archivo solo con agregados para 25 equipos (Cloud9, Cloud9 GC y los equipos con más datos):
tasas, conteos de rondas, cuadrículas de calor difuminadas, siluetas originales y rutas a nivel de zona. No contiene
datos a nivel de evento (`tests/test_demo.py` y `build_demo.py` lo comprueban). Abre **Start here** y haz clic en uno
de los tres casos. GitHub Actions solicita la demo cada seis horas como medida temporal para mantenerla activa;
elimina ese workflow después del 8 de febrero de 2027.

**Versión completa (local, los 160 equipos, cualquier periodo, marcadores individuales de duelos y plantas):** sigue
los pasos de abajo.

## Ejecútalo

Requisitos: [uv](https://docs.astral.sh/uv/) (instala Python por ti; 3.12 o superior), git, unos 3 GB de disco.

```bash
# 1. Clone this project and the official data side by side
git clone https://github.com/bel001/c9-timeout.git
git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
cd stl-hackathon-2026-grid-starter && git sparse-checkout set val val-ability-supplements meta && cd ..

# 2. Build the local cache and run the backtest (several minutes)
cd c9-timeout
uv sync
uv run python build_cache.py

# 3. Start the app at http://localhost:8501
uv run streamlit run app.py
```

Para reconstruir el paquete de la demo alojada tras una compilación completa: `uv run python build_demo.py`.
Si tu caché local es anterior a Weapon buys, vuelve a ejecutar `uv run python build_cache.py` para registrar las armas
principales. Las siluetas de los mapas se pueden generar solo con la caché existente, sin volver a procesar el feed.

Opciones: `--cloud9` compila solo los eventos en los que jugó Cloud9 (más rápido), `--limit 20` es una prueba rápida,
`--skip-backtest` omite la prueba de confianza. Si los datos están en otro lugar, define `STL_DATA_DIR`.

Pruebas (no requieren datos locales de GRID): `uv run pytest -q`.

## Cómo funciona

```
GRID feed (.jsonl.zst) ──► parse.py ──► one row per team per round ──► cache/rounds.parquet
ability supplement ─────►            ──► opening casts with zone   ──► cache/utility.parquet
valorant-api.com callouts ─► mapdata.py (position → "B Main", plant → site letter)
rounds + utility ──► backtest.py (walk-forward carryover) ──► cache/backtest.json
                 ──► silhouette.py (league-wide map silhouettes) ──► cache/map_shapes.json
                 ──► analysis.py (situation match, profile, reads) ──► app.py (Streamlit)
```

- **Procesamiento en streaming.** Las líneas se filtran con una comprobación de subcadena de bytes antes de analizar el
  JSON, para reducir el tiempo de procesamiento.
- **Reversiones gestionadas.** Se eliminan los mapas revertidos (`series-!started-game`), las victorias de ronda,
  muertes y plantas deshechas, las rondas reiniciadas y las series que GRID marcó como inválidas.
- **El tipo de compra** sale del valor del equipamiento del equipo al final de la fase de compra: eco < 5k, semi-eco <
  10k, force < 20k, full buy ≥ 20k. Las rondas 1 y 13 son rondas de pistola.
- **Momentum** es la racha del equipo al entrar en la ronda. **Pressure** marca match point y overtime.
- **Las lecturas** requieren una muestra mínima y una ventaja mínima sobre la liga en la misma situación. La confianza
  usa el límite inferior de Wilson. El orden multiplica la fuerza de la evidencia por el carryover del tipo de lectura.

Detalle completo: [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Limitaciones

- Las posiciones de utilidad son las del **lanzador** en el momento del lanzamiento. Los datos no incluyen posiciones
  de aterrizaje, así que la app nunca las afirma.
- Las zonas son el punto de callout público más cercano, preciso en sitios y pasillos principales y más grueso en
  áreas abiertas.
- El feed no indica quién pidió un tiempo muerto, así que "después de un tiempo muerto" no se puede separar por equipo.
- Las muestras pequeñas son habituales para un solo rival en una situación. La tarjeta amplía la situación e
  informa de ello.

## Herramientas de JetBrains

Consulta [docs/JETBRAINS_WORKFLOW.md](docs/JETBRAINS_WORKFLOW.md).

Ver la [captura de la sesión de Junie en JetBrains Air](AI_SHOWCASE.md#screenshots).

## Datos y licencia

- Código: MIT, consulta [LICENSE](LICENSE).
- Datos de partidos proporcionados por GRID bajo la licencia de datos del hackathon Sky's The Limit 2026. **En este
  repositorio no hay datos de GRID, extractos ni caché.** La app lee un clon local del repositorio inicial oficial y
  escribe las tablas derivadas en la carpeta `cache/`, ignorada por git.
- Los mapas son dibujos originales generados a partir de posiciones agregadas de jugadores de toda la liga. No se usa ni se descarga
  arte de Riot; solo los nombres y coordenadas de las zonas vienen de valorant-api.com. La demo incluye las siluetas y posiciones
  estáticas de las etiquetas, no posiciones individuales de jugadores.
- La licencia MIT cubre solo el código. Los datos de partidos de GRID no forman parte de este repositorio y tienen una
  licencia aparte.
- No está respaldado por GRID.
- C9 TIMEOUT isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
