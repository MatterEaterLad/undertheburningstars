from __future__ import annotations
import json
import random
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional

from PyQt6.QtCore import Qt, QSignalBlocker, QRectF, QPointF
from PyQt6.QtGui import QFont, QPen, QBrush
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QPushButton, QTextEdit, QSpinBox,
    QFileDialog, QMessageBox, QGroupBox, QLineEdit, QListWidget,
    QTabWidget, QCheckBox, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QGraphicsSimpleTextItem
)

import ubts_data as data


MECH_CONSOLE_QSS = """
QMainWindow, QWidget { background-color:#070b0f; color:#b7ffd6; }
QGroupBox { border:1px solid #1a3a2a; border-radius:8px; margin-top:10px; padding:10px; }
QGroupBox:title { subcontrol-origin: margin; left:10px; padding:0 4px; color:#7dffbe; }
QLabel { color:#b7ffd6; }
QComboBox, QSpinBox, QLineEdit {
    background-color:#0b141a; border:1px solid #1a3a2a; padding:6px; border-radius:6px; color:#b7ffd6;
}
QTextEdit {
    background-color:#05080b; border:1px solid #1a3a2a; border-radius:8px; padding:10px; color:#b7ffd6;
}
QListWidget {
    background-color:#05080b; border:1px solid #1a3a2a; border-radius:8px; padding:6px; color:#b7ffd6;
}
QPushButton {
    background-color:#0b141a; border:1px solid #2a6a46; padding:10px; border-radius:8px; color:#b7ffd6;
}
QPushButton:hover { border:1px solid #7dffbe; }
QPushButton:pressed { background-color:#0f2028; }
QPushButton:disabled { color:#5a8f73; border:1px solid #234b37; }
"""

SUITS = ["Spades", "Hearts", "Clubs", "Diamonds", "Joker"]
VALUES = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "JOKER"]

SUIT_GLYPH = {"Hearts": "♥", "Spades": "♠", "Clubs": "♣", "Diamonds": "♦", "Joker": "🃏"}

VALUE_ORDER = {"A": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9, "10": 10, "J": 11, "Q": 12, "K": 13}


# ----------------------------
# Game State (Hybrid)
# ----------------------------
@dataclass
class GameState:
    mode: str = "Physical Deck"

    threat_level: int = 0
    mech_tier: int = 1
    suit_tiers: Dict[str, int] = field(default_factory=lambda: {"Hearts": 0, "Spades": 0, "Clubs": 0, "Diamonds": 0})

    hp_current: int = 10
    hp_max: int = 10
    burn_capacity: int = 3
    delay_tokens: int = 0
    malfunction_tokens: int = 0

    boss_active: bool = False
    boss_kind: str = ""
    boss_name: str = ""
    boss_threat: int = 10

    # Coreframe stacks + zones
    coreframe: Dict[str, List[str]] = field(default_factory=lambda: {"Hearts": [], "Spades": [], "Clubs": [], "Diamonds": []})
    hand: List[str] = field(default_factory=list)
    exposed: List[str] = field(default_factory=list)
    burned: List[str] = field(default_factory=list)

    pending_draw: Optional[Tuple[str, str]] = None
    pending_draw_raw: str = ""

    # Phase 3 auto-processing settings
    auto_process_enabled: bool = True
    auto_fallback: str = "Hand"  # "Hand" or "Exposed"

    # Exposure pressure settings
    exposure_threshold: int = 4
    exposure_threat_per_tick: int = 1
    exposure_hp_per_tick_if_hearts: int = 1
    exposure_last_band: int = 0


# ----------------------------
# Parsing card draw (9S, 10H, QD, JC, KH, JOKER)
# ----------------------------
SUIT_ALIASES = {
    "S": "Spades", "SPADE": "Spades", "SPADES": "Spades", "♠": "Spades",
    "H": "Hearts", "HEART": "Hearts", "HEARTS": "Hearts", "♥": "Hearts",
    "C": "Clubs", "CLUB": "Clubs", "CLUBS": "Clubs", "♣": "Clubs",
    "D": "Diamonds", "DIAMOND": "Diamonds", "DIAMONDS": "Diamonds", "♦": "Diamonds",
    "JOKER": "Joker"
}
VALUE_ALIASES = {"A": "A", "J": "J", "Q": "Q", "K": "K"}

def parse_card_draw(text: str) -> tuple[str, str] | None:
    if not text:
        return None
    t = text.strip().upper().replace(" ", "")
    if t in ("JOKER", "JKR"):
        return ("Joker", "JOKER")

    if len(t) >= 2 and t[-1] in ("♠", "♥", "♣", "♦"):
        val = t[:-1]
        suit_key = t[-1]
    else:
        suit_key = t[-1]
        val = t[:-1]

    suit = SUIT_ALIASES.get(suit_key)
    if not suit:
        for key, mapped in SUIT_ALIASES.items():
            if key.isalpha() and t.endswith(key):
                suit = mapped
                val = t[:-len(key)]
                break
    if not suit:
        return None

    val = val.strip()
    if val in VALUE_ALIASES:
        value = VALUE_ALIASES[val]
    else:
        if val.isdigit():
            n = int(val)
            if 2 <= n <= 10:
                value = str(n)
            else:
                return None
        elif val == "1":
            value = "A"
        else:
            return None

    if suit == "Joker":
        return ("Joker", "JOKER")
    if value not in VALUES:
        return None
    return (suit, value)


# ----------------------------
# Coreframe rules
# ----------------------------
def fmt_card(suit: str, value: str) -> str:
    return f"{value}{SUIT_GLYPH.get(suit, '')}"

def parse_card_str(card: str) -> Tuple[str, str]:
    if not card:
        return ("", "")
    glyph = card[-1]
    suit = None
    for s, g in SUIT_GLYPH.items():
        if g == glyph:
            suit = s
            break
    if suit is None:
        return ("", "")
    value = card[:-1]
    return (suit, value)

def can_install(stack: List[str], suit: str, value: str) -> bool:
    if suit not in ("Hearts", "Spades", "Clubs", "Diamonds"):
        return False
    if value not in VALUE_ORDER:
        return False
    if not stack:
        return value == "A"
    top_suit, top_val = parse_card_str(stack[-1])
    if top_suit != suit:
        return False
    return VALUE_ORDER.get(value, 0) == VALUE_ORDER.get(top_val, 0) + 1

def calc_tier_from_stack(stack: List[str]) -> int:
    if not stack:
        return 0
    _, top_val = parse_card_str(stack[-1])
    n = VALUE_ORDER.get(top_val, 0)
    if n == 1:
        return 0
    if 2 <= n <= 6:
        return 1
    if 7 <= n <= 10:
        return 2
    if 11 <= n <= 13:
        return 3
    return 0

def sync_suit_tiers_from_coreframe(state: GameState):
    for suit in ("Hearts", "Spades", "Clubs", "Diamonds"):
        state.suit_tiers[suit] = calc_tier_from_stack(state.coreframe[suit])


