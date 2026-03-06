from __future__ import annotations
import random
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Dict, List, Optional

# ----------------------------
# BIOMES
# ----------------------------
BIOMES: Dict[str, dict] = {
    "Crash Site Core": {
        "motifs": ["shattered hull plates", "smoldering insulation", "half-buried conduits", "twisted landing struts"],
        "hazards": ["arc-flash pocket", "fuel mist ignition", "structural collapse", "sensor ghosting"],
        "entities": ["scavenger crawler", "glitching survey drone", "nesting ash-worm", "feral micro-swarm"],
        "resources": ["alloy struts", "sealed rations", "nav-data shard", "coolant canister"],
        "signals": ["distress ping loop", "blackbox chirp", "beacon stutter", "autopilot whisper"],
    },
    "Ember Dunes": {
        "motifs": ["glass-sand dunes", "ember drift", "heat mirage bands", "charred basalt ribs"],
        "hazards": ["thermal surge", "static sandstorm", "sink-drift", "heat bloom delirium"],
        "entities": ["ridgebeast juvenile", "emberwing swarm", "glassback lizard", "sandburrow hunter"],
        "resources": ["silica plates", "heatproof resin", "solar filament", "water condensate"],
        "signals": ["refracted SOS", "horizon flare code", "ghost beacon", "carrier tone"],
    },
    "Glimmer Marsh": {
        "motifs": ["glowing reeds", "blue-green fog", "black water slick", "soft ground that pulls"],
        "hazards": ["spore cloud", "bog suction", "toxic bloom", "low-vis misstep"],
        "entities": ["mossback grazer", "lantern-midge swarm", "reedstalker", "quiet leech-colony"],
        "resources": ["filter pulp", "antitoxin sap", "conductive algae", "fresh water seam"],
        "signals": ["pulse-light pattern", "subsurface hum", "slow sonar knock", "singing tone"],
    },
    "Ironwood Canopy": {
        "motifs": ["ironbark trunks", "canopy bridges", "high wind lanes", "shadowed understory"],
        "hazards": ["fall-shear gust", "needle-hail", "bioelectric vine", "predator silence"],
        "entities": ["canopy swarm", "branch-stalker", "thornbeak sentinel", "sling-vine snare"],
        "resources": ["resin bundles", "fibercord", "sap batteries", "rare seedpod"],
        "signals": ["relay ping", "leafborne whisper", "snagged drone beacon", "high chirp"],
    },
    "Frostglass Expanse": {
        "motifs": ["crystal ridges", "whiteout corridors", "ice that rings", "frozen drift lines"],
        "hazards": ["flash freeze", "brittle footing", "whiteout drift", "crystal resonance"],
        "entities": ["frostcrawler", "mirror-wolf", "shardwing", "quiet burrower"],
        "resources": ["thermal gel", "cryo-seal tape", "insulated plating", "clear ice water"],
        "signals": ["clean carrier tone", "beacon through snow", "faint harmonic", "static lullaby"],
    },
    "Obsidian Rift": {
        "motifs": ["black rock knives", "steam vents", "glow-lines in stone", "pressure cracks"],
        "hazards": ["vent blast", "rockslide", "toxic steam", "magnetic interference"],
        "entities": ["rift prowler", "slag-shelled brute", "vent skitter", "heat-lurker"],
        "resources": ["basalt shards", "pressure seals", "rare mineral core", "heat sink plates"],
        "signals": ["deep pulse knock", "vent-whistle code", "buried beacon", "subharmonic ping"],
    },
}

