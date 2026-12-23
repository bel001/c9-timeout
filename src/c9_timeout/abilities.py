"""What each ability does tactically, so utility reads get a counter that fits the ability."""

from __future__ import annotations

ROLE_OF = {
    "smoke": ["cyber-cage", "nebula-dissipate", "sky-smoke", "dark-cover", "cloudburst", "ruse", "poison-cloud", "cove", "waveform"],
    "wall": ["shear", "toxic-screen", "high-tide", "barrier-mesh", "barrier-orb", "cascade"],
    "flash": ["flashpoint", "flash-drive", "paranoia", "curveball", "leer", "guiding-light", "dizzy", "blindside",
              "storm-surge", "saturate", "arc-rose", "m-pulse"],
    "concuss": ["aftershock", "fault-line", "seize", "nova-pulse", "mosh-pit", "undercut", "gravnet", "chokehold",
                "harmonize"],
    "recon": ["recon-bolt", "owl-drone", "haunt", "prowler", "trailblazer", "spycam", "zero-point", "stealth-drone",
              "sonic-sensor", "wingman", "alarmbot", "turret", "trapwire", "interceptor"],
    "damage": ["incendiary", "snake-bite", "nanoswarm", "paint-shells", "boom-bot", "hot-hands", "blaze",
               "frag-ment", "shock-bolt", "special-delivery", "guided-salvo", "razorvine", "slow-orb", "gravity-well",
               "crosscut"],
    "entry": ["tailwind", "updraft", "blast-pack", "high-gear", "fast-lane", "relay-bolt", "shrouded-step",
              "gatecrash", "fakeout", "light-speed", "refract", "rendezvous", "headhunter",
              "double-tap", "contingency", "devour", "meddle", "pick-me-up", "stim-beacon", "regrowth",
              "healing-orb", "trademark"],
    "ultimate": ["rolling-thunder", "orbital-strike", "tour-de-force", "not-dead-yet", "neural-theft", "annihilation",
                 "nightfall", "thrash", "reckoning", "kill-contract", "null-cmd", "lockdown", "bassquake",
                 "from-the-shadows", "showstopper", "resurrection", "seekers", "hunter's-fury", "armageddon",
                 "viper's-pit", "steel-garden", "convergent-paths", "dimensional-drift"],
}

_ABILITY_ROLE = {}
for role, names in ROLE_OF.items():
    for name in names:
        _ABILITY_ROLE.setdefault(name, role)


def role(ability: str, slot: str = "") -> str:
    if slot == "ULTIMATE":
        return "ultimate"
    return _ABILITY_ROLE.get(ability, "other")


# Counter text per role, {agent} {ability} {zone} {t} available. (en, es)
COUNTERS = {
    "smoke": (
        "The {agent} player smokes from {zone} early. Take or contest that space before the smoke goes up, and plan your "
        "first fight on the smoke's edge instead of through it.",
        "El jugador de {agent} smokea desde {zone} al inicio. Toma o pelea ese espacio antes de que suba el humo, y planea tu "
        "primera pelea en el borde del humo, no a través de él.",
    ),
    "wall": (
        "The {agent} player walls from {zone}. Decide your cut or rotation before the wall lands, and pre-aim the gaps "
        "they cross through.",
        "El jugador de {agent} pone muro desde {zone}. Decide tu corte o rotación antes de que caiga el muro, y preapunta los "
        "huecos por donde cruzan.",
    ),
    "flash": (
        "The {agent} player flashes from {zone} early. Hold off-angles that face away from that flash, and trade the first "
        "player who swings behind it.",
        "El jugador de {agent} flashea desde {zone} al inicio. Juega ángulos que den la espalda a esa flash y tradea al primero "
        "que entre detrás de ella.",
    ),
    "concuss": (
        "The {agent} player uses {ability} from {zone} to move you off angles. Don't stack on the spot it hits; hold a "
        "deeper position and re-peek once the effect ends.",
        "El jugador de {agent} usa {ability} desde {zone} para sacarte de los ángulos. No te amontones donde impacta; juega más "
        "atrás y vuelve a asomar cuando pase el efecto.",
    ),
    "recon": (
        "The {agent} player gathers info with {ability} from {zone}. Shoot or dodge it and stay out of its line of sight; "
        "a wasted recon forces them to play blind.",
        "El jugador de {agent} busca información con {ability} desde {zone}. Dispárala o esquívala y sal de su línea de visión; "
        "si falla, juegan a ciegas.",
    ),
    "damage": (
        "The {agent} player throws {ability} from {zone} to clear a spot. Don't hold the default it clears; bait it out, "
        "then retake the angle once it burns out.",
        "El jugador de {agent} lanza {ability} desde {zone} para limpiar una posición. No te quedes en el default que limpia; "
        "hazla gastar y vuelve al ángulo cuando termine.",
    ),
    "entry": (
        "The {agent} player uses {ability} around {zone} early, a sign of aggression there. Hold a tight crossfire on that "
        "route and trade the entry instantly.",
        "El jugador de {agent} usa {ability} cerca de {zone} al inicio, señal de agresividad por ahí. Prepara un fuego cruzado "
        "cerrado en esa ruta y tradea la entrada al instante.",
    ),
    "ultimate": (
        "The {agent} player opens with the ultimate from {zone}. Track their ult points and play for time when it is ready.",
        "El jugador de {agent} abre con la definitiva desde {zone}. Controla sus puntos de ulti y juega a ganar tiempo cuando "
        "la tenga.",
    ),
    "other": (
        "The {agent} player stands in {zone} early to use {ability}. Pre-aim or punish that position, and plan your entry "
        "around that utility.",
        "El jugador de {agent} se coloca en {zone} al inicio para usar {ability}. Preapunta o castiga esa posición y planea tu "
        "entrada alrededor de esa utilidad.",
    ),
}


def counter_text(lang: str, ability_key: str, slot: str, /, **kw) -> str:
    text = COUNTERS[role(ability_key, slot)][1 if lang == "es" else 0]
    return text.format(**kw)
