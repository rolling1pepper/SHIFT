"""Ability id -> agent and category. Ids are the ones used by the GRID feed."""

CATEGORIES = ("trap", "recon", "smoke", "stall", "flash", "damage", "mobility", "heal", "other", "ultimate")

_TABLE = {
    "astra": "stars:other gravity-well:stall nova-pulse:stall",
    "breach": "aftershock:damage flashpoint:flash fault-line:stall rolling-thunder:ultimate",
    "brimstone": "sky-smoke:smoke incendiary:stall stim-beacon:other orbital-strike:ultimate",
    "chamber": "trademark:trap rendezvous:mobility headhunter:other tour-de-force:ultimate",
    "clove": "ruse:smoke meddle:stall pick-me-up:heal not-dead-yet:ultimate",
    "cypher": "trapwire:trap spycam:recon cyber-cage:trap neural-theft:ultimate",
    "deadlock": "sonic-sensor:trap barrier-mesh:stall gravnet:stall annihilation:ultimate",
    "fade": "haunt:recon prowler:recon seize:stall nightfall:ultimate",
    "gekko": "dizzy:flash wingman:other mosh-pit:stall thrash:ultimate",
    "harbor": "cascade:smoke cove:smoke high-tide:smoke storm-surge:stall reckoning:ultimate",
    "iso": "undercut:other double-tap:other contingency:other kill-contract:ultimate",
    "jett": "cloudburst:smoke tailwind:mobility updraft:mobility",
    "kay/o": "zero-point:recon flash-drive:flash frag-ment:stall null-cmd:ultimate",
    "killjoy": "alarmbot:trap turret:trap nanoswarm:trap lockdown:ultimate",
    "miks": "harmonize:other m-pulse:other waveform:other bassquake:ultimate",
    "neon": "fast-lane:mobility relay-bolt:stall high-gear:mobility",
    "omen": "dark-cover:smoke shrouded-step:mobility paranoia:flash from-the-shadows:ultimate",
    "phoenix": "blaze:smoke hot-hands:stall curveball:flash",
    "raze": "boom-bot:recon paint-shells:damage blast-pack:mobility showstopper:ultimate",
    "reyna": "leer:flash devour:heal",
    "sage": "barrier-orb:stall slow-orb:stall healing-orb:heal resurrection:ultimate",
    "skye": "guiding-light:flash trailblazer:recon regrowth:heal seekers:ultimate",
    "sova": "recon-bolt:recon owl-drone:recon shock-bolt:damage hunter's-fury:ultimate",
    "tejo": "stealth-drone:recon special-delivery:stall guided-salvo:damage armageddon:ultimate",
    "veto": "crosscut:other chokehold:other interceptor:other",
    "viper": "poison-cloud:trap toxic-screen:smoke snake-bite:stall viper's-pit:ultimate",
    "vyse": "razorvine:trap shear:trap arc-rose:flash steel-garden:ultimate",
    "waylay": "saturate:stall light-speed:mobility refract:mobility convergent-paths:ultimate",
    "yoru": "fakeout:other blindside:flash gatecrash:mobility dimensional-drift:ultimate",
}

ABILITIES = {}
for _agent, _items in _TABLE.items():
    for _item in _items.split():
        _id, _category = _item.rsplit(":", 1)
        _label = " ".join(word.capitalize() for word in _id.split("-"))
        ABILITIES[_id] = {"agent": _agent, "category": _category, "label": _label}

# Events that are not a placement or a cast.
IGNORED = {"nebula-dissipate"}

# Defensive utility that forms a round's setup (docs/FINDINGS.md, section 4).
SETUP_ABILITIES = {"trapwire", "spycam", "turret", "alarmbot", "nanoswarm", "trademark", "sonic-sensor",
                   "razorvine", "shear", "cyber-cage", "poison-cloud"}