# ----------------------------
# Exposure pressure
# ----------------------------
def exposure_total(state: GameState) -> Tuple[int, int, int]:
    exposed_count = len(state.exposed)
    hearts_exposed = sum(1 for c in state.exposed if c.endswith(SUIT_GLYPH["Hearts"]))
    total = exposed_count + hearts_exposed
    return total, exposed_count, hearts_exposed

def exposure_band(state: GameState) -> int:
    total, _, _ = exposure_total(state)
    if state.exposure_threshold <= 0:
        return 0
    return total // state.exposure_threshold

def apply_exposure_ticks_if_needed(state: GameState) -> Tuple[int, int]:
    new_band = exposure_band(state)
    old_band = state.exposure_last_band
    if new_band <= old_band:
        state.exposure_last_band = new_band
        return (0, 0)

    ticks = new_band - old_band
    state.exposure_last_band = new_band

    _, _, hearts_exposed = exposure_total(state)

    threat_added = ticks * state.exposure_threat_per_tick
    state.threat_level = max(0, state.threat_level + threat_added)

    hp_lost = 0
    if hearts_exposed > 0 and state.exposure_hp_per_tick_if_hearts > 0:
        hp_lost = ticks * state.exposure_hp_per_tick_if_hearts
        state.hp_current = max(0, state.hp_current - hp_lost)

    return (threat_added, hp_lost)


# ============================================================
# SOLITAIRE TABLE (Visual) — QGraphicsView
# ============================================================
class PileSlot(QGraphicsRectItem):
    def __init__(self, pile_id: str, rect: QRectF, title: str):
        super().__init__(rect)
        self.pile_id = pile_id
        self.setPen(QPen(Qt.GlobalColor.transparent))
        self.setBrush(QBrush(Qt.GlobalColor.transparent))

        # Outline
        outline = QGraphicsRectItem(rect, self)
        outline.setPen(QPen(Qt.GlobalColor.green))
        outline.setOpacity(0.25)

        # Label
        label = QGraphicsSimpleTextItem(title, self)
        label.setBrush(QBrush(Qt.GlobalColor.green))
        label.setOpacity(0.7)
        label.setPos(rect.x() + 6, rect.y() - 18)


class CardItem(QGraphicsRectItem):
    def __init__(self, card_text: str, source_pile: str, origin: QPointF, on_drop_cb):
        super().__init__(QRectF(0, 0, 90, 125))
        self.card_text = card_text
        self.source_pile = source_pile
        self.origin = origin
        self.on_drop_cb = on_drop_cb

        self.setPos(origin)
        self.setFlags(
            QGraphicsRectItem.GraphicsItemFlag.ItemIsMovable |
            QGraphicsRectItem.GraphicsItemFlag.ItemIsSelectable
        )
        self.setZValue(10)

        # Card face style (placeholder)
        self.setBrush(QBrush(Qt.GlobalColor.black))
        self.setOpacity(0.75)
        self.setPen(QPen(Qt.GlobalColor.green))
        self.setPen(QPen(Qt.GlobalColor.green))

        t = QGraphicsSimpleTextItem(card_text, self)
        t.setBrush(QBrush(Qt.GlobalColor.green))
        t.setPos(10, 10)
        t.setScale(1.2)

        sub = QGraphicsSimpleTextItem("UTBS//CARD", self)
        sub.setBrush(QBrush(Qt.GlobalColor.green))
        sub.setOpacity(0.45)
        sub.setPos(10, 95)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if self.on_drop_cb:
            accepted = self.on_drop_cb(self)
            if not accepted:
                # snap back
                self.setPos(self.origin)


