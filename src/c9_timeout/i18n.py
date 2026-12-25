"""English / Spanish text for the app, the reads and the exported card.

Internal values (buy types, momentum, sides) stay in English in the data; `val()` translates them
for display only.
"""

from __future__ import annotations

LANGS = {"en": "English", "es": "Español"}

VALUES = {
    "es": {
        "Pistol": "Pistola", "Eco": "Eco", "Semi-eco": "Semi-eco", "Force": "Force (forzada)",
        "Full buy": "Compra completa", "Any": "Cualquiera",
        "After win": "Tras ganar", "After 2+ wins": "Tras 2+ victorias", "After loss": "Tras perder",
        "After 2+ losses": "Tras 2+ derrotas", "Half start": "Inicio de mitad",
        "Normal": "Normal", "Map point": "Punto de mapa", "Overtime": "Prórroga",
        "attacker": "Ataque", "defender": "Defensa",
        "score pressure": "presión del marcador", "momentum": "racha", "buy type": "tipo de compra",
    },
}

UI = {
    # onboarding, demo, login
    "start_title": ("Start here", "Empieza aquí"),
    "sample_case_banner": ("Showing a sample case. Change team or map on the left.",
                            "Se muestra un caso de ejemplo. Cambia el equipo o el mapa a la izquierda."),
    "copy_link": ("Copy link to this card", "Copiar enlace de esta tarjeta"),
    "copy_link_copied": ("Link copied", "Enlace copiado"),
    "copy_link_error": ("Copy failed. Copy the URL from your browser.",
                         "No se pudo copiar. Copia la URL desde el navegador."),
    "start_steps": ("**1.** Pick the opponent and the map on the left.  **2.** Set the round situation you see at the "
                    "timeout.  **3.** Read the top cards: what they usually do, how to counter it, and whether that "
                    "habit tends to repeat next match. Or try a ready-made case:",
                    "**1.** Elige el rival y el mapa a la izquierda.  **2.** Indica la situación de la ronda que ves "
                    "en el timeout.  **3.** Lee las primeras tarjetas: qué suelen hacer, cómo responder y si ese "
                    "hábito suele repetirse el siguiente partido. O prueba un caso listo:"),
    "scenario_scout_attacker": ("{team} attacking {map} on a full buy", "{team} atacando en {map} con compra completa"),
    "scenario_scout_defender": ("{team} defending {map}", "{team} defendiendo en {map}"),
    "scenario_self": ("Self-scout: {team} on {map}", "Auto-scout: {team} en {map}"),
    "how_to_read": ("How to read this card", "Cómo leer esta tarjeta"),
    "how_to_read_body": ("- **Bars:** blue is this team in this situation, grey is every other team in the same "
                         "situation.\n- **Each card** is a habit that stands out from the league, with the round "
                         "count behind it and a counter.\n- **Evidence** says how many rounds back it up.\n"
                         "- **Repeats next match** comes from testing every team's habits against their next series "
                         "(see *Can I trust this?*).",
                         "- **Barras:** azul es este equipo en esta situación; gris, el resto de equipos en la misma "
                         "situación.\n- **Cada tarjeta** es un hábito que destaca frente a la liga, con las rondas que "
                         "lo respaldan y una respuesta.\n- **Evidencia** indica cuántas rondas lo sostienen.\n"
                         "- **Se repite el siguiente partido** sale de comprobar los hábitos de cada equipo contra su "
                         "siguiente serie (ver *¿Puedo confiar en esto?*)."),
    "map_point": ("Map point", "Punto de mapa"),
    "map_point_help": ("Either team on 12. Rounds after 24 count as overtime automatically.",
                       "Algún equipo con 12. Las rondas después de la 24 cuentan como prórroga automáticamente."),
    "view": ("View", "Vista"),
    "view_map": ("Map", "Mapa"),
    "view_replay": ("Replay", "Repetición"),
    "demo_badge": ("Hosted demo · aggregated data", "Demo online · datos agregados"),
    "demo_note": ("Hosted demo: precomputed aggregates for {n} teams (no event-level data). The date window is fixed "
                  "to each team's last 180 days, and map layers follow the buy type only. The full version runs "
                  "locally on the GRID data (see README).",
                  "Demo online: agregados precalculados de {n} equipos (sin datos por evento). El periodo es fijo, "
                  "los últimos 180 días de cada equipo, y las capas del mapa siguen solo el tipo de compra. La versión "
                  "completa corre en local con los datos de GRID (ver README)."),
    "password": ("Password", "Contraseña"),
    "login": ("Enter", "Entrar"),
    "login_hint": ("This demo is for the hackathon judges. The password is in the submission's testing instructions.",
                   "Esta demo es para los jueces del hackathon. La contraseña está en las instrucciones de prueba."),
    "wrong_password": ("Wrong password.", "Contraseña incorrecta."),
    "since_fixed": ("Window: since {d}", "Periodo: desde {d}"),
    # sidebar
    "tagline": ("What does the opponent do in *this* round situation, and will it still be true next match?",
                "¿Qué hace el rival en *esta* situación de ronda, y seguirá siendo cierto el próximo partido?"),
    "mode": ("Mode", "Modo"),
    "mode_scout": ("Scout opponent", "Scoutear rival"),
    "mode_self": ("Self-scout Cloud9", "Auto-scout Cloud9"),
    "team": ("Team", "Equipo"),
    "help_self": ("What opponents can read about Cloud9.", "Lo que los rivales pueden leer de Cloud9."),
    "help_scout": ("Teams Cloud9 has played are listed first, the ones with the most data on top.",
                   "Primero los rivales de Cloud9, con los que tienen más datos arriba."),
    "series": ("series", "series"),
    "map": ("Map", "Mapa"),
    "maps_played": ("maps played", "mapas jugados"),
    "map_pool_title": ("Map pool", "Map pool"),
    "map_pool_games": ("{n} games", "{n} partidas"),
    "map_pool_win_rate": ("Win rate {rate}", "Tasa de victorias {rate}"),
    "filter_bar": ("Analysing", "Analizando"),
    "filter_since": ("since {d}", "desde {d}"),
    "low_sample_note": ("Rows marked ⚠ have fewer than {n} rounds: treat them as a hint, not a habit.",
                        "Las filas con ⚠ tienen menos de {n} rondas: tómalas como indicio, no como hábito."),
    "map_layers_legend": ("Layers: heat = where the opening duels, utility or plants happen; lines = routes; "
                          "dots = duels and plants. Toggle them to declutter.",
                          "Capas: calor = dónde ocurren los duelos de apertura, la utilidad o las plantas; "
                          "líneas = rutas; puntos = duelos y plantas. Desactívalas para despejar el mapa."),
    "empty_action": ("Tip: widen the window with the date in the sidebar, or pick another map or side.",
                     "Consejo: amplía el periodo con la fecha de la barra lateral, o elige otro mapa o lado."),
    "see_on_map": ("See these spots on the Tactical map tab.", "Mira estos puntos en la pestaña Tactical map."),
    "tells_title": ("Early tells", "Señales tempranas"),
    "tells_note": ("In-round cues in the first 15 seconds that point to the plant site. Site habits rarely repeat "
                   "across matches; these test whether in-round cues do. Needs 6+ rounds, 65%+ and 20+ points "
                   "above their usual share of that site.",
                   "Señales dentro de la ronda, en los primeros 15 segundos, que apuntan al sitio del plante. Los "
                   "hábitos de sitio rara vez se repiten entre partidos; esto prueba si las señales de la ronda sí. "
                   "Pide 6+ rondas, 65%+ y 20+ puntos sobre su reparto habitual de ese sitio."),
    "tells_none": ("No early tell passes the filters for this team on this map in this window.",
                   "Ninguna señal temprana pasa los filtros para este equipo en este mapa y periodo."),
    "tell_utility": ("If you see {agent} {ability} from {zone} around {t}, they plant {site}",
                     "Si ves {agent} {ability} desde {zone} hacia {t}, plantan {site}"),
    "tell_duel": ("If the first duel happens in {zone} around {t}, they plant {site}",
                  "Si el primer duelo ocurre en {zone} hacia {t}, plantan {site}"),
    "tell_stat": ("{k}/{n} ({p}) · usually {b}", "{k}/{n} ({p}) · normalmente {b}"),
    "tell_counter": ("Rotate toward {site} on that cue; don't wait for the spike.",
                     "Rota hacia {site} con esa señal; no esperes al spike."),
    "p_tell": ("Early tell", "Señal temprana"),
    "p_tell_duel": ("First duel", "Primer duelo"),
    "p_tell_hover": ("{what} · plant {site} · {k}/{n}", "{what} · plante {site} · {k}/{n}"),
    "changes_title": ("What changed recently", "Qué cambió recientemente"),
    "changes_note": ("Their last 2 series on this map versus the rest of the window (8+ rounds in each part, 20+ points "
                     "of change). Recent changes may mean a new strategy or roster.",
                     "Sus últimas 2 series en este mapa frente al resto del periodo (8+ rondas en cada parte, cambio de "
                     "20+ puntos). Los cambios recientes pueden indicar una estrategia o plantilla nueva."),
    "changes_none": ("No change of 20+ points with enough rounds in the last 2 series.",
                     "Ningún cambio de 20+ puntos con rondas suficientes en las últimas 2 series."),
    "chg_new": ("New", "Nuevo"),
    "chg_dropped": ("Dropped", "Abandonado"),
    "chg_operator": ("Op bought in {k}/{n} recent rounds (was {k0}/{n0})",
                     "Op comprado en {k}/{n} rondas recientes (antes {k0}/{n0})"),
    "chg_site": ("plants on {site} in {k}/{n} recent plants (was {k0}/{n0})",
                 "planta en {site} en {k}/{n} plantes recientes (antes {k0}/{n0})"),
    "chg_retake": ("retakes {site} in {k}/{n} recent rounds (was {k0}/{n0})",
                   "retoma {site} en {k}/{n} rondas recientes (antes {k0}/{n0})"),
    "chg_utility": ("{agent} {ability} from {zone} ({k}/{n} recent, was {k0}/{n0})",
                    "{agent} {ability} desde {zone} ({k}/{n} recientes, antes {k0}/{n0})"),
    "advanced": ("Advanced", "Avanzado"),
    "compact_mode": ("60-second mode", "Modo 60 segundos"),
    "compact_help": ("Compact Timeout card: top 3 reads, no explanations.",
                     "Timeout card compacta: las 3 lecturas principales, sin explicaciones."),
    "change_case": ("Change case", "Cambiar caso"),
    "delta_pp": ("vs league", "vs liga"),
    "delta_above": ("▲ {n} points above league", "▲ {n} puntos por encima de la liga"),
    "delta_below": ("▼ {n} points below", "▼ {n} puntos por debajo"),
    "delta_same": ("= same as league", "= igual que la liga"),
    "low_data": ("low data", "pocos datos"),
    "map_pool_old_bundle": ("This demo bundle has no map-pool summary. Rebuild it with `uv run python build_demo.py`.",
                            "Este paquete demo no incluye el resumen del map pool. Vuelve a generarlo con `uv run python build_demo.py`."),
    "map_pool_empty": ("No map results in this date window.", "No hay resultados de mapas en este periodo."),
    "since": ("Use matches since", "Usar partidos desde"),
    "since_help": ("Default: the 180 days before their latest match, to follow the current roster.",
                   "Por defecto: los 180 días antes de su último partido, para seguir al roster actual."),
    "data": ("Data", "Datos"),
    "data_caption": ("{series} series · {rounds:,} team-rounds · {teams} teams · {casts:,} opening casts. "
                     "Match data provided by GRID. Callout names and coordinates from valorant-api.com. VALORANT © Riot Games.",
                     "{series} series · {rounds:,} rondas-equipo · {teams} equipos · {casts:,} habilidades iniciales. "
                     "Datos de partidos de GRID. Nombres y coordenadas de zonas de valorant-api.com. VALORANT © Riot Games."),
    # hero
    "kick_scout": ("OPPONENT SCOUTING REPORT", "INFORME DE SCOUTING DEL RIVAL"),
    "kick_self": ("SELF-SCOUT · CLOUD9", "AUTO-SCOUT · CLOUD9"),
    "chip_maps": ("{n} maps in window", "{n} mapas en el periodo"),
    "chip_record": ("Map record {w}–{l}", "Récord en el mapa {w}–{l}"),
    "chip_rounds": ("{n} team-rounds", "{n} rondas"),
    "chip_last": ("Last match {d}", "Último partido {d}"),
    # tabs
    "tab_card": ("Timeout card", "Tarjeta de timeout"),
    "tab_map": ("Tactical map", "Mapa táctico"),
    "tab_operator": ("Operator", "Operator"),
    "tab_replay": ("Round replay", "Repetición de ronda"),
    "tab_util": ("Opening utility", "Utilidad inicial"),
    "tab_matrix": ("Situation matrix", "Matriz de situaciones"),
    "tab_trust": ("Can I trust this?", "¿Puedo confiar en esto?"),
    # Operator profile
    "operator_caption": ("{team} · {map} · {side} · rounds since {since}. Buy breakdown, Operator holders, first-death impact and holder opening-duel zones.",
                         "{team} · {map} · {side} · rondas desde {since}. Compras, portadores del Operator, impacto de la primera muerte y zonas de los duelos iniciales del portador."),
    "operator_buy_section": ("Operator by buy type", "Operator por tipo de compra"),
    "operator_buy": ("Buy type", "Tipo de compra"),
    "operator_team_op_rounds": ("Team Op rounds / rounds", "Rondas con Op / rondas del equipo"),
    "operator_team_rate": ("Team Op rate", "Tasa de Op del equipo"),
    "operator_league_op_rounds": ("League Op rounds / rounds", "Rondas con Op / rondas de la liga"),
    "operator_league_rate": ("League Op rate", "Tasa de Op de la liga"),
    "operator_holders_section": ("Who holds the Operator?", "¿Quién lleva el Operator?"),
    "operator_share_note": ("A round with multiple Ops counts for each holder, so shares can add up to more than 100%.",
                             "Una ronda con varios Ops cuenta para cada portador, así que los porcentajes pueden superar el 100%."),
    "operator_player": ("Player", "Jugador"),
    "operator_round_share": ("Share of Op rounds", "Porcentaje de rondas con Op"),
    "operator_death_section": ("When the Op holder dies first", "Cuando el portador del Op muere primero"),
    "operator_death_summary": ("Op holder dies first in {rate} of known opening duels ({first}/{known}).",
                               "El portador del Op muere primero en el {rate} de los duelos iniciales conocidos ({first}/{known})."),
    "operator_outcome": ("Op holder outcome", "Resultado del portador del Op"),
    "operator_rounds": ("Rounds", "Rondas"),
    "operator_wins": ("Team wins", "Victorias del equipo"),
    "operator_team_win_rate": ("Team round win rate", "Tasa de rondas ganadas por el equipo"),
    "operator_first_death": ("Op holder dies first", "El portador del Op muere primero"),
    "operator_other_death": ("Op holder does not die first", "El portador del Op no muere primero"),
    "operator_known_note": ("Death and win rates use Op rounds with a recorded opening duel.",
                            "Las tasas de muerte y victoria usan rondas con Op y un duelo inicial registrado."),
    "operator_zones_section": ("Opening-duel zones for the Op holder", "Zonas de los duelos iniciales del portador del Op"),
    "operator_zone": ("Zone", "Zona"),
    "operator_duels_won": ("Duels won", "Duelos ganados"),
    "operator_duels_lost": ("Duels lost", "Duelos perdidos"),
    "operator_old_bundle": ("This demo bundle predates the Operator profile. Rebuild it with `uv run python build_demo.py` to populate this tab.",
                            "Este paquete demo es anterior al perfil de Operator. Vuelve a generarlo con `uv run python build_demo.py` para completar esta pestaña."),
    "operator_no_rounds": ("No rounds for this team, map, side and date window.",
                           "No hay rondas de este equipo, mapa, lado y periodo."),
    "operator_no_holders": ("No Operator holders recorded in this window.", "No hay portadores de Operator registrados en este periodo."),
    "operator_no_known": ("No Op rounds have a recorded opening duel.", "Ninguna ronda con Op tiene un duelo inicial registrado."),
    "operator_no_zones": ("No opening duels by an Op holder have a recorded zone.",
                          "Ningún duelo inicial de un portador del Op tiene una zona registrada."),
    "weapon_buy_section": ("Weapon buys", "Compras de armas"),
    "weapon_buy_weapon": ("Primary weapon", "Arma principal"),
    "weapon_buy_team_share": ("Team share of players", "Porcentaje de jugadores del equipo"),
    "weapon_buy_league_share": ("League share of players", "Porcentaje de jugadores de la liga"),
    "weapon_buy_team_snipers": ("Team rounds with 2+ snipers", "Rondas del equipo con 2+ francotiradores"),
    "weapon_buy_league_snipers": ("League rounds with 2+ snipers", "Rondas de la liga con 2+ francotiradores"),
    "weapon_buy_team_shotguns": ("Team rounds with a shotgun", "Rondas del equipo con escopeta"),
    "weapon_buy_league_shotguns": ("League rounds with a shotgun", "Rondas de la liga con escopeta"),
    "weapon_buy_old_bundle": ("Weapon inventory is missing from this cache or demo. Rebuild with `uv run python build_cache.py`, then `uv run python build_demo.py`.",
                               "Falta el inventario de armas en esta caché o demo. Vuelve a generar con `uv run python build_cache.py` y después `uv run python build_demo.py`."),
    "weapon_buy_empty": ("No primary-weapon buys recorded for this team, map, side and window.",
                         "No hay compras de armas principales registradas para este equipo, mapa, lado y periodo."),
    # card inputs
    "they_are_on": ("They are on", "Ellos están en"),
    "attack": ("Attack", "Ataque"),
    "defense": ("Defense", "Defensa"),
    "round": ("Round", "Ronda"),
    "us": ("Us", "Nosotros"),
    "their_buy": ("Their buy", "Su compra"),
    "buy_help": ("Team loadout after the buy phase. Eco < 5k, semi-eco < 10k, force < 20k, full ≥ 20k.",
                 "Valor del equipo al terminar la compra. Eco < 5k, semi-eco < 10k, force < 20k, completa ≥ 20k."),
    "their_last": ("Their last rounds", "Sus últimas rondas"),
    "pistol_round": ("Pistol round", "Ronda de pistolas"),
    "half_start": ("Half start", "Inicio de mitad"),
    "no_rounds": ("No rounds for this team on this map and side in the selected window. Move the date back.",
                  "No hay rondas de este equipo en este mapa y lado en el periodo elegido. Retrocede la fecha."),
    "widened": ("Only a few exact matches, so the card widened: **{what}** ignored. Using {n} rounds: {label}.",
                "Hay pocas rondas exactas, así que la tarjeta amplió la búsqueda: se ignoró **{what}**. "
                "Usando {n} rondas: {label}."),
    "matching": ("{n} matching rounds · {label} · league: {ln:,} rounds",
                 "{n} rondas que coinciden · {label} · liga: {ln:,} rondas"),
    "t_win": ("They win this round", "Ganan esta ronda"),
    "t_op": ("Operator chance", "Probabilidad de Operator"),
    "t_holder": ("Usual holder: {h}", "Suele llevarlo: {h}"),
    "t_noholder": ("No regular holder", "Sin portador fijo"),
    "t_fk": ("First duel won", "Primer duelo ganado"),
    "t_fk_sub": ("Median first kill at {t:.0f}s", "Primera kill mediana a los {t:.0f}s"),
    "t_plant": ("Where they plant %", "Dónde plantan %"),
    "t_plant_sub": ("Plant in {p} of rounds · median {t:.0f}s", "Plantan en el {p} de las rondas · mediana {t:.0f}s"),
    "t_retake": ("Weakest retake", "Retake más débil"),
    "t_retake_sub": ("rounds won after a plant there", "rondas ganadas tras un plante ahí"),
    "legend_team": ("Team", "Equipo"),
    "legend_league": ("League", "Liga"),
    "the_read": ("The read", "La lectura"),
    "nothing": ("Nothing here stands out from the league. Play your default and save the timeout for your own call.",
                "Nada destaca frente a la liga. Juega tu default y usa el timeout para tu propia jugada."),
    "more_reads": ("{n} more reads", "{n} lecturas más"),
    "counter": ("COUNTER", "RESPUESTA"),
    "counter_word": ("Counter", "Respuesta"),
    "sample": ("{c} · {n} rounds · {r} ({lo}–{hi})", "{c} · {n} rondas · {r} ({lo}–{hi})"),
    "next_match": ("{l}", "{l}"),
    "repeats": (" ({c:.0%} of the edge carries over)", " (se mantiene el {c:.0%} de la ventaja)"),
    "download": ("Download printable card (HTML)", "Descargar tarjeta imprimible (HTML)"),
    "conf_High": ("Strong evidence", "Evidencia sólida"), "conf_Medium": ("Some evidence", "Evidencia media"),
    "conf_Low": ("Thin evidence", "Poca evidencia"),
    # map tab
    "map_caption": ("Same situation as the Timeout card. Heat shows where things happen most. Routes are the most "
                    "common moves of one player between callouts in the first 40 s, from the time order of their "
                    "utility casts and opening duels (the feed has no continuous movement). Hover for details; drag "
                    "to pan, scroll to zoom.",
                    "Misma situación que la tarjeta de timeout. El calor muestra dónde pasa más. Las rutas son los "
                    "movimientos más comunes de un jugador entre zonas en los primeros 40 s, según el orden de su "
                    "utilidad y su primer duelo (los datos no traen el movimiento continuo). Pasa el cursor para ver "
                    "detalles; arrastra para mover, rueda para hacer zoom."),
    "heat_layer": ("Heat layer", "Capa de calor"),
    "heat_duels": ("Opening duels", "Primeros duelos"),
    "heat_util": ("Opening utility", "Utilidad inicial"),
    "heat_plants": ("Plants", "Plantes"),
    "heat_off": ("Off", "Apagado"),
    "routes": ("Routes", "Rutas"),
    "duels_plants": ("Duels & plants", "Duelos y plantes"),
    "no_situation": ("No rounds in this situation.", "No hay rondas en esta situación."),
    "top_routes": ("Top routes", "Rutas principales"),
    "few_moves": ("Not enough tracked moves.", "No hay suficientes movimientos registrados."),
    "route_line": ("{r} rounds · {s:.0%} · ~{t:.0f}s", "{r} rondas · {s:.0%} · ~{t:.0f}s"),
    "opening_duels": ("Opening duels", "Primeros duelos"),
    "duel_line": ("{k} rounds · {s:.0%} (league {l:.0%})", "{k} rondas · {s:.0%} (liga {l:.0%})"),
    # replay
    "replay_caption": ("All matching rounds replayed together, 5 seconds at a time. Blue: utility cast in that window "
                       "(faded: the previous 10 s). X: opening duel, green if they won it, red if they lost it. "
                       "Press Play.",
                       "Todas las rondas de la situación a la vez, de 5 en 5 segundos. Azul: utilidad lanzada en ese "
                       "tramo (tenue: los 10 s anteriores). X: primer duelo, verde si lo ganaron y rojo si lo "
                       "perdieron. Pulsa Play."),
    # utility tab
    "util_caption": ("Abilities cast in the first {s} s after the buy phase, by cast position (where the player stood). "
                     "Share = rounds with that cast out of the rounds they had that agent. League = other teams' "
                     "players on the same agent, map and side. Uses all buy types on this side.",
                     "Habilidades lanzadas en los primeros {s} s tras la compra, según dónde estaba el jugador. "
                     "Porcentaje = rondas con ese lanzamiento sobre las rondas en que tenían ese agente. Liga = "
                     "jugadores de otros equipos con el mismo agente, mapa y lado. Incluye todos los tipos de compra."),
    "no_util": ("No opening utility recorded in this window.", "No hay utilidad inicial registrada en este periodo."),
    "agents_on_map": ("Agents on the map", "Agentes en el mapa"),
    "util_title": ("Opening utility · {label}", "Utilidad inicial · {label}"),
    "util_note": ("Opening-utility reads have the best next-match record of any read type ({l}).",
                  "Las lecturas de utilidad inicial son las que mejor se repiten en el siguiente partido ({l})."),
    "col_agent": ("Agent", "Agente"), "col_ability": ("Ability", "Habilidad"), "col_from": ("Cast from", "Desde"),
    "col_rounds": ("Rounds", "Rondas"), "col_of": ("Of", "De"), "col_share": ("Share", "Porcentaje"),
    "col_league": ("League", "Liga"), "col_lift": ("Lift", "Diferencia"),
    # matrix
    "matrix_caption": ("Every situation at once, for match prep. Team numbers next to the league in the same "
                       "situation. Rows with fewer than 4 rounds are hidden.",
                       "Todas las situaciones a la vez, para preparar el partido. Los números del equipo junto a los "
                       "de la liga en la misma situación. Se ocultan las filas con menos de 4 rondas."),
    "side": ("Side", "Lado"),
    "split_by": ("Split by", "Dividir por"),
    "by_buy": ("Buy", "Compra"),
    "by_buy_mom": ("Buy + momentum", "Compra + racha"),
    "not_enough": ("Not enough rounds in the window.", "No hay suficientes rondas en el periodo."),
    "m_buy": ("Buy", "Compra"), "m_momentum": ("Momentum", "Racha"), "m_rounds": ("Rounds", "Rondas"),
    "m_win": ("Win %", "Victoria %"), "m_lwin": ("League win %", "Victoria liga %"), "m_op": ("Op %", "Op %"),
    "m_lop": ("League Op %", "Op liga %"), "m_fk": ("First kill %", "Primera kill %"),
    "m_plant": ("Plant %", "Plante %"), "m_retake": ("Retake win %", "Retake ganado %"),
    # trust
    "trust_intro": ("Most scouting tools show what a team did. **TIMEOUT also checks whether that kind of habit is "
                    "still there in the next match.** For every team, map and series in the corpus, we flag the "
                    "habits this app would show using only the previous 180 days, then look at the next series in "
                    "the same situation.\n\n*Carryover* is the share of the edge over the league that survives. "
                    "100% means the habit repeated exactly; 0% means the team played like the league average.",
                    "La mayoría de herramientas de scouting muestran lo que hizo un equipo. **TIMEOUT además comprueba "
                    "si ese tipo de hábito sigue ahí en el siguiente partido.** Para cada equipo, mapa y serie, "
                    "marcamos los hábitos que mostraría la app usando solo los 180 días anteriores, y luego miramos la "
                    "siguiente serie en la misma situación.\n\n*Arrastre* es la parte de la ventaja sobre la liga que "
                    "se mantiene. 100% significa que el hábito se repitió igual; 0%, que el equipo jugó como la media "
                    "de la liga."),
    "no_backtest": ("Backtest results not found. Run `uv run python build_cache.py` without `--skip-backtest`.",
                    "No se encontraron resultados del backtest. Ejecuta `uv run python build_cache.py` sin "
                    "`--skip-backtest`."),
    "c_type": ("Read type", "Tipo de lectura"), "c_flags": ("Flags tested", "Hábitos probados"),
    "c_next_rounds": ("Next-series rounds", "Rondas en la serie siguiente"),
    "c_hist": ("Last 180 days", "Últimos 180 días"), "c_next": ("Next series", "Serie siguiente"),
    "c_league": ("League", "Liga"), "c_carry": ("Carryover", "Arrastre"), "c_verdict": ("Verdict", "Veredicto"),
    "trust_meaning": ("**What this means for a coach**\n\n"
                      "- **Early tells repeat most: 52.9%, versus opening utility at 45.4% and Operator at 42.0%.** "
                      "Plan fast reactions, lineups and Op counters around them.\n"
                      "- **Site choice and first-duel spots mostly don't.** Teams vary them between matches, so treat "
                      "them as tendencies to check early in the map, not as a game plan. The card ranks reads by this "
                      "track record.",
                      "**Qué significa para un entrenador**\n\n"
                      "- **Las Early tells se repiten más: 52.9%, frente a la utilidad inicial (45.4%) y Operator "
                      "(42.0%).** Prepara respuestas rápidas, lineups y counters del Op.\n"
                      "- **El sitio elegido y la zona del primer duelo casi nunca.** Los equipos los cambian entre "
                      "partidos: tómalos como tendencias a comprobar al inicio del mapa, no como plan de juego. La "
                      "tarjeta ordena las lecturas según este historial."),
    "sanity": ("Sanity check: predicting the plant site and the Op buy",
               "Comprobación: predecir el sitio del plante y la compra del Op"),
    "real_match_title": ("Real match check", "Comprobación con partidos reales"),
    "real_match_intro": ("These are held-out matches: every read was built from the same team's previous 180 days "
                         "on that map and side, before match day. Reads and tells are hits only when a majority of "
                         "observed rounds support them; recent changes are hits when the match rate is closer to the "
                         "pre-match recent rate than to the earlier rate. Unplanted cue rounds are shown separately.",
                         "Estos partidos se reservaron para comprobar las lecturas: cada una se construyó con los 180 "
                         "días anteriores del mismo equipo, mapa y lado. Una lectura o señal cuenta como acierto solo "
                         "si la mayoría de las rondas observadas la respalda; un cambio reciente cuenta si la tasa del "
                         "partido se acerca más a la tasa reciente que a la anterior. Las señales sin plante se cuentan "
                         "por separado."),
    "real_match_empty": ("No real-match cases are available in this data source.",
                         "No hay casos de partidos reales disponibles en esta fuente."),
    "real_match_case": ("{team} vs. {opponent} · {map} · {side} · {date}",
                        "{team} vs. {opponent} · {map} · {side} · {date}"),
    "real_match_sample": ("Pre-match window: {history} team-rounds · match: {match} rounds on this side",
                          "Periodo previo: {history} rondas del equipo · partido: {match} rondas de este lado"),
    "real_prematch_reads": ("Pre-match reads", "Lecturas previas al partido"),
    "real_early_tells": ("Early tells", "Señales tempranas"),
    "real_recent_changes": ("What changed", "Qué cambió"),
    "real_no_reads": ("No read passed the app's filters.", "Ninguna lectura pasó los filtros de la app."),
    "real_no_tells": ("No early tell passed the app's filters.",
                      "Ninguna señal temprana pasó los filtros de la app."),
    "real_no_changes": ("No recent-change item passed the app's filters.",
                        "Ningún cambio reciente pasó los filtros de la app."),
    "real_read_result": ("Match result: {status} · {hits}/{rounds} observed rounds",
                         "Resultado en el partido: {status} · {hits}/{rounds} rondas observadas"),
    "real_cue_utility": ("{agent} {ability} from {zone}", "{agent} {ability} desde {zone}"),
    "real_cue_duel": ("opening duel in {zone}", "primer duelo en {zone}"),
    "real_tell_result": ("{cue} predicted {site} ({k}/{n_cue}, {rate} pre-match). Match: {status}; "
                         "{hits}/{planted_rounds} planted cue rounds, cue rounds without a plant: {unplanted}.",
                         "{cue} apuntaba a {site} ({k}/{n_cue}, {rate} antes del partido). Partido: {status}; "
                         "{hits}/{planted_rounds} rondas con señal y plante; señales sin plante: {unplanted}."),
    "real_change_result": ("{direction}: {label} · recent {recent}; earlier {prior}. Match: {status} · "
                           "{hits}/{rounds} ({rate}).",
                           "{direction}: {label} · reciente {recent}; anterior {prior}. Partido: {status} · "
                           "{hits}/{rounds} ({rate})."),
    "real_change_site": ("{kind} on {site}", "{kind} en {site}"),
    "real_change_utility": ("{agent} {ability} from {zone}", "{agent} {ability} desde {zone}"),
    "real_new": ("New", "Nuevo"),
    "real_dropped": ("Dropped", "Abandonado"),
    "real_hit": ("hit", "acierto"),
    "real_miss": ("miss", "fallo"),
    "real_not_observed": ("not observed", "no observado"),
    # plots
    "p_duel_won": ("Opening duel won", "Primer duelo ganado"),
    "p_duel_lost": ("Opening duel lost", "Primer duelo perdido"),
    "p_their_plant": ("Their plant", "Su plante"),
    "p_enemy_plant": ("Enemy plant", "Plante rival"),
    "p_plant_hover": ("Plant {site} at {t:.0f}s · {res}", "Plante {site} a los {t:.0f}s · {res}"),
    "p_won": ("won", "ganada"), "p_lost": ("lost", "perdida"),
    "p_routes": ("Probable routes", "Rutas probables"),
    "p_route_hover": ("{a} › {b}<br>{r} rounds ({s:.0%}) · arrives ~{t:.0f}s",
                      "{a} › {b}<br>{r} rondas ({s:.0%}) · llega ~{t:.0f}s"),
    "p_earlier": ("Earlier utility", "Utilidad anterior"),
    "p_cast": ("Utility cast", "Utilidad lanzada"),
    "p_duel": ("Opening duel", "Primer duelo"),
    "p_play": ("Play", "Play"), "p_pause": ("Pause", "Pausa"),
    "p_time": ("Round time: ", "Tiempo de ronda: "),
    "p_hist": ("Flagged habit, last 180 days", "Hábito marcado, últimos 180 días"),
    "p_next": ("Same habit, next series", "Mismo hábito, serie siguiente"),
    "p_league": ("League rate", "Media de la liga"),
    # report
    "r_title": ("Timeout Card", "Tarjeta de timeout"),
    "r_sub": ("{label} · {n} matching rounds · generated {d}", "{label} · {n} rondas · generada el {d}"),
    "r_widened": ("Too few rounds, so the situation was widened: {w}.",
                  "Pocas rondas, así que se amplió la situación: {w}."),
    "r_none": ("No habit in this situation stands out from the league. Play your default.",
               "Ningún hábito destaca frente a la liga en esta situación. Juega tu default."),
    "r_track": ("{c} · {t}", "{c} · {t}"),
    "r_footer": ("C9 TIMEOUT · Match data provided by GRID (Sky's The Limit 2026 hackathon license; aggregate output "
                 "only). Rates are team rounds in this situation; league = every other team in the same situation.",
                 "C9 TIMEOUT · Datos de partidos de GRID (licencia del hackathon Sky's The Limit 2026; solo resultados "
                 "agregados). Los porcentajes son rondas del equipo en esta situación; liga = el resto de equipos en "
                 "la misma situación."),
    "r_rounds": ("Rounds", "Rondas"),
}