# ----------------------------
# SUIT PACKS (console tone)
# ----------------------------
SUIT_PACKS: Dict[str, dict] = {
    "Spades": {
        "category": "HAZARD / COMBAT",
        "openers": [
            "CONTACT WARNING. Threat signature resolves late.",
            "PROXIMITY ALERT. Terrain integrity dropping in pulses.",
            "HOSTILE READOUT. Movement detected where there should be none.",
            "ANOMALY SPIKE. Heat-map contradicts visual feed.",
        ],
        "verbs": ["surges", "ambushes", "breaches", "stalks", "erupts", "locks-on"],
        "twists": [
            "Sensors are lagging by 2 seconds.",
            "Threat is protecting a resource node.",
            "Coreframe heat rising — stability trending down.",
            "It retreats… then returns smarter.",
            "Environmental pressure is doing half the damage.",
        ],
        "stakes": [
            "RECOMMENDATION: +1d3 THREAT.",
            "RECOMMENDATION: +1 MALFUNCTION unless you burn 1 card from hand.",
            "RECOMMENDATION: -1 STABILITY unless you Divert Power this scene.",
            "RECOMMENDATION: if Escape fails, enemy gets a free strike.",
        ],
        "choices": [
            "ENGAGE: roll 1d20 + ♥ Tier vs Threat Level.",
            "EVADE: attempt Escape Roll (once per combat).",
            "HARDEN: burn 1 ♠ from hand to cancel first strike.",
            "REROUTE: Divert Power for +2 on next check (this scene).",
        ],
        "rewards": [
            "SALVAGE: draw 1 card.",
            "CLEAR: remove 1 DELAY Token (if resolved clean).",
            "STABILIZE: regain 3 HP (safe line).",
            "MARK: add location to Discovery Table.",
        ],
    },
    "Hearts": {
        "category": "VITAL / NPC / RECOVERY",
        "openers": [
            "LIFE SIGNATURE. Not hostile. Not stable.",
            "SOFT SIGNAL. Something wants to be found.",
            "RECOVERY WINDOW. The planet offers a rare kindness.",
            "HEARTLINE PING. Systems interpret it as help.",
        ],
        "verbs": ["appears", "signals", "offers", "guides", "waits", "returns"],
        "twists": [
            "It recognizes your mech silhouette.",
            "It’s terrified of something nearby.",
            "It carries nav-data fragments.",
            "This is patience, not power.",
            "Helping costs time; skipping costs later.",
        ],
        "stakes": [
            "RECOMMENDATION: heal 3–8 HP.",
            "RECOMMENDATION: clear 1 MALFUNCTION or 1 DELAY (choose).",
            "RECOMMENDATION: if you rush, +1 THREAT.",
            "RECOMMENDATION: next Hearts scene gets +2 (Bond).",
        ],
        "choices": [
            "ASSIST: spend time, take the recovery reward.",
            "LISTEN: roll 1d20; on 11+, gain nav-data (draw 1).",
            "TRADE: burn 1 card to choose your reward.",
            "MOVE ON: accept a small penalty, keep momentum.",
        ],
        "rewards": [
            "DRAW: gain 1 card (nav-data / supplies).",
            "CLEAR: remove 1 Token (DELAY or MALFUNCTION).",
            "SAFE ROUTE: ignore next hazard modifier.",
            "UPLIFT: +2 to next non-combat check.",
        ],
    },
    "Clubs": {
        "category": "SYSTEMS / TOOLS / FABRICATION",
        "openers": [
            "SYSTEM OPPORTUNITY. Fabrication potential detected.",
            "TOOLCHAIN FOUND. Ugly—but functional.",
            "REPAIR WINDOW. Fix… or worsen.",
            "MODULE COMPATIBILITY. One slot demands attention.",
        ],
        "verbs": ["unlocks", "assembles", "calibrates", "rewires", "repairs", "overclocks"],
        "twists": [
            "It demands a sacrifice: burn 1 card.",
            "Only works if polarity is matched.",
            "Auto-install routine tries something risky.",
            "Boost now, pay later: +1 DELAY after biome.",
            "Compatible with one stack only. Choose.",
        ],
        "stakes": [
            "RECOMMENDATION: +2 on next check this biome.",
            "RECOMMENDATION: install TEMP module effect (discard after biome).",
            "RECOMMENDATION: fail state = +1 MALFUNCTION.",
            "RECOMMENDATION: spend 1 Burn Capacity to stabilize (optional).",
        ],
        "choices": [
            "INSTALL NOW: roll for stronger payoff.",
            "PATCH SAFE: smaller payoff, reduced risk.",
            "SALVAGE: draw 1 card instead of installing.",
            "LEAVE: no gain, no risk.",
        ],
        "rewards": [
            "SEARCH: look at top 3 cards, keep 1, shuffle rest.",
            "DRAW: gain 1 card.",
            "CLEAR: remove 1 DELAY Token (if risky line succeeds).",
            "BUFF: +2 to next craft/repair check.",
        ],
    },
    "Diamonds": {
        "category": "RESOURCES / NAV / DISCOVERY",
        "openers": [
            "NAV SOLUTION. Pattern emerges from the noise.",
            "RESOURCE TRACE. Something valuable nearby.",
            "DISCOVERY VECTOR. Biome reveals a seam.",
            "MAP UPDATE. Not accurate. Better than nothing.",
        ],
        "verbs": ["maps", "traces", "reveals", "illuminates", "charts", "aligns"],
        "twists": [
            "Safe route is longer (time cost).",
            "Beacon points somewhere you aren’t ready for.",
            "Extraction triggers minor hazard.",
            "Map lags until System Regen.",
            "Discovery is guarded by a ‘harmless’ threat.",
        ],
        "stakes": [
            "RECOMMENDATION: draw 1 nav-data card.",
            "RECOMMENDATION: -1 THREAT (or ignore next hazard penalty).",
            "RECOMMENDATION: if ignored, +1 DELAY.",
            "RECOMMENDATION: add a Discovery entry for later.",
        ],
        "choices": [
            "FOLLOW: safer outcome.",
            "EXTRACT: risk small hazard for better reward.",
            "SCAN: roll 1d20; on 11+, reveal extra detail.",
            "RECORD: add to Discovery Table; minor reward now.",
        ],
        "rewards": [
            "DRAW: gain 1 card (nav-data).",
            "CLEAR: remove 1 DELAY Token.",
            "BONUS: +2 to next exploration check in biome.",
            "UNLOCK: flag a special Discovery scene.",
        ],
    },
    "Joker": {
        "category": "RARE / WILD ANOMALY",
        "openers": [
            "JOKER EVENT. Rules feel negotiable here.",
            "ANOMALY PRIME. The biome stops pretending.",
            "REALITY GLITCH. Logs disagree with your eyes.",
            "WILD CARD. Something impossible requested permission.",
        ],
        "verbs": ["warps", "interrupts", "rewrites", "mirrors", "spawns", "vanishes"],
        "twists": [
            "Time slips forward for everything but you.",
            "Your stacks feel wrong for one scene.",
            "A bargain is offered. Not free.",
            "You glimpse a future biome.",
            "A boss-mark appears… then fades.",
        ],
        "stakes": [
            "RECOMMENDATION: take big reward OR take heavy token cost.",
            "RECOMMENDATION: optional chaos = swap top cards of two stacks.",
            "RECOMMENDATION: trigger System Regen now (lose 1 draw after).",
            "RECOMMENDATION: next Spade face-card upgrades (house).",
        ],
        "choices": [
            "ACCEPT: take power with consequence.",
            "RESIST: roll 1d20; on 15+, keep reward and dodge penalty.",
            "RECORD: add to Discovery; draw 1 nav-data card.",
            "FLEE: +1 DELAY, end exploration now.",
        ],
        "rewards": [
            "BOSS REWARD: search deck for any upgrade card; shuffle.",
            "DRAW: gain 2 cards, discard 1.",
            "PURGE: clear all MALFUNCTION (then add 1 DELAY).",
            "PERK: anomaly perk until end of biome.",
        ],
    },
}