class SolitaireTablePanel(QWidget):
    """
    Visual “table” that mirrors the state:
    Foundations: PILE_FND_Hearts etc.
    Zones: PILE_HAND, PILE_EXPOSED, PILE_BURNED
    Pending: PILE_PENDING
    """
    def __init__(self, state: GameState, log_fn, on_state_changed, coreframe_auto_process_fn):
        super().__init__()
        self.state = state
        self.log = log_fn
        self.on_state_changed = on_state_changed
        self.coreframe_auto_process_fn = coreframe_auto_process_fn

        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHints(self.view.renderHints())
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        root = QVBoxLayout(self)
        info = QLabel("Drag cards between piles. Foundations enforce A→K install. Hand→Burn consumes Burn Capacity.")
        info.setFont(QFont("Courier New", 10))
        root.addWidget(info)

        root.addWidget(self.view, 1)

        self.status_line = QLabel("")
        self.status_line.setFont(QFont("Courier New", 10))
        root.addWidget(self.status_line)

        self.piles: Dict[str, PileSlot] = {}
        self._build_table()

    def _build_table(self):
        self.scene.clear()
        self.scene.setSceneRect(0, 0, 1200, 520)

        # Table background subtle grid
        bg = QGraphicsRectItem(QRectF(0, 0, 1200, 520))
        bg.setBrush(QBrush(Qt.GlobalColor.black))
        bg.setOpacity(0.25)
        bg.setPen(QPen(Qt.GlobalColor.transparent))
        self.scene.addItem(bg)

        # Pile slots positions
        # Top row foundations + pending
        self._add_pile("PILE_FND_Hearts", 40, 60, "FOUNDATION ♥")
        self._add_pile("PILE_FND_Spades", 170, 60, "FOUNDATION ♠")
        self._add_pile("PILE_FND_Clubs", 300, 60, "FOUNDATION ♣")
        self._add_pile("PILE_FND_Diamonds", 430, 60, "FOUNDATION ♦")

        self._add_pile("PILE_PENDING", 640, 60, "PENDING")
        self._add_pile("PILE_BURNED", 770, 60, "BURNED")

        # Middle row hand/exposed
        self._add_pile("PILE_HAND", 40, 250, "HAND GRIP")
        self._add_pile("PILE_EXPOSED", 200, 250, "EXPOSED")

        # Big mech-console badge
        badge = QGraphicsSimpleTextItem("MECH CONSOLE // COREFRAME TABLE")
        badge.setBrush(QBrush(Qt.GlobalColor.green))
        badge.setOpacity(0.35)
        badge.setPos(640, 265)
        badge.setScale(1.0)
        self.scene.addItem(badge)

        self.refresh()

    def _add_pile(self, pile_id: str, x: float, y: float, title: str):
        rect = QRectF(x, y, 110, 140)
        slot = PileSlot(pile_id, rect, title)
        self.scene.addItem(slot)
        self.piles[pile_id] = slot

    def refresh(self):
        # Redraw all cards (simple & reliable)
        # Keep pile slots; remove only CardItems + small counters
        for it in list(self.scene.items()):
            if isinstance(it, CardItem):
                self.scene.removeItem(it)
            if isinstance(it, QGraphicsSimpleTextItem) and getattr(it, "_is_counter", False):
                self.scene.removeItem(it)

        # Helper to place top-card items
        def place_card(card_text: str, pile_id: str, dx=10, dy=10):
            slot = self.piles[pile_id]
            origin = QPointF(slot.rect().x() + dx, slot.rect().y() + dy)
            card = CardItem(card_text, pile_id, origin, self.on_card_drop)
            self.scene.addItem(card)

        # Foundations top cards
        for suit in ("Hearts", "Spades", "Clubs", "Diamonds"):
            pile = f"PILE_FND_{suit}"
            stack = self.state.coreframe[suit]
            if stack:
                place_card(stack[-1], pile)

            # counter
            c = QGraphicsSimpleTextItem(str(len(stack)))
            c._is_counter = True
            c.setBrush(QBrush(Qt.GlobalColor.green))
            c.setOpacity(0.6)
            c.setPos(self.piles[pile].rect().x() + 85, self.piles[pile].rect().y() + 5)
            self.scene.addItem(c)

        # Pending
        if self.state.pending_draw:
            suit, value = self.state.pending_draw
            place_card(fmt_card(suit, value), "PILE_PENDING")

        # Burned
        if self.state.burned:
            place_card(self.state.burned[-1], "PILE_BURNED")

        bcnt = QGraphicsSimpleTextItem(str(len(self.state.burned)))
        bcnt._is_counter = True
        bcnt.setBrush(QBrush(Qt.GlobalColor.green))
        bcnt.setOpacity(0.6)
        bcnt.setPos(self.piles["PILE_BURNED"].rect().x() + 85, self.piles["PILE_BURNED"].rect().y() + 5)
        self.scene.addItem(bcnt)

        # Hand
        if self.state.hand:
            place_card(self.state.hand[-1], "PILE_HAND")
        hcnt = QGraphicsSimpleTextItem(str(len(self.state.hand)))
        hcnt._is_counter = True
        hcnt.setBrush(QBrush(Qt.GlobalColor.green))
        hcnt.setOpacity(0.6)
        hcnt.setPos(self.piles["PILE_HAND"].rect().x() + 85, self.piles["PILE_HAND"].rect().y() + 5)
        self.scene.addItem(hcnt)

        # Exposed
        if self.state.exposed:
            place_card(self.state.exposed[-1], "PILE_EXPOSED")
        xcnt = QGraphicsSimpleTextItem(str(len(self.state.exposed)))
        xcnt._is_counter = True
        xcnt.setBrush(QBrush(Qt.GlobalColor.green))
        xcnt.setOpacity(0.6)
        xcnt.setPos(self.piles["PILE_EXPOSED"].rect().x() + 85, self.piles["PILE_EXPOSED"].rect().y() + 5)
        self.scene.addItem(xcnt)

        # Status line
        total, exposed_count, hearts_exposed = exposure_total(self.state)
        self.status_line.setText(
            f"HP {self.state.hp_current}/{self.state.hp_max} | Threat {self.state.threat_level} | BurnCap {self.state.burn_capacity} | "
            f"Exposed {exposed_count} (♥ {hearts_exposed}) | ExposureTotal {total} | Band {exposure_band(self.state)}"
        )

    def _pile_under_point(self, p: QPointF) -> Optional[str]:
        for pid, slot in self.piles.items():
            if slot.rect().contains(p):
                return pid
        return None

    def on_card_drop(self, card_item: CardItem) -> bool:
        # Determine target pile by card center point
        center = card_item.sceneBoundingRect().center()
        target = self._pile_under_point(center)
        if not target:
            return False

        src = card_item.source_pile
        card_text = card_item.card_text

        # Moving rules enforced here
        ok = self._attempt_move(src, target, card_text)
        if ok:
            self.on_state_changed()
        return ok

    def _attempt_move(self, src: str, dst: str, card_text: str) -> bool:
        # Identify suit/value if possible
        suit, value = parse_card_str(card_text)

        def consume_pending():
            self.state.pending_draw = None
            self.state.pending_draw_raw = ""

        # ---- PENDING moves ----
        if src == "PILE_PENDING":
            if not self.state.pending_draw:
                return False

            # To foundation if installable
            if dst.startswith("PILE_FND_"):
                dst_suit = dst.replace("PILE_FND_", "")
                if suit != dst_suit:
                    self.log("> TABLE MOVE: suit mismatch. foundation rejects.\n")
                    return False
                if can_install(self.state.coreframe[dst_suit], dst_suit, value):
                    self.state.coreframe[dst_suit].append(card_text)
                    self.log(f"> TABLE MOVE: installed {card_text} to {SUIT_GLYPH[dst_suit]} foundation.\n")
                    consume_pending()
                    sync_suit_tiers_from_coreframe(self.state)
                    return True
                self.log("> TABLE MOVE: not installable yet.\n")
                return False

            # To Hand / Exposed
            if dst == "PILE_HAND":
                self.state.hand.append(card_text)
                self.log(f"> TABLE MOVE: {card_text} → HAND.\n")
                consume_pending()
                return True
            if dst == "PILE_EXPOSED":
                self.state.exposed.append(card_text)
                self.log(f"> TABLE MOVE: {card_text} → EXPOSED.\n")
                consume_pending()
                # exposure tick after adding exposed
                ta, hl = apply_exposure_ticks_if_needed(self.state)
                if ta or hl:
                    msg = f"> EXPOSURE TICK: +{ta} THREAT"
                    if hl:
                        msg += f" :: -{hl} HP (♥ exposed)"
                    self.log(msg + "\n")
                return True

            return False

        # ---- HAND moves ----
        if src == "PILE_HAND":
            if not self.state.hand or self.state.hand[-1] != card_text:
                # Only top card movable visually
                return False

            if dst.startswith("PILE_FND_"):
                dst_suit = dst.replace("PILE_FND_", "")
                if suit != dst_suit:
                    self.log("> TABLE MOVE: suit mismatch. foundation rejects.\n")
                    return False
                if can_install(self.state.coreframe[dst_suit], dst_suit, value):
                    self.state.coreframe[dst_suit].append(card_text)
                    self.state.hand.pop()
                    self.log(f"> TABLE MOVE: installed {card_text} from HAND to {SUIT_GLYPH[dst_suit]} foundation.\n")
                    sync_suit_tiers_from_coreframe(self.state)
                    return True
                self.log("> TABLE MOVE: not installable yet.\n")
                return False

            if dst == "PILE_EXPOSED":
                self.state.exposed.append(card_text)
                self.state.hand.pop()
                self.log(f"> TABLE MOVE: {card_text} HAND → EXPOSED.\n")
                ta, hl = apply_exposure_ticks_if_needed(self.state)
                if ta or hl:
                    msg = f"> EXPOSURE TICK: +{ta} THREAT"
                    if hl:
                        msg += f" :: -{hl} HP (♥ exposed)"
                    self.log(msg + "\n")
                return True

            if dst == "PILE_BURNED":
                if self.state.burn_capacity <= 0:
                    self.log("> TABLE MOVE: burn denied. Burn Capacity depleted.\n")
                    return False
                self.state.burned.append(card_text)
                self.state.hand.pop()
                self.state.burn_capacity -= 1
                self.log(f"> TABLE MOVE: {card_text} burned. BurnCap now {self.state.burn_capacity}.\n")
                return True

            return False

        # ---- EXPOSED moves ----
        if src == "PILE_EXPOSED":
            # For now: exposed pile is “sticky” (paper-like). No moving out.
            self.log("> TABLE MOVE: EXPOSED is sticky (no move out in Phase 3.5).\n")
            return False

        # ---- BURNED moves ----
        if src == "PILE_BURNED":
            self.log("> TABLE MOVE: BURNED pile cannot be moved manually.\n")
            return False

        # ---- FOUNDATION moves ----
        if src.startswith("PILE_FND_"):
            self.log("> TABLE MOVE: foundation cards cannot be moved back.\n")
            return False

        return False