KIND_LABELS = {
    "tell": ("Early tell", "Señal temprana"),
    "site": ("Site choice", "Elección de sitio"),
    "tempo": ("Execute tempo", "Ritmo de ejecución"),
    "contact": ("First-duel location", "Zona del primer duelo"),
    "operator": ("Operator buy", "Compra de Operator"),
    "fold": ("Losing after the first death", "Perder tras la primera muerte"),
    "danger": ("Round win rate in the situation", "Victorias de ronda en la situación"),
    "utility": ("Opening utility", "Utilidad inicial"),
    "retake": ("Losing after a plant", "Derrotas tras una plantación"),
}

KIND_TAGS = {
    "utility": ("UTILITY", "UTILIDAD"), "operator": ("OPERATOR", "OPERATOR"), "site": ("SITE", "SITIO"),
    "tempo": ("TEMPO", "RITMO"), "tell": ("EARLY TELL", "SEÑAL TEMPRANA"), "retake": ("RETAKE", "RETAKE"), "contact": ("FIRST DUEL", "PRIMER DUELO"),
    "fold": ("MOMENTUM", "RACHA"), "danger": ("DANGER", "PELIGRO"), "weak": ("WEAK SPOT", "PUNTO DÉBIL"),
}

TRUST = {
    "holds": ("Usually repeats next match", "Suele repetirse el siguiente partido"),
    "partly": ("Sometimes repeats next match", "A veces se repite el siguiente partido"),
    "rarely": ("Rarely repeats next match", "Rara vez se repite el siguiente partido"),
    "untested": ("Not tested yet", "Aún sin probar"),
}