VALUE_OPTIONS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "JOKER"]


@dataclass
class TurnEvent:
    ts: str
    biome: str
    suit: str
    value: str
    mech_tier: int
    threat_level: int
    suit_tiers: dict
    boss_active: bool
    boss_kind: str
    boss_name: str

    header: str
    lines: List[str]
    actions: List[str]
    payoff: str
    meta: dict

    def to_console_text(self) -> str:
        out = []
        out.append(
            f"[{self.ts}] :: UBTS/MECHCONSOLE :: BIOME={self.biome} :: DRAW={self.value} of {self.suit} "
            f":: MECH_TIER={self.mech_tier} :: THREAT={self.threat_level} "
            f":: TIERS=♥{self.suit_tiers.get('Hearts',0)} ♠{self.suit_tiers.get('Spades',0)} ♣{self.suit_tiers.get('Clubs',0)} ♦{self.suit_tiers.get('Diamonds',0)}"
        )
        out.append(f"> {self.header}")
        if self.boss_active:
            name = self.boss_name.strip() or "UNNAMED TARGET"
            out.append(f"> BOSS PROTOCOL: ACTIVE :: {self.boss_kind} :: {name}")
        for ln in self.lines:
            out.append(f"> {ln}")
        out.append("> ")
        out.append("> ACTION PROMPTS:")
        for a in self.actions:
            out.append(f"> - {a}")
        out.append("> ")
        out.append(f"> RESOLUTION PAYOFF: {self.payoff}")
        return "\n".join(out)