# ============================================================
# Coreframe Lists Panel (your existing controls)
# ============================================================
class CoreframeListsPanel(QWidget):
    def __init__(self, state: GameState, log_fn, on_state_changed):
        super().__init__()
        self.state = state
        self.log = log_fn
        self.on_state_changed = on_state_changed

        root = QVBoxLayout(self)
        root.setSpacing(10)

        # Auto-process settings
        settings_box = QGroupBox("AUTO-PROCESS SETTINGS")
        sl = QHBoxLayout(settings_box)

        self.chk_auto = QCheckBox("Auto-process draw on APPLY DRAW")
        self.chk_auto.setChecked(self.state.auto_process_enabled)
        self.chk_auto.stateChanged.connect(self.on_auto_changed)
        sl.addWidget(self.chk_auto, 2)

        sl.addWidget(QLabel("Fallback when not installable:"))
        self.fallback_dd = QComboBox()
        self.fallback_dd.addItems(["Hand", "Exposed"])
        self.fallback_dd.setCurrentText(self.state.auto_fallback)
        self.fallback_dd.currentTextChanged.connect(self.on_fallback_changed)
        sl.addWidget(self.fallback_dd, 1)

        root.addWidget(settings_box)

        # Pending draw controls
        pending_box = QGroupBox("PENDING DRAW (from Console)")
        pl = QHBoxLayout(pending_box)
        self.pending_label = QLabel("None")
        self.pending_label.setFont(QFont("Courier New", 12))
        pl.addWidget(self.pending_label, 2)

        self.btn_auto_install = QPushButton("AUTO-INSTALL (if valid)")
        self.btn_auto_install.clicked.connect(self.auto_install_pending)
        pl.addWidget(self.btn_auto_install, 1)

        self.btn_to_hand = QPushButton("SEND → HAND")
        self.btn_to_hand.clicked.connect(self.pending_to_hand)
        pl.addWidget(self.btn_to_hand, 1)

        self.btn_to_exposed = QPushButton("SEND → EXPOSED")
        self.btn_to_exposed.clicked.connect(self.pending_to_exposed)
        pl.addWidget(self.btn_to_exposed, 1)

        self.btn_clear_pending = QPushButton("CLEAR PENDING")
        self.btn_clear_pending.clicked.connect(self.clear_pending)
        pl.addWidget(self.btn_clear_pending, 1)

        root.addWidget(pending_box)

        # Stacks
        stacks_box = QGroupBox("SUIT STACKS")
        sb = QHBoxLayout(stacks_box)
        self.stack_hearts = self._stack_panel("♥ Hearts")
        self.stack_spades = self._stack_panel("♠ Spades")
        self.stack_clubs = self._stack_panel("♣ Clubs")
        self.stack_diamonds = self._stack_panel("♦ Diamonds")
        sb.addWidget(self.stack_hearts["box"], 1)
        sb.addWidget(self.stack_spades["box"], 1)
        sb.addWidget(self.stack_clubs["box"], 1)
        sb.addWidget(self.stack_diamonds["box"], 1)
        root.addWidget(stacks_box, 2)

        # Zones + actions
        zones_box = QGroupBox("ZONES")
        zb = QHBoxLayout(zones_box)
        self.hand_panel = self._list_panel("Hand Grip")
        self.exposed_panel = self._list_panel("Exposed")
        self.burned_panel = self._list_panel("Burned")
        zb.addWidget(self.hand_panel["box"], 1)
        zb.addWidget(self.exposed_panel["box"], 1)
        zb.addWidget(self.burned_panel["box"], 1)
        root.addWidget(zones_box, 2)

        actions = QGroupBox("HAND ACTIONS (select a card in Hand Grip)")
        al = QHBoxLayout(actions)
        self.btn_try_install_selected = QPushButton("TRY INSTALL SELECTED")
        self.btn_try_install_selected.clicked.connect(self.try_install_selected_from_hand)
        al.addWidget(self.btn_try_install_selected)

        self.btn_burn_selected = QPushButton("BURN SELECTED (Burn Capacity)")
        self.btn_burn_selected.clicked.connect(self.burn_selected_from_hand)
        al.addWidget(self.btn_burn_selected)

        self.btn_hand_to_exposed = QPushButton("MOVE SELECTED → EXPOSED")
        self.btn_hand_to_exposed.clicked.connect(self.move_selected_hand_to_exposed)
        al.addWidget(self.btn_hand_to_exposed)

        root.addWidget(actions)

        # Exposure panel
        exposure_box = QGroupBox("EXPOSURE PRESSURE")
        el = QVBoxLayout(exposure_box)

        row = QHBoxLayout()
        self.exposure_label = QLabel("Exposure: …")
        self.exposure_label.setFont(QFont("Courier New", 11))
        row.addWidget(self.exposure_label, 2)

        self.btn_resolve_exposure = QPushButton("RESOLVE EXPOSURE NOW")
        self.btn_resolve_exposure.clicked.connect(self.resolve_exposure_now)
        row.addWidget(self.btn_resolve_exposure, 1)

        el.addLayout(row)

        tuning = QHBoxLayout()
        tuning.addWidget(QLabel("Threshold"))
        self.spin_thresh = QSpinBox(); self.spin_thresh.setRange(1, 20); self.spin_thresh.setValue(self.state.exposure_threshold)
        self.spin_thresh.valueChanged.connect(self.on_thresh_changed)
        tuning.addWidget(self.spin_thresh)

        tuning.addWidget(QLabel("+Threat / tick"))
        self.spin_threat = QSpinBox(); self.spin_threat.setRange(0, 5); self.spin_threat.setValue(self.state.exposure_threat_per_tick)
        self.spin_threat.valueChanged.connect(self.on_threat_tick_changed)
        tuning.addWidget(self.spin_threat)

        tuning.addWidget(QLabel("HP dmg / tick (if ♥ exposed)"))
        self.spin_hp = QSpinBox(); self.spin_hp.setRange(0, 5); self.spin_hp.setValue(self.state.exposure_hp_per_tick_if_hearts)
        self.spin_hp.valueChanged.connect(self.on_hp_tick_changed)
        tuning.addWidget(self.spin_hp)

        el.addLayout(tuning)
        root.addWidget(exposure_box)

        self.refresh()

    def _stack_panel(self, title: str):
        box = QGroupBox(title)
        v = QVBoxLayout(box)
        lst = QListWidget()
        v.addWidget(lst)
        return {"box": box, "list": lst}

    def _list_panel(self, title: str):
        box = QGroupBox(title)
        v = QVBoxLayout(box)
        lst = QListWidget()
        v.addWidget(lst)
        return {"box": box, "list": lst}

    def _fill_list(self, widget: QListWidget, items: List[str]):
        widget.clear()
        for it in items:
            widget.addItem(it)

    # ----- settings -----
    def on_auto_changed(self, _):
        self.state.auto_process_enabled = self.chk_auto.isChecked()
        self.log(f"> AUTO-PROCESS: {'ENABLED' if self.state.auto_process_enabled else 'DISABLED'}.\n")
        self.on_state_changed()

    def on_fallback_changed(self, text: str):
        self.state.auto_fallback = text
        self.log(f"> AUTO-PROCESS: fallback set to {text.upper()}.\n")
        self.on_state_changed()

    def on_thresh_changed(self, v: int):
        self.state.exposure_threshold = int(v)
        self.on_state_changed()

    def on_threat_tick_changed(self, v: int):
        self.state.exposure_threat_per_tick = int(v)
        self.on_state_changed()

    def on_hp_tick_changed(self, v: int):
        self.state.exposure_hp_per_tick_if_hearts = int(v)
        self.on_state_changed()

    # ----- pending actions -----
    def clear_pending(self):
        self.state.pending_draw = None
        self.state.pending_draw_raw = ""
        self.on_state_changed()

    def auto_process_pending(self) -> bool:
        if not self.state.pending_draw:
            return False

        suit, value = self.state.pending_draw
        if suit in ("Hearts", "Spades", "Clubs", "Diamonds") and can_install(self.state.coreframe[suit], suit, value):
            card = fmt_card(suit, value)
            self.state.coreframe[suit].append(card)
            self.log(f"> AUTO-PROCESS: installed {card} to {SUIT_GLYPH[suit]} stack.\n")
            self.clear_pending()
            sync_suit_tiers_from_coreframe(self.state)
            self.on_state_changed()
            return True

        card = fmt_card(suit, value)
        if self.state.auto_fallback == "Exposed":
            self.state.exposed.append(card)
            self.log(f"> AUTO-PROCESS: {card} routed to EXPOSED.\n")
        else:
            self.state.hand.append(card)
            self.log(f"> AUTO-PROCESS: {card} routed to HAND.\n")

        self.clear_pending()
        self.on_state_changed()
        return True

    def auto_install_pending(self):
        if not self.state.pending_draw:
            return
        suit, value = self.state.pending_draw
        if suit not in ("Hearts", "Spades", "Clubs", "Diamonds"):
            self.log("> COREFRAME: cannot install this suit. send to HAND/EXPOSED.\n")
            return
        stack = self.state.coreframe[suit]
        if can_install(stack, suit, value):
            card = fmt_card(suit, value)
            stack.append(card)
            self.log(f"> COREFRAME INSTALL: {card} installed to {SUIT_GLYPH[suit]} stack.\n")
            self.clear_pending()
            sync_suit_tiers_from_coreframe(self.state)
            self.on_state_changed()
        else:
            self.log(f"> COREFRAME INSTALL: {fmt_card(suit,value)} cannot install now.\n")

    def pending_to_hand(self):
        if not self.state.pending_draw:
            return
        suit, value = self.state.pending_draw
        card = fmt_card(suit, value)
        self.state.hand.append(card)
        self.log(f"> HAND GRIP: acquired {card}.\n")
        self.clear_pending()
        self.on_state_changed()

    def pending_to_exposed(self):
        if not self.state.pending_draw:
            return
        suit, value = self.state.pending_draw
        card = fmt_card(suit, value)
        self.state.exposed.append(card)
        self.log(f"> EXPOSED: {card} remains active (uninstalled).\n")
        self.clear_pending()

        ta, hl = apply_exposure_ticks_if_needed(self.state)
        if ta or hl:
            msg = f"> EXPOSURE TICK: +{ta} THREAT"
            if hl:
                msg += f" :: -{hl} HP (♥ exposed)"
            self.log(msg + "\n")

        self.on_state_changed()

    # ----- hand actions -----
    def _selected_hand_card(self) -> Optional[str]:
        items = self.hand_panel["list"].selectedItems()
        if not items:
            return None
        return items[0].text()

    def try_install_selected_from_hand(self):
        card = self._selected_hand_card()
        if not card:
            self.log("> HAND: no card selected.\n")
            return
        suit, value = parse_card_str(card)
        if suit not in ("Hearts", "Spades", "Clubs", "Diamonds"):
            self.log("> HAND: cannot install this suit.\n")
            return
        stack = self.state.coreframe[suit]
        if can_install(stack, suit, value):
            stack.append(card)
            self.state.hand.remove(card)
            self.log(f"> COREFRAME INSTALL: {card} installed from HAND.\n")
            sync_suit_tiers_from_coreframe(self.state)
            self.on_state_changed()
        else:
            self.log(f"> COREFRAME INSTALL: {card} not installable yet.\n")

    def burn_selected_from_hand(self):
        card = self._selected_hand_card()
        if not card:
            self.log("> BURN: no card selected.\n")
            return
        if self.state.burn_capacity <= 0:
            self.log("> BURN: capacity depleted. SYSTEM REGEN required.\n")
            return
        self.state.hand.remove(card)
        self.state.burned.append(card)
        self.state.burn_capacity -= 1
        self.log(f"> BURN: {card} burned. BurnCap now {self.state.burn_capacity}.\n")
        self.on_state_changed()

    def move_selected_hand_to_exposed(self):
        card = self._selected_hand_card()
        if not card:
            self.log("> HAND→EXPOSED: no card selected.\n")
            return
        self.state.hand.remove(card)
        self.state.exposed.append(card)
        self.log(f"> EXPOSED: {card} moved from HAND.\n")

        ta, hl = apply_exposure_ticks_if_needed(self.state)
        if ta or hl:
            msg = f"> EXPOSURE TICK: +{ta} THREAT"
            if hl:
                msg += f" :: -{hl} HP (♥ exposed)"
            self.log(msg + "\n")

        self.on_state_changed()

    # ----- exposure resolution -----
    def resolve_exposure_now(self):
        threat_added, hp_lost = apply_exposure_ticks_if_needed(self.state)
        total, exposed_count, hearts_exposed = exposure_total(self.state)
        if threat_added == 0 and hp_lost == 0:
            self.log(f"> EXPOSURE: stable. total={total} (cards={exposed_count}, ♥={hearts_exposed}).\n")
        else:
            msg = f"> EXPOSURE TICK: total={total} :: +{threat_added} THREAT"
            if hp_lost:
                msg += f" :: -{hp_lost} HP (♥ exposed)"
            self.log(msg + "\n")
        self.on_state_changed()

    def refresh(self):
        if self.state.pending_draw:
            suit, value = self.state.pending_draw
            self.pending_label.setText(f"{fmt_card(suit, value)}   (raw: {self.state.pending_draw_raw})")
            enable = True
        else:
            self.pending_label.setText("None")
            enable = False

        self.btn_auto_install.setEnabled(enable)
        self.btn_to_hand.setEnabled(enable)
        self.btn_to_exposed.setEnabled(enable)
        self.btn_clear_pending.setEnabled(enable)

        self._fill_list(self.stack_hearts["list"], self.state.coreframe["Hearts"])
        self._fill_list(self.stack_spades["list"], self.state.coreframe["Spades"])
        self._fill_list(self.stack_clubs["list"], self.state.coreframe["Clubs"])
        self._fill_list(self.stack_diamonds["list"], self.state.coreframe["Diamonds"])
        self._fill_list(self.hand_panel["list"], self.state.hand)
        self._fill_list(self.exposed_panel["list"], self.state.exposed)
        self._fill_list(self.burned_panel["list"], self.state.burned)

        total, exposed_count, hearts_exposed = exposure_total(self.state)
        self.exposure_label.setText(
            f"Exposed={exposed_count} | ♥ Exposed={hearts_exposed} | Exposure Total={total} | Band={exposure_band(self.state)} (threshold={self.state.exposure_threshold})"
        )

        with QSignalBlocker(self.chk_auto):
            self.chk_auto.setChecked(self.state.auto_process_enabled)
        with QSignalBlocker(self.fallback_dd):
            self.fallback_dd.setCurrentText(self.state.auto_fallback)