# (headline, evidence, counter) per read template.
READS = {
    "site": {
        "en": ("They go {site}", "{k}/{n} plants on {site} ({share}; league {base})",
               "Shade your setup toward {site}: an extra player or early rotate on first {site} contact. "
               "Keep retake utility for {site}; {others} is the lower-risk gamble."),
        "es": ("Van a {site}", "{k}/{n} plantes en {site} ({share}; liga {base})",
               "Carga tu defensa hacia {site}: un jugador extra o rotación temprana al primer contacto en {site}. "
               "Guarda utilidad de retake para {site}; {others} es la apuesta de menos riesgo."),
    },
    "tempo_fast": {
        "en": ("Fast executes", "Spike down before 0:40 in {k}/{n} plants ({share}; league {base}); median plant at {t}s",
               "Don't play for late info. Hold utility for the first 20 seconds and stack contact on entry."),
        "es": ("Ejecuciones rápidas",
               "Spike plantada antes de 0:40 en {k}/{n} plantes ({share}; liga {base}); plante mediano a los {t}s",
               "No juegues a la info tardía. Guarda utilidad para los primeros 20 segundos y acumula gente en el "
               "contacto de entrada."),
    },
    "tempo_slow": {
        "en": ("Slow, default-heavy rounds",
               "Plants after 0:40 in {k}/{n} rounds ({share}; league {base}); median plant at {t}s",
               "Use early info utility and take map control yourself; their late hit gives you time to rotate."),
        "es": ("Rondas lentas, de default",
               "Plantes después de 0:40 en {k}/{n} rondas ({share}; liga {base}); plante mediano a los {t}s",
               "Usa utilidad de información temprano y toma tú el control del mapa; su ataque tardío te da tiempo "
               "para rotar."),
    },
    "retake": {
        "en": ("Weak {site} retake", "Won {w}/{k} rounds after a {site} plant ({rate}; league {base})",
               "Commit to {site}: get the plant down and play post-plant crossfires and lineups."),
        "es": ("Retake débil en {site}", "Ganaron {w}/{k} rondas tras un plante en {site} ({rate}; liga {base})",
               "Ve a {site}: planta y juega el post-plante con fuegos cruzados y lineups."),
    },
    "op_yes": {
        "en": ("Operator likely ({holder})", "Op bought in {k}/{n} rounds ({share}; league {base}).{where}",
               "Don't dry-peek long angles. Flash or smoke the Op angle before you swing; trading the Op player "
               "first breaks their setup{died}"),
        "es": ("Operator probable ({holder})", "Compraron Op en {k}/{n} rondas ({share}; liga {base}).{where}",
               "No hagas peeks secos a ángulos largos. Flashea o smokea el ángulo del Op antes de salir; tradear "
               "primero al jugador del Op rompe su setup{died}"),
    },
    "op_where": {"en": " Their {holder} usually takes first contact at {zone}.",
                 "es": " Su {holder} suele tomar el primer contacto en {zone}."},
    "op_died": {"en": " (the Op died first in {died} of their Op rounds).",
                "es": " (el Op murió primero en el {died} de sus rondas con Op)."},
    "op_no": {
        "en": ("No Operator here", "Op bought in {k}/{n} rounds ({share}; league {base})",
               "Long angles are safer than usual: rifles can contest them with standard peeks."),
        "es": ("Sin Operator aquí", "Compraron Op en {k}/{n} rondas ({share}; liga {base})",
               "Los ángulos largos son más seguros de lo normal: con rifle se pueden pelear con peeks estándar."),
    },
    "contact": {
        "en": ("First duel at {zone}",
               "Their opening duel happens at {zone} in {k}/{n} rounds ({share}; league {base}), around {t}s into "
               "the round",
               "Pre-set a crossfire or utility on {zone} before {pre}s; don't give them the first trade there for free."),
        "es": ("Primer duelo en {zone}",
               "Su primer duelo ocurre en {zone} en {k}/{n} rondas ({share}; liga {base}), hacia los {t}s de ronda",
               "Prepara un fuego cruzado o utilidad en {zone} antes de los {pre}s; no les regales el primer trade ahí."),
    },
    "fold": {
        "en": ("Fold after losing the first duel",
               "Without the first kill they win only {r} of rounds (league {base}); with it, {with_}",
               "Invest utility in winning the opening fight. One early pick decides most of these rounds."),
        "es": ("Se caen tras perder el primer duelo",
               "Sin la primera kill ganan solo el {r} de las rondas (liga {base}); con ella, el {with_}",
               "Invierte utilidad en ganar la pelea inicial. Una baja temprana decide la mayoría de estas rondas."),
    },
    "danger": {
        "en": ("They over-perform here", "Won {k}/{n} rounds in this situation ({w}; league {lw})",
               "Respect it: no hero peeks, trade in pairs, take the fights they are forced into."),
        "es": ("Rinden por encima aquí", "Ganaron {k}/{n} rondas en esta situación ({w}; liga {lw})",
               "Respétalo: nada de peeks heroicos, tradea en parejas y toma las peleas a las que ellos están obligados."),
    },
    "weak": {
        "en": ("They under-perform here", "Won {k}/{n} rounds in this situation ({w}; league {lw})",
               "Play your standard round with confidence; this is a spot to take, not to gamble on."),
        "es": ("Rinden por debajo aquí", "Ganaron {k}/{n} rondas en esta situación ({w}; liga {lw})",
               "Juega tu ronda estándar con confianza; es un spot para ganar, no para arriesgar."),
    },
    "utility": {
        "en": ("{agent} {ability} from {zone}",
               "Cast from {zone} in the first {secs}s in {k}/{n} of their {agent} rounds ({share}; other {agent} "
               "players {base})",
               "The {agent} player stands in {zone} early: pre-aim or punish the cast position, and plan your entry "
               "around that utility."),
        "es": ("{agent}: {ability} desde {zone}",
               "Lanzada desde {zone} en los primeros {secs}s en {k}/{n} de sus rondas con {agent} ({share}; otros "
               "jugadores de {agent} {base})",
               "El jugador de {agent} se coloca en {zone} al inicio: preapunta o castiga esa posición y planea tu "
               "entrada alrededor de esa utilidad."),
    },
}