def _pick(rng: random.Random, arr: List[str]) -> str:
    return arr[rng.randrange(len(arr))]


def _sample(rng: random.Random, arr: List[str], k: int) -> List[str]:
    if k >= len(arr):
        return list(arr)
    return rng.sample(arr, k)


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def classify_draw(suit: str, value: str) -> dict:
    if value == "JOKER" or suit == "Joker":
        return {"mode": "joker", "label": "JOKER / WILD"}
    if value in ("J", "Q", "K"):
        boss_map = {"J": "MINI-BOSS", "Q": "BOSS", "K": "APEX BOSS"}
        return {"mode": "boss", "label": boss_map[value], "face": value}
    if value == "A":
        return {"mode": "ace", "label": "ACE / SYSTEM SHIFT"}
    return {"mode": "standard", "label": "STANDARD"}


def generate_turn(
    biome: str,
    suit: str,
    value: str,
    mech_tier: int,
    threat_level: int,
    suit_tiers: dict,
    boss_name: str = "",
    seed: Optional[int] = None
) -> TurnEvent:
    rng = random.Random(seed if seed is not None else random.randrange(1_000_000_000))
    b = BIOMES[biome]
    cls = classify_draw(suit, value)

    pack_key = "Joker" if cls["mode"] == "joker" else suit
    pack = SUIT_PACKS[pack_key]

    motif = _pick(rng, b["motifs"])
    hazard = _pick(rng, b["hazards"])
    entity = _pick(rng, b["entities"])
    resource = _pick(rng, b["resources"])
    signal = _pick(rng, b["signals"])

    opener = _pick(rng, pack["openers"])
    verb = _pick(rng, pack["verbs"])
    twist = _pick(rng, pack["twists"])
    stakes = _pick(rng, pack["stakes"])
    payoff = _pick(rng, pack["rewards"])

    hearts_tier = int(suit_tiers.get("Hearts", 0))

    header = f"{opener}  // MODE={cls['label']}"

    lines = [
        f"ENV: {motif}.",
        f"SCAN: signal={signal} :: hazard={hazard}.",
        f"CONTACT: {entity} {verb}.",
        f"TWIST FLAG: {twist}",
        f"MECHANICS: {stakes}",
        f"RESOURCE VECTOR: {resource} (if you can hold the line).",
    ]

    # Choose action prompts
    base_actions = _sample(
        rng,
        pack["choices"],
        3 if (pack_key == "Spades" or cls["mode"] == "joker") else 2
    )

    # Inject tiers into key action text (so it stays “paper replacement”)
    actions: List[str] = []
    for a in base_actions:
        actions.append(a.replace("♥ Tier", f"♥ Tier({hearts_tier})"))

    # Boss overlay actions
    boss_active = cls["mode"] == "boss"
    boss_kind = cls["label"] if boss_active else ""
    if boss_active:
        actions.extend([
            "BOSS RULE: resolve face-card protocol (J=mini, Q=boss, K=apex).",
            "BOSS REWARD: search deck for any upgrade card; shuffle.",
            "ESCAPE: still allowed once per combat (per your rules).",
        ])

    meta = {
        "classification": cls,
        "pack_category": pack["category"],
    }

    return TurnEvent(
        ts=_now(),
        biome=biome,
        suit=suit,
        value=value,
        mech_tier=mech_tier,
        threat_level=threat_level,
        suit_tiers=suit_tiers,
        boss_active=boss_active,
        boss_kind=boss_kind,
        boss_name=boss_name,

        header=header,
        lines=lines,
        actions=actions,
        payoff=payoff,
        meta=meta,
    )


def event_to_json_dict(evt: TurnEvent) -> dict:
    return asdict(evt)