# ============================================================
# Coreframe Tab (now includes Lists + Solitaire Table)
# ============================================================
class CoreframeTab(QWidget):
    def __init__(self, state: GameState, log_fn, on_state_changed):
        super().__init__()
        self.state = state
        self.log = log_fn
        self.on_state_changed = on_state_changed

        root = QVBoxLayout(self)

        title = QLabel("COREFRAME :: HYBRID ENGINE (Lists + Visual Solitaire Table)")
        title.setFont(QFont("Courier New", 13))
        root.addWidget(title)

        self.inner_tabs = QTabWidget()
        root.addWidget(self.inner_tabs, 1)

        self.lists_panel = CoreframeListsPanel(self.state, self.log, self.on_state_changed)
        self.table_panel = SolitaireTablePanel(self.state, self.log, self.on_state_changed, self.lists_panel.auto_process_pending)

        self.inner_tabs.addTab(self.table_panel, "Solitaire Table")
        self.inner_tabs.addTab(self.lists_panel, "Lists / Controls")

    def auto_process_pending(self) -> bool:
        # Console calls this — we route to the authoritative logic in lists_panel
        return self.lists_panel.auto_process_pending()

    def refresh(self):
        self.lists_panel.refresh()
        self.table_panel.refresh()


# ============================================================
# Console Tab (events + APPLY DRAW feeds pending draw + auto-process)
# ============================================================
class ConsoleTab(QWidget):
    def __init__(self, state: GameState, on_state_changed, log_fn, coreframe_auto_process_fn):
        super().__init__()
        self.state = state
        self.on_state_changed = on_state_changed
        self.log = log_fn
        self.coreframe_auto_process = coreframe_auto_process_fn

        self.turn_log: List[dict] = []

        outer = QVBoxLayout(self)
        outer.setSpacing(10)

        topbar = QHBoxLayout()
        title = QLabel("UNDER THE BURNING STARS :: MECH CONSOLE")
        tf = QFont("Courier New", 16); tf.setBold(True)
        title.setFont(tf)
        topbar.addWidget(title, 3)

        mode_box = QGroupBox("Hybrid Mode")
        ml = QHBoxLayout(mode_box)
        self.mode_dd = QComboBox()
        self.mode_dd.addItems(["Physical Deck", "Digital Deck (later)"])
        self.mode_dd.setCurrentText("Physical Deck" if self.state.mode == "Physical Deck" else "Digital Deck (later)")
        self.mode_dd.currentTextChanged.connect(self.on_mode_changed)
        ml.addWidget(self.mode_dd)
        topbar.addWidget(mode_box, 1)

        outer.addLayout(topbar)

        top_row = QHBoxLayout()
        outer.addLayout(top_row, 0)

        inputs = QGroupBox("INPUTS / DRAW")
        top_row.addWidget(inputs, 2)
        il = QVBoxLayout(inputs)

        r1 = QHBoxLayout()
        self.biome_dd = QComboBox()
        self.biome_dd.addItems(sorted(data.BIOMES.keys()))
        r1.addWidget(QLabel("Biome"))
        r1.addWidget(self.biome_dd, 3)

        self.mech_tier_spin = QSpinBox()
        self.mech_tier_spin.setRange(0, 4)
        self.mech_tier_spin.setValue(self.state.mech_tier)
        self.mech_tier_spin.valueChanged.connect(lambda v: setattr(self.state, "mech_tier", int(v)) or self.on_state_changed())
        r1.addWidget(QLabel("Mech Tier"))
        r1.addWidget(self.mech_tier_spin, 1)
        il.addLayout(r1)

        r2 = QHBoxLayout()
        self.suit_dd = QComboBox(); self.suit_dd.addItems(SUITS)
        self.value_dd = QComboBox(); self.value_dd.addItems(VALUES)
        r2.addWidget(QLabel("Suit")); r2.addWidget(self.suit_dd, 1)
        r2.addWidget(QLabel("Value")); r2.addWidget(self.value_dd, 1)

        self.generate_btn = QPushButton("GENERATE TURN")
        self.generate_btn.clicked.connect(self.on_generate)
        r2.addWidget(self.generate_btn, 1)

        self.clear_btn = QPushButton("CLEAR SCREEN")
        self.clear_btn.clicked.connect(self.on_clear_screen)
        r2.addWidget(self.clear_btn, 1)
        il.addLayout(r2)

        r3 = QHBoxLayout()
        r3.addWidget(QLabel("Card Draw (feeds Coreframe)"))
        self.card_draw_input = QLineEdit()
        self.card_draw_input.setPlaceholderText("Example: 9S | 10H | QD | JC | KH | JOKER")
        self.card_draw_input.returnPressed.connect(self.on_apply_draw)
        r3.addWidget(self.card_draw_input, 3)

        self.apply_draw_btn = QPushButton("APPLY DRAW")
        self.apply_draw_btn.clicked.connect(self.on_apply_draw)
        r3.addWidget(self.apply_draw_btn, 1)
        il.addLayout(r3)

        status = QGroupBox("STATUS / TRACKERS")
        top_row.addWidget(status, 3)
        sl = QVBoxLayout(status)

        threat_row = QHBoxLayout()
        self.threat_label = QLabel(f"Threat Level: {self.state.threat_level}")
        self.threat_label.setFont(QFont("Courier New", 12))
        threat_row.addWidget(self.threat_label, 2)

        btn_minus = QPushButton("-1"); btn_minus.clicked.connect(lambda: self.adjust_threat(-1))
        btn_plus = QPushButton("+1"); btn_plus.clicked.connect(lambda: self.adjust_threat(+1))
        btn_d3 = QPushButton("+1d3"); btn_d3.clicked.connect(self.add_threat_d3)
        btn_reset = QPushButton("Reset"); btn_reset.clicked.connect(self.reset_threat)

        threat_row.addWidget(btn_minus)
        threat_row.addWidget(btn_plus)
        threat_row.addWidget(btn_d3)
        threat_row.addWidget(btn_reset)
        sl.addLayout(threat_row)

        tiers_row = QHBoxLayout()
        tiers_row.addWidget(QLabel("♥ Tier"))
        self.tier_hearts = QSpinBox(); self.tier_hearts.setRange(0, 3); self.tier_hearts.setValue(self.state.suit_tiers["Hearts"])
        self.tier_hearts.valueChanged.connect(lambda v: self.set_suit_tier("Hearts", v))
        tiers_row.addWidget(self.tier_hearts)

        tiers_row.addWidget(QLabel("♠ Tier"))
        self.tier_spades = QSpinBox(); self.tier_spades.setRange(0, 3); self.tier_spades.setValue(self.state.suit_tiers["Spades"])
        self.tier_spades.valueChanged.connect(lambda v: self.set_suit_tier("Spades", v))
        tiers_row.addWidget(self.tier_spades)

        tiers_row.addWidget(QLabel("♣ Tier"))
        self.tier_clubs = QSpinBox(); self.tier_clubs.setRange(0, 3); self.tier_clubs.setValue(self.state.suit_tiers["Clubs"])
        self.tier_clubs.valueChanged.connect(lambda v: self.set_suit_tier("Clubs", v))
        tiers_row.addWidget(self.tier_clubs)

        tiers_row.addWidget(QLabel("♦ Tier"))
        self.tier_diamonds = QSpinBox(); self.tier_diamonds.setRange(0, 3); self.tier_diamonds.setValue(self.state.suit_tiers["Diamonds"])
        self.tier_diamonds.valueChanged.connect(lambda v: self.set_suit_tier("Diamonds", v))
        tiers_row.addWidget(self.tier_diamonds)

        sl.addLayout(tiers_row)

        resources_box = QGroupBox("COREFRAME STATUS / TOKENS")
        rl = QVBoxLayout(resources_box)

        hp_row = QHBoxLayout()
        hp_row.addWidget(QLabel("HP Current"))
        self.hp_current = QSpinBox(); self.hp_current.setRange(0, 999); self.hp_current.setValue(self.state.hp_current)
        self.hp_current.valueChanged.connect(lambda v: setattr(self.state, "hp_current", int(v)) or self.on_state_changed())
        hp_row.addWidget(self.hp_current, 1)

        hp_row.addWidget(QLabel("HP Max"))
        self.hp_max = QSpinBox(); self.hp_max.setRange(1, 999); self.hp_max.setValue(self.state.hp_max)
        self.hp_max.valueChanged.connect(self.on_hp_max_changed)
        hp_row.addWidget(self.hp_max, 1)

        btn_full = QPushButton("Full Heal"); btn_full.clicked.connect(self.full_heal)
        hp_row.addWidget(btn_full, 1)
        rl.addLayout(hp_row)

        token_row = QHBoxLayout()
        token_row.addWidget(QLabel("Burn Capacity"))
        self.burn_capacity = QSpinBox(); self.burn_capacity.setRange(0, 3); self.burn_capacity.setValue(self.state.burn_capacity)
        self.burn_capacity.valueChanged.connect(lambda v: setattr(self.state, "burn_capacity", int(v)) or self.on_state_changed())
        token_row.addWidget(self.burn_capacity, 1)

        token_row.addWidget(QLabel("Delay"))
        self.delay_tokens = QSpinBox(); self.delay_tokens.setRange(0, 99); self.delay_tokens.setValue(self.state.delay_tokens)
        self.delay_tokens.valueChanged.connect(lambda v: setattr(self.state, "delay_tokens", int(v)) or self.on_state_changed())
        token_row.addWidget(self.delay_tokens, 1)

        token_row.addWidget(QLabel("Malfunction"))
        self.malfunction_tokens = QSpinBox(); self.malfunction_tokens.setRange(0, 99); self.malfunction_tokens.setValue(self.state.malfunction_tokens)
        self.malfunction_tokens.valueChanged.connect(lambda v: setattr(self.state, "malfunction_tokens", int(v)) or self.on_state_changed())
        token_row.addWidget(self.malfunction_tokens, 1)

        btn_regen = QPushButton("SYSTEM REGEN (+5 HP, Burn→3)")
        btn_regen.clicked.connect(self.system_regen)
        token_row.addWidget(btn_regen, 2)

        rl.addLayout(token_row)
        sl.addWidget(resources_box)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setFont(QFont("Courier New", 11))
        outer.addWidget(self.console, 1)

        foot = QHBoxLayout()
        btn_txt = QPushButton("EXPORT LOG (.txt)"); btn_txt.clicked.connect(self.on_export_txt)
        btn_json = QPushButton("EXPORT LOG (.json)"); btn_json.clicked.connect(self.on_export_json)
        btn_resetlog = QPushButton("RESET LOG MEMORY"); btn_resetlog.clicked.connect(self.on_reset_log)
        foot.addWidget(btn_txt)
        foot.addWidget(btn_json)
        foot.addWidget(btn_resetlog)
        foot.addStretch(1)
        outer.addLayout(foot)

        self.console.append("> BOOT: MECH CONSOLE ONLINE.")
        self.console.append("> STATUS: trackers armed. awaiting draw.\n")

    def refresh_from_state(self):
        self.threat_label.setText(f"Threat Level: {self.state.threat_level}")
        with QSignalBlocker(self.tier_hearts):
            self.tier_hearts.setValue(self.state.suit_tiers["Hearts"])
        with QSignalBlocker(self.tier_spades):
            self.tier_spades.setValue(self.state.suit_tiers["Spades"])
        with QSignalBlocker(self.tier_clubs):
            self.tier_clubs.setValue(self.state.suit_tiers["Clubs"])
        with QSignalBlocker(self.tier_diamonds):
            self.tier_diamonds.setValue(self.state.suit_tiers["Diamonds"])

        with QSignalBlocker(self.hp_current):
            self.hp_current.setValue(self.state.hp_current)
        with QSignalBlocker(self.hp_max):
            self.hp_max.setValue(self.state.hp_max)
        with QSignalBlocker(self.burn_capacity):
            self.burn_capacity.setValue(self.state.burn_capacity)
        with QSignalBlocker(self.delay_tokens):
            self.delay_tokens.setValue(self.state.delay_tokens)
        with QSignalBlocker(self.malfunction_tokens):
            self.malfunction_tokens.setValue(self.state.malfunction_tokens)

    def on_mode_changed(self, text: str):
        self.state.mode = "Digital Deck" if "Digital" in text else "Physical Deck"
        self.console.append(f"> MODE SET: {self.state.mode}\n")
        self.on_state_changed()

    def adjust_threat(self, delta: int):
        self.state.threat_level = max(0, self.state.threat_level + delta)
        self.threat_label.setText(f"Threat Level: {self.state.threat_level}")
        self.on_state_changed()

    def add_threat_d3(self):
        inc = random.randint(1, 3)
        before = self.state.threat_level
        self.adjust_threat(inc)
        self.console.append(f"> THREAT UPDATE: +{inc} (1d3). {before} → {self.state.threat_level}\n")

    def reset_threat(self):
        self.state.threat_level = 0
        self.threat_label.setText("Threat Level: 0")
        self.console.append("> THREAT RESET: THREAT=0\n")
        self.on_state_changed()

    def set_suit_tier(self, suit: str, value: int):
        self.state.suit_tiers[suit] = int(value)
        self.on_state_changed()

    def on_hp_max_changed(self, new_max: int):
        self.state.hp_max = int(new_max)
        if self.state.hp_current > self.state.hp_max:
            self.state.hp_current = self.state.hp_max
            self.hp_current.setValue(self.state.hp_current)
        self.on_state_changed()

    def full_heal(self):
        self.state.hp_current = self.state.hp_max
        self.hp_current.setValue(self.state.hp_current)
        self.console.append(f"> COREFRAME: HP restored to FULL ({self.state.hp_current}/{self.state.hp_max}).\n")
        self.on_state_changed()

    def system_regen(self):
        before = self.state.hp_current
        after = min(self.state.hp_max, before + 5)
        self.state.hp_current = after
        self.hp_current.setValue(after)

        self.state.burn_capacity = 3
        self.burn_capacity.setValue(3)

        burned_count = len(self.state.burned)
        self.state.burned.clear()

        self.console.append("> SYSTEM REGEN: initiated.")
        self.console.append(f"> - HP: {before} → {after} (cap {self.state.hp_max})")
        self.console.append("> - Burn Capacity: reset to 3")
        if burned_count:
            self.console.append(f"> - Burned cards: {burned_count} cleared (reshuffle back into deck).")
        self.console.append("> STATUS: stable.\n")

        self.on_state_changed()

    # APPLY DRAW feeds pending draw, then auto-process + auto exposure
    def on_apply_draw(self):
        raw = self.card_draw_input.text()
        parsed = parse_card_draw(raw)
        if not parsed:
            QMessageBox.warning(self, "Invalid Draw", "Could not parse that draw.\nExamples: 9S, 10H, QD, JC, KH, JOKER")
            return
        suit, value = parsed

        si = self.suit_dd.findText(suit)
        if si >= 0:
            self.suit_dd.setCurrentIndex(si)
        vi = self.value_dd.findText(value)
        if vi >= 0:
            self.value_dd.setCurrentIndex(vi)

        self.state.pending_draw = (suit, value)
        self.state.pending_draw_raw = raw.strip()
        self.console.append(f"> INPUT PARSED: '{raw}' → {value} of {suit} :: pending draw updated.\n")

        if self.state.auto_process_enabled:
            consumed = self.coreframe_auto_process()
            if consumed:
                ta, hl = apply_exposure_ticks_if_needed(self.state)
                if ta or hl:
                    msg = f"> AUTO-EXPOSURE: +{ta} THREAT"
                    if hl:
                        msg += f" :: -{hl} HP (♥ exposed)"
                    self.console.append(msg + "\n")

        self.on_state_changed()

    def on_generate(self):
        biome = self.biome_dd.currentText()
        suit = self.suit_dd.currentText()
        value = self.value_dd.currentText()

        evt = data.generate_turn(
            biome=biome,
            suit=suit,
            value=value,
            mech_tier=self.state.mech_tier,
            threat_level=self.state.threat_level,
            suit_tiers=self.state.suit_tiers,
            boss_name=self.state.boss_name if self.state.boss_active else "",
            seed=None
        )

        entry = data.event_to_json_dict(evt)
        entry["dashboard"] = {
            "mode": self.state.mode,
            "hp_current": self.state.hp_current,
            "hp_max": self.state.hp_max,
            "burn_capacity": self.state.burn_capacity,
            "tokens": {"Delay": self.state.delay_tokens, "Malfunction": self.state.malfunction_tokens},
            "suit_tiers": dict(self.state.suit_tiers),
            "exposed": len(self.state.exposed),
        }
        self.turn_log.append(entry)

        self.console.append(
            f"> DASHBOARD: HP={self.state.hp_current}/{self.state.hp_max} :: Burn={self.state.burn_capacity} "
            f":: Tokens=Delay({self.state.delay_tokens}) Malfunction({self.state.malfunction_tokens}) :: Exposed({len(self.state.exposed)})"
        )
        self.console.append(evt.to_console_text())
        self.console.append("\n> STATUS: ready.\n")

        cursor = self.console.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.console.setTextCursor(cursor)

    def on_clear_screen(self):
        self.console.clear()
        self.console.append("> DISPLAY: cleared.")
        self.console.append("> STATUS: ready.\n")

    def on_reset_log(self):
        self.turn_log = []
        QMessageBox.information(self, "Log Reset", "Log memory cleared.")

    def on_export_txt(self):
        if not self.turn_log:
            QMessageBox.warning(self, "No Log", "No turns generated yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export TXT", "ubts_log.txt", "Text Files (*.txt)")
        if not path:
            return
        lines: List[str] = []
        for entry in self.turn_log:
            lines.append(f"[{entry['ts']}] :: BIOME={entry['biome']} :: DRAW={entry['value']} of {entry['suit']}")
            dash = entry.get("dashboard", {})
            if dash:
                t = dash.get("tokens", {})
                st = dash.get("suit_tiers", {})
                lines.append(
                    f"> DASHBOARD: MODE={dash.get('mode')} :: HP={dash.get('hp_current')}/{dash.get('hp_max')} :: Burn={dash.get('burn_capacity')} "
                    f":: Tokens=Delay({t.get('Delay',0)}) Malfunction({t.get('Malfunction',0)}) "
                    f":: TIERS=♥{st.get('Hearts',0)} ♠{st.get('Spades',0)} ♣{st.get('Clubs',0)} ♦{st.get('Diamonds',0)} "
                    f":: Exposed({dash.get('exposed',0)})"
                )
            lines.append(f"> {entry['header']}")
            for ln in entry["lines"]:
                lines.append(f"> {ln}")
            lines.append("> ACTION PROMPTS:")
            for a in entry["actions"]:
                lines.append(f"> - {a}")
            lines.append(f"> RESOLUTION PAYOFF: {entry['payoff']}")
            lines.append("")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        QMessageBox.information(self, "Exported", f"Exported TXT:\n{path}")

    def on_export_json(self):
        if not self.turn_log:
            QMessageBox.warning(self, "No Log", "No turns generated yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", "ubts_log.json", "JSON Files (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.turn_log, f, indent=2)
        QMessageBox.information(self, "Exported", f"Exported JSON:\n{path}")


# ============================================================
# Main Window
# ============================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Under the Burning Stars — Hybrid Digital Engine (Visual Solitaire Table)")
        self.resize(1400, 980)

        self.state = GameState()

        tabs = QTabWidget()
        self.setCentralWidget(tabs)

        self.coreframe_tab = CoreframeTab(self.state, self.console_log, self.refresh_all)
        self.console_tab = ConsoleTab(self.state, self.refresh_all, self.console_log, self.coreframe_tab.auto_process_pending)

        tabs.addTab(self.console_tab, "Mech Console")
        tabs.addTab(self.coreframe_tab, "Coreframe")

        self.setStyleSheet(MECH_CONSOLE_QSS)
        self.console_log("> BOOT: Visual Solitaire Table online.\n")

    def console_log(self, text: str):
        self.console_tab.console.append(text)

    def refresh_all(self):
        sync_suit_tiers_from_coreframe(self.state)
        self.console_tab.refresh_from_state()
        self.coreframe_tab.refresh()


def main():
    app = QApplication([])
    win = MainWindow()
    win.show()
    app.exec()


if __name__ == "__main__":
    main()