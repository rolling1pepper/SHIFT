"""Ability id -> agent, placement and function. Ids are the ones used by the GRID feed.

placement  placeable  stays on the map, armed or waiting for a trigger or a re-activation
           thrown     launched, sent forward or cast at a distance, acts at once or after a short delay
           self       acts on the caster or an ally: movement, healing, buffs, personal weapons
function   trap       triggers by itself on an enemy
           recon      gives information on enemies
           smoke      blocks vision
           stall      slows, concusses, detains, suppresses, decays or blocks the way
           flash      blinds or nearsights
           damage     mainly deals damage
           None       none of these (written as "-" below)
When an ability does several things, the first effect in the official description decides.
"""

PLACEMENTS = ("placeable", "thrown", "self")
FUNCTIONS = ("trap", "recon", "smoke", "stall", "flash", "damage")

_TABLE = {
    "astra": "stars:thrown:- gravity-well:thrown:stall nova-pulse:thrown:stall",
    "breach": "aftershock:thrown:damage flashpoint:thrown:flash fault-line:thrown:stall rolling-thunder:thrown:stall",
    "brimstone": "sky-smoke:thrown:smoke incendiary:thrown:damage stim-beacon:thrown:- orbital-strike:thrown:damage",
    "chamber": "trademark:placeable:trap rendezvous:placeable:- headhunter:self:damage tour-de-force:self:damage",
    "clove": "ruse:thrown:smoke meddle:thrown:stall pick-me-up:self:- not-dead-yet:self:-",
    "cypher": "trapwire:placeable:trap spycam:placeable:recon cyber-cage:placeable:smoke neural-theft:self:recon",
    "deadlock": "sonic-sensor:placeable:trap barrier-mesh:thrown:stall gravnet:thrown:stall annihilation:thrown:stall",
    "fade": "haunt:thrown:recon prowler:thrown:flash seize:thrown:stall nightfall:thrown:recon",
    "gekko": "dizzy:thrown:flash wingman:thrown:stall mosh-pit:thrown:damage thrash:thrown:stall",
    "harbor": "cascade:thrown:smoke cove:thrown:smoke high-tide:thrown:smoke storm-surge:thrown:flash "
              "reckoning:thrown:smoke",
    "iso": "undercut:thrown:stall double-tap:self:- contingency:thrown:smoke kill-contract:thrown:-",
    "jett": "cloudburst:thrown:smoke tailwind:self:- updraft:self:-",
    "kay/o": "zero-point:thrown:stall flash-drive:thrown:flash frag-ment:thrown:damage null-cmd:self:stall",
    "killjoy": "alarmbot:placeable:trap turret:placeable:recon nanoswarm:placeable:damage lockdown:placeable:stall",
    "miks": "harmonize:self:- m-pulse:thrown:stall waveform:thrown:smoke bassquake:thrown:stall",
    "neon": "fast-lane:thrown:smoke relay-bolt:thrown:stall high-gear:self:-",
    "omen": "dark-cover:thrown:smoke shrouded-step:self:- paranoia:thrown:flash from-the-shadows:self:-",
    "phoenix": "blaze:thrown:smoke hot-hands:thrown:damage curveball:thrown:flash",
    "raze": "boom-bot:thrown:damage paint-shells:thrown:damage blast-pack:thrown:damage showstopper:thrown:damage",
    "reyna": "leer:thrown:flash devour:self:-",
    "sage": "barrier-orb:placeable:stall slow-orb:thrown:stall healing-orb:self:- resurrection:self:-",
    "skye": "guiding-light:thrown:flash trailblazer:thrown:stall regrowth:self:- seekers:thrown:flash",
    "sova": "recon-bolt:thrown:recon owl-drone:thrown:recon shock-bolt:thrown:damage hunter's-fury:thrown:damage",
    "tejo": "stealth-drone:thrown:recon special-delivery:thrown:stall guided-salvo:thrown:damage "
            "armageddon:thrown:damage",
    "veto": "crosscut:placeable:- chokehold:placeable:trap interceptor:placeable:-",
    "viper": "poison-cloud:placeable:smoke toxic-screen:placeable:smoke snake-bite:thrown:damage "
             "viper's-pit:placeable:smoke",
    "vyse": "razorvine:placeable:stall shear:placeable:trap arc-rose:placeable:flash steel-garden:placeable:stall",
    "waylay": "saturate:thrown:stall light-speed:self:- refract:self:- convergent-paths:thrown:stall",
    "yoru": "fakeout:thrown:flash blindside:thrown:flash gatecrash:thrown:- dimensional-drift:self:-",
}

ABILITIES = {}
for _agent, _items in _TABLE.items():
    for _item in _items.split():
        _id, _placement, _function = _item.split(":")
        ABILITIES[_id] = {"agent": _agent, "label": " ".join(w.capitalize() for w in _id.split("-")),
                          "placement": _placement, "function": None if _function == "-" else _function}

# Events that are not a placement or a cast.
IGNORED = {"nebula-dissipate"}


def is_placeable(ability):
    return ABILITIES[ability]["placement"] == "placeable"