def _i(lang: str) -> int:
    return 1 if lang == "es" else 0


def t(lang: str, key: str, **kw) -> str:
    text = UI[key][_i(lang)]
    return text.format(**kw) if kw else text


def val(lang: str, value: str | None) -> str:
    if value is None:
        return ""
    return VALUES.get(lang, {}).get(value, value)


def kind_label(lang: str, kind: str) -> str:
    return KIND_LABELS.get(kind, (kind, kind))[_i(lang)]


def kind_tag(lang: str, kind: str) -> str:
    return KIND_TAGS.get(kind, (kind.upper(), kind.upper()))[_i(lang)]


def trust_text(lang: str, key: str) -> str:
    return TRUST[key][_i(lang)]


def read_text(lang: str, template: str, params: dict) -> tuple[str, str, str]:
    lang = lang if lang in ("en", "es") else "en"
    p = dict(params)
    if template == "op_yes":
        p["where"] = READS["op_where"][lang].format(**p) if p.get("zone") else ""
        p["died"] = READS["op_died"][lang].format(**p) if p.get("died") else "."
    h, e, c = READS[template][lang]
    if template == "utility" and p.get("ability_id"):
        from .abilities import counter_text

        c = counter_text(lang, p["ability_id"], "", **p)
        return h.format(**p), e.format(**p), c
    return h.format(**p), e.format(**p), c.format(**p)
