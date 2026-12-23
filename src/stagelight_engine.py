"""StageLight AI Auto-Plot, Cue Generation, Paperwork & 2D/3D Pre-vis Engine.

Reads a venue lighting specification (Phase 1) and a script+blocking JSON (Phase 2),
solves acting areas and McCandless/3-point lighting geometry within real venue
inventory & circuit limits, validates DMX/power/rigging safety (Phase 3), and
exports Excel/CSV paperwork, a 2D SVG plot, and an interactive 3D Three.js pre-vis (Phase 4).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill


# Standard 9-zone acting grid covering Pingtung Art Hall proscenium (11.9m W x ~8m D)
DEFAULT_9_ZONES = [
    {"id": "DSR", "label": "下右 DSR", "x": -3.6, "z": -1.5, "radius": 2.2},
    {"id": "DSC", "label": "下中 DSC", "x": 0.0, "z": -1.5, "radius": 2.2},
    {"id": "DSL", "label": "下左 DSL", "x": 3.6, "z": -1.5, "radius": 2.2},
    {"id": "CSR", "label": "中右 CSR", "x": -3.6, "z": -3.8, "radius": 2.2},
    {"id": "CS",  "label": "正中 CS",  "x": 0.0, "z": -3.8, "radius": 2.2},
    {"id": "CSL", "label": "中左 CSL", "x": 3.6, "z": -3.8, "radius": 2.2},
    {"id": "USR", "label": "上右 USR", "x": -3.6, "z": -6.0, "radius": 2.2},
    {"id": "USC", "label": "上中 USC", "x": 0.0, "z": -6.0, "radius": 2.2},
    {"id": "USL", "label": "上左 USL", "x": 3.6, "z": -6.0, "radius": 2.2},
]

GEL_PALETTE = {
    "R02":  {"name": "Bastard Amber (暖白)", "hex": "#ffdfb0"},
    "L201": {"name": "Full CTB (冷白/日光)", "hex": "#b7d8ff"},
    "R80":  {"name": "Primary Blue (深藍)", "hex": "#2563eb"},
    "R26":  {"name": "Light Red (正紅)", "hex": "#ef4444"},
    "R124": {"name": "Dark Green (深綠)", "hex": "#16a34a"},
    "R21":  {"name": "Golden Amber (夕陽金橘)", "hex": "#f97316"},
    "R54":  {"name": "Special Lavender (薰衣草紫)", "hex": "#c084fc"},
    "N/C":  {"name": "No Color (白光)", "hex": "#fff7ed"},
}


def dist_3d(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    """Compute Euclidean 3D distance in meters."""
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def hex_to_rgb_norm(hex_str: str) -> tuple[float, float, float]:
    """Convert #rrggbb to (r, g, b) in 0..1."""
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


class VenueContext:
    """Tracks mutable circuit, inventory, and DMX allocation for a venue."""

    def __init__(self, venue_spec: dict[str, Any]) -> None:
        self.spec = venue_spec
        self.positions = {p["id"]: p for p in venue_spec["positions"]}
        self.inventory = {item["id"]: dict(item) for item in venue_spec["inventory"]}
        self.remaining_qty = {k: v["totalQty"] for k, v in self.inventory.items()}
        self.used_circuits: dict[str, list[int]] = {pid: [] for pid in self.positions}
        self.next_dmx_addr = 1
        self.next_channel = 1

    def allocate_circuit(self, pos_id: str) -> int | None:
        """Pop next available dimmer circuit at position."""
        pos = self.positions[pos_id]
        for c in pos.get("circuits", []):
            if c not in self.used_circuits[pos_id]:
                self.used_circuits[pos_id].append(c)
                return c
        return None

    def take_fixture(self, fixture_id: str) -> tuple[dict[str, Any], bool]:
        """Allocate one fixture from inventory; returns (spec, is_rental)."""
        item = self.inventory[fixture_id]
        is_rental = self.remaining_qty[fixture_id] <= 0
        if not is_rental:
            self.remaining_qty[fixture_id] -= 1
        return item, is_rental

    def allocate_dmx(self, footprint: int) -> tuple[int, int]:
        """Allocate non-overlapping DMX Universe 1 address."""
        if footprint <= 0:
            return (0, 0)
        # Reserve DMX 1-20 (house lights) and 159-160 (LED 2-heads) in Universe 1 if needed,
        # start stage dimmer/fixture DMX from 21, skipping 159-160.
        if self.next_dmx_addr < 21:
            self.next_dmx_addr = 21
        while (
            self.next_dmx_addr <= 160 < self.next_dmx_addr + footprint
            or self.next_dmx_addr in (159, 160)
        ):
            self.next_dmx_addr = 161
        addr = self.next_dmx_addr
        self.next_dmx_addr += footprint
        return (1, addr)


def solve_acting_areas(blocking: dict[str, Any]) -> list[dict[str, Any]]:
    """Analyze blocking.json actors to mark active acting areas."""
    areas = [dict(z, activeCues=[]) for z in DEFAULT_9_ZONES]
    for cue in blocking.get("cues", []):
        for actor in cue.get("actors", []):
            ax, az = actor["x"], actor["z"]
            nearest = min(areas, key=lambda a: (a["x"] - ax) ** 2 + (a["z"] - az) ** 2)
            if cue["id"] not in nearest["activeCues"]:
                nearest["activeCues"].append(cue["id"])
    return areas


def add_fixture_entry(
    ctx: VenueContext,
    fixtures: list[dict[str, Any]],
    unit_counters: dict[str, int],
    *,
    pos_id: str,
    x: float,
    fixture_id: str,
    purpose: str,
    system: str,
    target_area: str,
    target_pos: list[float],
    gel: str,
    gobo: str = "",
) -> dict[str, Any]:
    """Create a fully populated fixture record with geometry, dimmer, and DMX."""
    pos = ctx.positions[pos_id]
    item, is_rental = ctx.take_fixture(fixture_id)
    dimmer = ctx.allocate_circuit(pos_id)
    if dimmer is None:
        # Fallback to stage floor pockets if a catwalk/batten runs out of circuits
        fallback_id = "BOOM_SL" if x >= 0 else "BOOM_SR"
        dimmer = ctx.allocate_circuit(fallback_id) or 0

    footprint = item.get("dmxChannels", 1)
    dmx_u, dmx_a = ctx.allocate_dmx(footprint)
    unit_counters[pos_id] += 1
    fx_pos = (round(x, 2), pos["y"], pos["z"])
    throw_d = round(dist_3d(fx_pos, tuple(target_pos)), 2)

    # 3-phase rotation R/S/T based on dimmer number
    phase = ["R", "S", "T"][(dimmer - 1) % 3] if dimmer > 0 else "R"

    entry = {
        "channel": ctx.next_channel,
        "unitNumber": unit_counters[pos_id],
        "positionId": pos_id,
        "x": fx_pos[0],
        "y": fx_pos[1],
        "z": fx_pos[2],
        "fixtureId": fixture_id,
        "model": item["model"],
        "wattage": item["wattage"],
        "weightKg": item["weightKg"],
        "beamAngleDeg": item["beamAngleDeg"],
        "gelFrameSize": item.get("gelFrameSize", ""),
        "purpose": purpose,
        "system": system,
        "targetArea": target_area,
        "targetPos": target_pos,
        "throwDistanceM": throw_d,
        "dimmer": dimmer,
        "phase": phase,
        "dmxUniverse": dmx_u,
        "dmxAddress": dmx_a,
        "dmxFootprint": footprint,
        "gel": gel,
        "gelHex": GEL_PALETTE.get(gel, GEL_PALETTE["N/C"])["hex"],
        "gobo": gobo,
        "isRental": is_rental,
    }
    ctx.next_channel += 1
    fixtures.append(entry)
    return entry


def auto_plot_stage(venue_spec: dict[str, Any], blocking: dict[str, Any]) -> dict[str, Any]:
    """Generate a complete McCandless + 3-point lighting plot for the venue and blocking."""
    ctx = VenueContext(venue_spec)
    areas = solve_acting_areas(blocking)
    fixtures: list[dict[str, Any]] = []
    unit_counters: dict[str, int] = defaultdict(int)

    # 1. Front Warm (45 deg from SL/FOH) & Front Cool (45 deg from SR/FOH)
    # Downstage (DSR, DSC, DSL) -> CW2 (ETC S4 10 deg, 10 units max) + CW1 (PAR N)
    # Mid/Upstage -> CW1 (PAR N) & Box Booms (PAR N)
    for area in areas:
        aid = area["id"]
        tx, tz = area["x"], area["z"]
        target = [tx, 1.5, tz]  # actor face height

        if aid.startswith("DS"):
            # Use CW2 ETC S4 10° for crisp front key on downstage
            add_fixture_entry(
                ctx, fixtures, unit_counters,
                pos_id="CW2", x=max(-5.5, min(5.5, tx + 3.2)),
                fixture_id="s4_10",
                purpose=f"{aid} 正面暖光 (McCandless Warm)",
                system="front_warm", target_area=aid, target_pos=target, gel="R02",
            )
            add_fixture_entry(
                ctx, fixtures, unit_counters,
                pos_id="CW2", x=max(-5.5, min(5.5, tx - 3.2)),
                fixture_id="s4_10",
                purpose=f"{aid} 正面冷光 (McCandless Cool)",
                system="front_cool", target_area=aid, target_pos=target, gel="L201",
            )
        elif aid.startswith("CS"):
            add_fixture_entry(
                ctx, fixtures, unit_counters,
                pos_id="CW1", x=max(-5.5, min(5.5, tx + 3.0)),
                fixture_id="par64_n",
                purpose=f"{aid} 正面暖光",
                system="front_warm", target_area=aid, target_pos=target, gel="R02",
            )
            add_fixture_entry(
                ctx, fixtures, unit_counters,
                pos_id="CW1", x=max(-5.5, min(5.5, tx - 3.0)),
                fixture_id="par64_n",
                purpose=f"{aid} 正面冷光",
                system="front_cool", target_area=aid, target_pos=target, gel="L201",
            )
        else:  # US zones
            add_fixture_entry(
                ctx, fixtures, unit_counters,
                pos_id="LX1", x=max(-5.8, min(5.8, tx + 2.5)),
                fixture_id="s4_19",
                purpose=f"{aid} 內區正面暖光",
                system="front_warm", target_area=aid, target_pos=target, gel="R02",
            )
            add_fixture_entry(
                ctx, fixtures, unit_counters,
                pos_id="LX1", x=max(-5.8, min(5.8, tx - 2.5)),
                fixture_id="s4_19",
                purpose=f"{aid} 內區正面冷光",
                system="front_cool", target_area=aid, target_pos=target, gel="L201",
            )

    # 2. Backlight / Top Wash from LX2 (for DS), LX3 (for CS), LX4 (for US)
    back_map = [
        ("DSR", "LX2", "fresnel_moonlight", "R21"),
        ("DSC", "LX2", "fresnel_moonlight", "R21"),
        ("DSL", "LX2", "fresnel_moonlight", "R21"),
        ("CSR", "LX3", "fresnel_moonlight", "R54"),
        ("CS",  "LX3", "fresnel_moonlight", "R54"),
        ("CSL", "LX3", "fresnel_moonlight", "R54"),
        ("USR", "LX4", "fresnel_filmgear",  "R80"),
        ("USC", "LX4", "fresnel_filmgear",  "R80"),
        ("USL", "LX4", "fresnel_filmgear",  "R80"),
    ]
    area_by_id = {a["id"]: a for a in areas}
    for aid, pos_id, fx_id, gel in back_map:
        a = area_by_id[aid]
        add_fixture_entry(
            ctx, fixtures, unit_counters,
            pos_id=pos_id, x=a["x"],
            fixture_id=fx_id,
            purpose=f"{aid} 逆光/頂光 Backlight",
            system="backlight", target_area=aid, target_pos=[a["x"], 1.2, a["z"]], gel=gel,
        )

    # 3. High Sidelight (Box Booms & Side Booms) for dramatic sculpting
    for box_id, sx, gel in [("BOX_L", 7.2, "R21"), ("BOX_R", -7.2, "R80")]:
        for z_t, label in [(-1.5, "下舞台"), (-3.8, "中舞台")]:
            add_fixture_entry(
                ctx, fixtures, unit_counters,
                pos_id=box_id, x=sx,
                fixture_id="par64_n",
                purpose=f"{label} 包廂側光 ({box_id})",
                system="sidelight", target_area="ALL", target_pos=[0.0, 1.4, z_t], gel=gel,
            )

    # 4. CYC Wash on LX5 (2x 4-cell CYC Lights = 8 dimmer channels: R, G, B, Amber)
    cyc_colors = [("R26", "天幕紅"), ("R124", "天幕綠"), ("R80", "天幕藍"), ("R21", "天幕琥珀")]
    for idx, (gel, cname) in enumerate(cyc_colors):
        for side_x, side_lbl in [(-2.8, "SR"), (2.8, "SL")]:
            # Each cell is 1000W on its own circuit
            pos = ctx.positions["LX5"]
            dimmer = ctx.allocate_circuit("LX5") or 0
            dmx_u, dmx_a = ctx.allocate_dmx(1)
            unit_counters["LX5"] += 1
            fixtures.append({
                "channel": ctx.next_channel,
                "unitNumber": unit_counters["LX5"],
                "positionId": "LX5",
                "x": round(side_x + (idx - 1.5) * 0.4, 2),
                "y": pos["y"],
                "z": pos["z"],
                "fixtureId": "cyc_4cell",
                "model": "CYC Light 1000W (單格)",
                "wattage": 1000,
                "weightKg": 4.5,
                "beamAngleDeg": 70,
                "gelFrameSize": "30cm x 30cm",
                "purpose": f"{cname} ({side_lbl})",
                "system": "cyc",
                "targetArea": "CYC",
                "targetPos": [side_x, 3.0, -8.92],
                "throwDistanceM": round(dist_3d((side_x, pos["y"], pos["z"]), (side_x, 3.0, -8.92)), 2),
                "dimmer": dimmer,
                "phase": ["R", "S", "T"][(dimmer - 1) % 3] if dimmer > 0 else "R",
                "dmxUniverse": dmx_u,
                "dmxAddress": dmx_a,
                "dmxFootprint": 1,
                "gel": gel,
                "gelHex": GEL_PALETTE[gel]["hex"],
                "gobo": "",
                "isRental": False,
            })
            ctx.next_channel += 1

    # 5. Center Front Special (ETC S4 26° on LX1) & Follow Spot (FS_BOOTH)
    add_fixture_entry(
        ctx, fixtures, unit_counters,
        pos_id="CW1", x=0.0,
        fixture_id="s4_26",
        purpose="DSC 重點聚光 Special",
        system="special", target_area="DSC", target_pos=[0.0, 1.5, -1.6], gel="R02",
    )
    add_fixture_entry(
        ctx, fixtures, unit_counters,
        pos_id="FS_BOOTH", x=0.0,
        fixture_id="followspot_lycian",
        purpose="追蹤燈 Follow Spot (手動)",
        system="followspot", target_area="DYNAMIC", target_pos=[0.0, 1.5, -2.5], gel="N/C",
    )

    audit = validate_plot(venue_spec, fixtures)
    return {
        "venueId": venue_spec["venueId"],
        "projectTitle": blocking["projectTitle"],
        "actingAreas": areas,
        "fixtures": fixtures,
        "audit": audit,
    }


def validate_plot(venue_spec: dict[str, Any], fixtures: list[dict[str, Any]]) -> dict[str, Any]:
    """Phase 3 safety & technical validator: DMX collisions, dimmer load, 3-phase balance, batten load."""
    positions = {p["id"]: p for p in venue_spec["positions"]}
    max_dimmer_w = venue_spec["dimmers"]["maxWattagePerDimmer"]

    # DMX collision check
    dmx_map: dict[tuple[int, int], list[int]] = defaultdict(list)
    for f in fixtures:
        if f["dmxUniverse"] > 0:
            for offset in range(f["dmxFootprint"]):
                dmx_map[(f["dmxUniverse"], f["dmxAddress"] + offset)].append(f["channel"])
    dmx_collisions = [
        {"universe": u, "address": a, "channels": chs}
        for (u, a), chs in dmx_map.items() if len(chs) > 1
    ]

    # Dimmer load check
    dimmer_loads: dict[int, int] = defaultdict(int)
    phase_loads: dict[str, int] = {"R": 0, "S": 0, "T": 0}
    for f in fixtures:
        if f["dimmer"] > 0:
            dimmer_loads[f["dimmer"]] += f["wattage"]
            phase_loads[f["phase"]] += f["wattage"]
    dimmer_overloads = [
        {"dimmer": d, "wattage": w, "limit": max_dimmer_w}
        for d, w in dimmer_loads.items() if w > max_dimmer_w
    ]

    # Batten weight check
    pos_weights: dict[str, float] = defaultdict(float)
    for f in fixtures:
        pos_weights[f["positionId"]] += f["weightKg"]
    weight_summary = []
    weight_overloads = []
    for pid, w in sorted(pos_weights.items()):
        limit = positions[pid].get("maxLoadKg", 9999)
        weight_summary.append({"positionId": pid, "weightKg": round(w, 1), "maxLoadKg": limit})
        if w > limit:
            weight_overloads.append({"positionId": pid, "weightKg": round(w, 1), "maxLoadKg": limit})

    rentals = [f for f in fixtures if f["isRental"]]
    total_kw = round(sum(f["wattage"] for f in fixtures) / 1000.0, 2)

    return {
        "totalFixtures": len(fixtures),
        "totalConnectedKW": total_kw,
        "dmxCollisions": dmx_collisions,
        "dimmerOverloads": dimmer_overloads,
        "weightOverloads": weight_overloads,
        "weightByPosition": weight_summary,
        "phaseLoadsW": phase_loads,
        "rentalCount": len(rentals),
        "rentalItems": [{"channel": r["channel"], "model": r["model"], "positionId": r["positionId"]} for r in rentals],
        "passed": (len(dmx_collisions) == 0 and len(dimmer_overloads) == 0 and len(weight_overloads) == 0),
    }


def generate_cues(blocking: dict[str, Any], plot: dict[str, Any]) -> dict[str, Any]:
    """Phase 2 Script-to-Cue generator linking actor positions & mood to fixture channels."""
    areas = plot["actingAreas"]
    fixtures = plot["fixtures"]
    cues_out = []

    for bcue in blocking.get("cues", []):
        mood = bcue.get("mood", "bright_cheerful")
        specials = bcue.get("specials", [])
        channels: dict[str, int] = {}

        if "blackout" in specials or mood == "blackout":
            for f in fixtures:
                channels[str(f["channel"])] = 0
            cues_out.append({
                "cueId": bcue["id"],
                "blockingCueId": bcue["id"],
                "scene": bcue["scene"],
                "triggerLine": bcue.get("triggerLine", ""),
                "mood": mood,
                "timeOfDay": bcue.get("timeOfDay", ""),
                "fadeInSec": bcue.get("fadeInSec", 0.5),
                "fadeOutSec": bcue.get("fadeOutSec", 0.5),
                "cycColor": bcue.get("cycColor", "#05070b"),
                "ambientLevel": 0.02,
                "followSpotTarget": None,
                "channels": channels,
            })
            continue

        # Determine which acting areas have actors in this cue
        active_areas = set()
        for actor in bcue.get("actors", []):
            ax, az = actor["x"], actor["z"]
            nearest = min(areas, key=lambda a: (a["x"] - ax) ** 2 + (a["z"] - az) ** 2)
            active_areas.add(nearest["id"])

        # Mood-driven intensity ratios
        warm_active, cool_active, back_lvl, side_lvl, ambient = 80, 65, 60, 45, 0.25
        if mood == "hopeful_cool_warm":
            warm_active, cool_active, back_lvl, side_lvl, ambient = 65, 80, 55, 40, 0.20
        elif mood == "bright_cheerful":
            warm_active, cool_active, back_lvl, side_lvl, ambient = 90, 85, 70, 55, 0.35
        elif mood == "romantic_warm":
            warm_active, cool_active, back_lvl, side_lvl, ambient = 85, 35, 80, 75, 0.18
        elif mood == "dramatic_tense":
            warm_active, cool_active, back_lvl, side_lvl, ambient = 20, 45, 75, 85, 0.10
        elif mood == "warm_finale":
            warm_active, cool_active, back_lvl, side_lvl, ambient = 95, 80, 85, 70, 0.38

        cyc_r, cyc_g, cyc_b = hex_to_rgb_norm(bcue.get("cycColor", "#3b6998"))

        for f in fixtures:
            ch = str(f["channel"])
            sys_type = f["system"]
            in_area = f["targetArea"] in active_areas

            if sys_type == "front_warm":
                channels[ch] = warm_active if in_area else (25 if mood == "bright_cheerful" else 0)
            elif sys_type == "front_cool":
                channels[ch] = cool_active if in_area else (25 if mood == "bright_cheerful" else 0)
            elif sys_type == "backlight":
                channels[ch] = back_lvl if in_area else 15
            elif sys_type == "sidelight":
                channels[ch] = side_lvl
            elif sys_type == "cyc":
                if f["gel"] == "R26":
                    channels[ch] = int(round(cyc_r * 100))
                elif f["gel"] == "R124":
                    channels[ch] = int(round(cyc_g * 100))
                elif f["gel"] == "R80":
                    channels[ch] = int(round(cyc_b * 100))
                else:
                    channels[ch] = int(round(max(0.0, (cyc_r + cyc_g - cyc_b) * 0.5) * 100))
            elif sys_type == "special":
                channels[ch] = 95 if "center_front_special" in specials else 0
            elif sys_type == "followspot":
                channels[ch] = 100 if "followspot" in specials else 0

        cues_out.append({
            "cueId": bcue["id"],
            "blockingCueId": bcue["id"],
            "scene": bcue["scene"],
            "triggerLine": bcue.get("triggerLine", ""),
            "mood": mood,
            "timeOfDay": bcue.get("timeOfDay", ""),
            "fadeInSec": bcue.get("fadeInSec", 3.0),
            "fadeOutSec": bcue.get("fadeOutSec", 3.0),
            "cycColor": bcue.get("cycColor", "#3b6998"),
            "ambientLevel": ambient,
            "followSpotTarget": bcue.get("followSpotTarget"),
            "channels": channels,
        })

    return {"projectTitle": blocking["projectTitle"], "cues": cues_out}


def export_paperwork(plot: dict[str, Any], cues: dict[str, Any], out_dir: Path) -> None:
    """Phase 3: Export multi-sheet Excel paperwork and EOS-compatible Patch CSV."""
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def style_headers(ws: Any, headers: list[str]) -> None:
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")

    # Sheet 1: Instrument Schedule
    ws1 = wb.active
    ws1.title = "Instrument Schedule"
    style_headers(ws1, ["Position", "Unit#", "Channel", "Dimmer", "DMX", "Model", "Watt", "Gel", "Gobo", "Frame", "Purpose", "Throw(m)", "Rental?"])
    for f in sorted(plot["fixtures"], key=lambda x: (x["positionId"], x["unitNumber"])):
        dmx_str = f"{f['dmxUniverse']}.{f['dmxAddress']}" if f["dmxUniverse"] > 0 else "Manual"
        ws1.append([
            f["positionId"], f["unitNumber"], f["channel"], f["dimmer"], dmx_str,
            f["model"], f["wattage"], f["gel"], f.get("gobo") or "-", f["gelFrameSize"], f["purpose"],
            f["throwDistanceM"], "YES" if f["isRental"] else "NO",
        ])

    # Sheet 2: Channel Hookup & Patch
    ws2 = wb.create_sheet("Channel Hookup")
    style_headers(ws2, ["Channel", "Dimmer", "Phase", "DMX Univ", "DMX Addr", "Position", "Model", "Purpose", "Gel", "Gobo"])
    for f in sorted(plot["fixtures"], key=lambda x: x["channel"]):
        ws2.append([
            f["channel"], f["dimmer"], f["phase"], f["dmxUniverse"], f["dmxAddress"],
            f["positionId"], f["model"], f["purpose"], f["gel"], f.get("gobo") or "-",
        ])

    # Sheet 3: Color & Gobo Call
    ws3 = wb.create_sheet("Color & Gobo Call")
    style_headers(ws3, ["Type", "Code", "Name / Spec", "Frame / Holder", "Quantity Needed"])
    gel_counts: dict[tuple[str, str], int] = defaultdict(int)
    gobo_counts: dict[str, int] = defaultdict(int)
    for f in plot["fixtures"]:
        if f["gel"] != "N/C":
            gel_counts[(f["gel"], f["gelFrameSize"])] += 1
        if f.get("gobo"):
            gobo_counts[f["gobo"]] += 1
    for (gel, frame), qty in sorted(gel_counts.items()):
        gname = GEL_PALETTE.get(gel, {}).get("name", gel)
        ws3.append(["Gel", gel, gname, frame, qty])
    for gobo, qty in sorted(gobo_counts.items()):
        ws3.append(["Gobo", gobo, f"Gobo Pattern: {gobo}", "A-size Holder", qty])

    # Sheet 4: Power & Safety Audit
    ws4 = wb.create_sheet("Power & Safety Audit")
    audit = plot["audit"]
    style_headers(ws4, ["Check Item", "Status / Value", "Details"])
    ws4.append(["Overall Safety Check", "PASS" if audit["passed"] else "FAIL", f"Total {audit['totalFixtures']} fixtures, {audit['totalConnectedKW']} kW"])
    ws4.append(["DMX Collisions", len(audit["dmxCollisions"]), json.dumps(audit["dmxCollisions"], ensure_ascii=False)])
    ws4.append(["Dimmer Overloads (>2000W)", len(audit["dimmerOverloads"]), json.dumps(audit["dimmerOverloads"], ensure_ascii=False)])
    ws4.append(["Batten Weight Overloads", len(audit["weightOverloads"]), json.dumps(audit["weightOverloads"], ensure_ascii=False)])
    ws4.append(["3-Phase Balance (W)", json.dumps(audit["phaseLoadsW"]), "R / S / T"])
    ws4.append(["Rental Gap Count", audit["rentalCount"], json.dumps(audit["rentalItems"], ensure_ascii=False)])
    for pw in audit["weightByPosition"]:
        ws4.append([f"Rigging Load: {pw['positionId']}", f"{pw['weightKg']} / {pw['maxLoadKg']} kg", "OK" if pw["weightKg"] <= pw["maxLoadKg"] else "OVERLOAD"])

    # Sheet 5: Cue Sheet
    ws5 = wb.create_sheet("Cue Sheet")
    style_headers(ws5, ["Cue", "Scene", "Mood", "FX", "Trigger Line", "Fade In(s)", "Fade Out(s)", "CYC Color", "FollowSpot"])
    for c in cues["cues"]:
        ws5.append([
            c["cueId"], c["scene"], c["mood"], c.get("fx") or "none", c["triggerLine"],
            c["fadeInSec"], c["fadeOutSec"], c["cycColor"], c["followSpotTarget"] or "-",
        ])

    xlsx_path = out_dir / "lighting_paperwork.xlsx"
    wb.save(xlsx_path)

    # EOS-compatible Patch CSV
    csv_path = out_dir / "patch_eos.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fp:
        writer = csv.writer(fp)
        writer.writerow(["CHANNEL", "ADDRESS", "FIXTURE_TYPE", "LABEL", "GEL", "POSITION"])
        for f in sorted(plot["fixtures"], key=lambda x: x["channel"]):
            addr = f"{f['dmxUniverse']}/{f['dmxAddress']}" if f["dmxUniverse"] > 0 else ""
            writer.writerow([f["channel"], addr, f["model"], f["purpose"], f["gel"], f["positionId"]])


def export_2d_svg(venue_spec: dict[str, Any], plot: dict[str, Any], out_dir: Path) -> None:
    """Phase 4: Export scaled 2D SVG Lighting Plot (Top-down Plan View)."""
    # Map stage meters to SVG pixels: scale = 32 px/m, origin at (520, 420)
    # X: +SL right (+x), -SR left (-x); Z: +FOH down (+z), -Upstage up (-z)
    S = 32.0
    OX, OY = 520.0, 380.0

    def pt(x: float, z: float) -> tuple[float, float]:
        return (OX + x * S, OY + z * S)

    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="920" viewBox="0 0 1040 920" style="background:#0f172a;font-family:Microsoft JhengHei,sans-serif;">',
        f'<text x="24" y="34" fill="#f8fafc" font-size="20" font-weight="bold">{venue_spec["venueName"]} — 2D 舞台燈位圖 ({plot["projectTitle"]})</text>',
        '<text x="24" y="56" fill="#94a3b8" font-size="12">比例尺 1m = 32px | 原點 PL×CL | 圖例：圓形=Profile / 方形=Fresnel / 六角=PAR / 黃條=CYC</text>',
    ]

    # Stage floor rectangle (29.56m x 9.6m from z=0 to z=-9.6)
    sx0, sy0 = pt(-14.78, -9.6)
    lines.append(f'<rect x="{sx0:.1f}" y="{sy0:.1f}" width="{29.56*S:.1f}" height="{9.6*S:.1f}" fill="#1e293b" stroke="#475569" stroke-width="2"/>')

    # Proscenium walls & PL line
    px_l, py_pl = pt(-14.78, 0)
    px_pl_l, _ = pt(-5.95, 0)
    px_pl_r, _ = pt(5.95, 0)
    lines.append(f'<line x1="{px_l:.1f}" y1="{py_pl:.1f}" x2="{px_pl_l:.1f}" y2="{py_pl:.1f}" stroke="#64748b" stroke-width="8"/>')
    lines.append(f'<line x1="{px_pl_r:.1f}" y1="{py_pl:.1f}" x2="{OX+14.78*S:.1f}" y2="{py_pl:.1f}" stroke="#64748b" stroke-width="8"/>')
    lines.append(f'<line x1="{px_pl_l:.1f}" y1="{py_pl:.1f}" x2="{px_pl_r:.1f}" y2="{py_pl:.1f}" stroke="#ef4444" stroke-width="2" stroke-dasharray="6,4"/>')
    lines.append(f'<text x="{px_pl_r+6:.1f}" y="{py_pl-4:.1f}" fill="#ef4444" font-size="11">PL (0m)</text>')

    # Acting areas
    for a in plot["actingAreas"]:
        ax, ay = pt(a["x"], a["z"])
        r = a["radius"] * S
        lines.append(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="{r:.1f}" fill="none" stroke="#334155" stroke-width="1.5" stroke-dasharray="4,4"/>')
        lines.append(f'<text x="{ax:.1f}" y="{ay+4:.1f}" fill="#64748b" font-size="11" text-anchor="middle">{a["id"]}</text>')

    # Lighting positions (bars)
    for p in venue_spec["positions"]:
        if p["type"] in ("electric_batten", "foh_catwalk"):
            x1, y1 = pt(-p["lengthM"] / 2, p["z"])
            x2, y2 = pt(p["lengthM"] / 2, p["z"])
            lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#f59e0b" stroke-width="3" opacity="0.65"/>')
            lines.append(f'<text x="{x1-6:.1f}" y="{y1+4:.1f}" fill="#fbbf24" font-size="11" text-anchor="end">{p["id"]} ({p["z"]}m)</text>')

    # Fixtures & throw vectors
    for f in plot["fixtures"]:
        fx, fy = pt(f["x"], f["z"])
        tx, ty = pt(f["targetPos"][0], f["targetPos"][2])
        lines.append(f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{f["gelHex"]}" stroke-width="0.9" opacity="0.35"/>')
        lines.append(f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="8" fill="{f["gelHex"]}" stroke="#0f172a" stroke-width="1.5"/>')
        lines.append(f'<text x="{fx:.1f}" y="{fy+3:.1f}" fill="#0f172a" font-size="8" font-weight="bold" text-anchor="middle">{f["channel"]}</text>')

    lines.append("</svg>")
    (out_dir / "lighting_plot_2d.svg").write_text("\n".join(lines), encoding="utf-8")


def export_3d_previs_html(
    venue_spec: dict[str, Any],
    blocking: dict[str, Any],
    plot: dict[str, Any],
    cues: dict[str, Any],
    out_dir: Path,
) -> None:
    """Phase 4: Generate standalone interactive Three.js 3D StageLight Pre-vis HTML."""
    data_blob = json.dumps(
        {"venue": venue_spec, "blocking": blocking, "plot": plot, "cues": cues},
        ensure_ascii=False,
    )
    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<title>{venue_spec["venueName"]} — StageLight 3D 燈光預演室</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: "Microsoft JhengHei", sans-serif; background: #090b10; color: #e2e8f0; overflow: hidden; }}
  #canvas-container {{ width: 100vw; height: 100vh; }}
  .panel {{ position: fixed; background: rgba(15, 20, 28, 0.88); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.12); border-radius: 10px; padding: 12px 14px; z-index: 10; }}
  #header {{ top: 14px; left: 14px; max-width: 380px; }}
  #header h1 {{ font-size: 15px; color: #fff; margin-bottom: 4px; }}
  #header p {{ font-size: 11.5px; color: #94a3b8; line-height: 1.45; }}
  #controls {{ top: 14px; right: 14px; width: 290px; max-height: calc(100vh - 28px); overflow-y: auto; }}
  .sec-title {{ font-size: 11px; color: #94a3b8; font-weight: 700; margin: 10px 0 6px; letter-spacing: 0.05em; }}
  .cue-btn {{ display: block; width: 100%; text-align: left; padding: 7px 9px; margin-bottom: 5px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.12); background: rgba(255,255,255,0.06); color: #e2e8f0; cursor: pointer; font-size: 12px; }}
  .cue-btn.active {{ background: #2563eb; border-color: #60a5fa; color: #fff; font-weight: 600; }}
  .btn-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
  button.sm {{ padding: 6px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.12); background: rgba(255,255,255,0.07); color: #e2e8f0; cursor: pointer; font-size: 11.5px; }}
  #cue-banner {{ bottom: 14px; left: 14px; max-width: 560px; font-size: 12.5px; line-height: 1.5; }}
  #cue-banner .tag {{ display: inline-block; padding: 2px 7px; border-radius: 4px; background: #1d4ed8; color: #fff; font-weight: 600; font-size: 11px; margin-right: 6px; }}
</style>
</head>
<body>
<div id="canvas-container"></div>
<div id="header" class="panel">
  <h1>StageLight 3D 燈光預演 — {venue_spec["venueName"]}</h1>
  <p>劇目：{blocking["projectTitle"]} | 總燈具：{plot["audit"]["totalFixtures"]} 盞 | 總功率：{plot["audit"]["totalConnectedKW"]} kW | 稽核：{"✅ 通過" if plot["audit"]["passed"] else "⚠️ 需檢查"}</p>
</div>
<div id="controls" class="panel">
  <div class="sec-title">視角切換</div>
  <div class="btn-row">
    <button class="sm" onclick="setCam(0, 5.5, 16, 0, 1.5, -3)">導演席視角</button>
    <button class="sm" onclick="setCam(0, 22, -3.5, 0, 0, -3.5)">俯視燈位圖</button>
    <button class="sm" onclick="setCam(13, 4.5, -3, 0, 1.5, -3)">左側台 SL</button>
    <button class="sm" onclick="setCam(-13, 4.5, -3, 0, 1.5, -3)">右側台 SR</button>
  </div>
  <div class="sec-title">顯示選項</div>
  <label style="font-size:12px;display:flex;justify-content:space-between;padding:4px 0;">
    <span>顯示體積光錐</span>
    <input type="checkbox" id="toggle-cones" checked onchange="toggleCones(this.checked)" />
  </label>
  <div class="sec-title">燈光 Cue List（點擊切換）</div>
  <div id="cue-list"></div>
</div>
<div id="cue-banner" class="panel"></div>

<script type="importmap">
{{
  "imports": {{
    "three": "https://unpkg.com/three@0.164.1/build/three.module.js",
    "three/addons/": "https://unpkg.com/three@0.164.1/examples/jsm/"
  }}
}}
</script>
<script type="module">
import * as THREE from 'three';
import {{ OrbitControls }} from 'three/addons/controls/OrbitControls.js';

const DATA = {data_blob};
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x090b10);

const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 150);
camera.position.set(0, 5.5, 16);

const renderer = new THREE.WebGLRenderer({{ antialias: true }});
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
document.getElementById('canvas-container').appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 1.5, -3);
controls.update();

window.setCam = (x, y, z, tx, ty, tz) => {{
  camera.position.set(x, y, z);
  controls.target.set(tx, ty, tz);
  controls.update();
}};

const ambLight = new THREE.AmbientLight(0xffffff, 0.25);
scene.add(ambLight);

// Stage Floor + Proscenium + CYC
const floor = new THREE.Mesh(
  new THREE.BoxGeometry(29.56, 0.6, 9.6),
  new THREE.MeshStandardMaterial({{ color: 0x26201b, roughness: 0.85 }})
);
floor.position.set(0, -0.3, -4.8);
floor.receiveShadow = true;
scene.add(floor);

const cycMat = new THREE.MeshStandardMaterial({{ color: 0x3b6998, emissive: 0x102030, roughness: 0.9 }});
const cyc = new THREE.Mesh(new THREE.PlaneGeometry(12.0, 7.0), cycMat);
cyc.position.set(0, 3.5, -8.92);
scene.add(cyc);

// Proscenium frame
const prosMat = new THREE.MeshStandardMaterial({{ color: 0x1e222b, roughness: 0.9 }});
[[8.83, 13.7, 0.45, 10.365, 6.85, 0], [8.83, 13.7, 0.45, -10.365, 6.85, 0], [11.9, 7.2, 0.45, 0, 10.1, 0]].forEach(b => {{
  const m = new THREE.Mesh(new THREE.BoxGeometry(b[0], b[1], b[2]), prosMat);
  m.position.set(b[3], b[4], b[5]);
  scene.add(m);
}});

// Grid
const grid = new THREE.GridHelper(30, 30, 0x334155, 0x1e293b);
grid.position.set(0, 0.01, -4.8);
scene.add(grid);

// Lighting bars
DATA.venue.positions.forEach(p => {{
  if (p.type === 'electric_batten' || p.type === 'foh_catwalk') {{
    const bar = new THREE.Mesh(
      new THREE.CylinderGeometry(0.04, 0.04, p.lengthM, 8),
      new THREE.MeshStandardMaterial({{ color: 0xf59e0b }})
    );
    bar.rotation.z = Math.PI / 2;
    bar.position.set(0, p.y, p.z);
    scene.add(bar);
  }}
}});

// Fixtures + SpotLights + Volumetric Cones
const fixtureRig = {{}};
const conesGroup = new THREE.Group();
scene.add(conesGroup);

DATA.plot.fixtures.forEach(f => {{
  const housing = new THREE.Mesh(
    new THREE.BoxGeometry(0.24, 0.24, 0.35),
    new THREE.MeshStandardMaterial({{ color: 0x111827, emissive: new THREE.Color(f.gelHex), emissiveIntensity: 0.2 }})
  );
  housing.position.set(f.x, f.y, f.z);
  housing.lookAt(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  scene.add(housing);

  const angleRad = THREE.MathUtils.degToRad(Math.min(55, Math.max(8, f.beamAngleDeg * 0.6)));
  const spot = new THREE.SpotLight(new THREE.Color(f.gelHex), 0, 32, angleRad, 0.45, 1.2);
  spot.position.set(f.x, f.y, f.z);
  spot.target.position.set(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  scene.add(spot);
  scene.add(spot.target);

  // Volumetric cone
  const len = f.throwDistanceM || 8;
  const r = Math.tan(angleRad) * len * 0.7;
  const coneGeo = new THREE.ConeGeometry(r, len, 16, 1, true);
  coneGeo.translate(0, -len / 2, 0);
  coneGeo.rotateX(-Math.PI / 2);
  const coneMat = new THREE.MeshBasicMaterial({{ color: f.gelHex, transparent: true, opacity: 0.0, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending }});
  const cone = new THREE.Mesh(coneGeo, coneMat);
  cone.position.set(f.x, f.y, f.z);
  cone.lookAt(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  conesGroup.add(cone);

  fixtureRig[String(f.channel)] = {{ spec: f, spot, cone, currentLvl: 0, targetLvl: 0 }};
}});

window.toggleCones = (v) => {{ conesGroup.visible = v; }};

// Actors & Props
const actorMeshes = {{}};
const charColors = Object.fromEntries(DATA.blocking.characters.map(c => [c.name, c.color]));
DATA.blocking.characters.forEach(c => {{
  const grp = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.25, c.height - 0.3, 12), new THREE.MeshStandardMaterial({{ color: c.color }}));
  body.position.y = (c.height - 0.3) / 2;
  body.castShadow = true;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.15, 12, 12), new THREE.MeshStandardMaterial({{ color: 0xfde68a }}));
  head.position.y = c.height - 0.15;
  grp.add(body, head);
  grp.visible = false;
  scene.add(grp);
  actorMeshes[c.name] = grp;
}});
const propsGroup = new THREE.Group();
scene.add(propsGroup);

// Cue UI
const cueListEl = document.getElementById('cue-list');
let activeCueIdx = 0;
function applyCue(idx) {{
  activeCueIdx = idx;
  const cue = DATA.cues.cues[idx];
  const bcue = DATA.blocking.cues[idx];
  document.querySelectorAll('.cue-btn').forEach((b, i) => b.classList.toggle('active', i === idx));

  ambLight.intensity = cue.ambientLevel;
  cycMat.color.set(cue.cycColor);
  cycMat.emissive.set(cue.cycColor).multiplyScalar(0.35);

  Object.entries(fixtureRig).forEach(([ch, rig]) => {{
    rig.targetLvl = (cue.channels[ch] || 0) / 100.0;
    if (rig.spec.system === 'followspot' && cue.followSpotTarget) {{
      const a = bcue.actors.find(x => x.name === cue.followSpotTarget);
      if (a) {{
        rig.spot.target.position.set(a.x, 1.4, a.z);
        rig.cone.lookAt(a.x, 1.4, a.z);
      }}
    }}
  }});

  // Actors & Props
  Object.values(actorMeshes).forEach(m => m.visible = false);
  bcue.actors.forEach(a => {{
    const m = actorMeshes[a.name];
    if (m) {{ m.visible = true; m.position.set(a.x, 0, a.z); m.rotation.y = a.facing || 0; }}
  }});
  propsGroup.clear();
  (bcue.props || []).forEach(p => {{
    const m = new THREE.Mesh(new THREE.BoxGeometry(p.w, p.h, p.d), new THREE.MeshStandardMaterial({{ color: p.color }}));
    m.position.set(p.x, p.h / 2, p.z);
    m.rotation.y = p.rotY || 0;
    m.castShadow = true; m.receiveShadow = true;
    propsGroup.add(m);
  }});

  document.getElementById('cue-banner').innerHTML = `
    <span class="tag">${{cue.cueId}}</span> <b>${{cue.scene}}</b> (Fade ${{cue.fadeInSec}}s)<br/>
    <span style="color:#94a3b8">${{cue.triggerLine}}</span>
  `;
}}

DATA.cues.cues.forEach((c, i) => {{
  const btn = document.createElement('button');
  btn.className = 'cue-btn';
  btn.textContent = `${{c.cueId}} — ${{c.scene}}`;
  btn.onclick = () => applyCue(i);
  cueListEl.appendChild(btn);
}});

applyCue(0);

function animate() {{
  requestAnimationFrame(animate);
  Object.values(fixtureRig).forEach(rig => {{
    rig.currentLvl += (rig.targetLvl - rig.currentLvl) * 0.08;
    rig.spot.intensity = rig.currentLvl * 45;
    rig.cone.material.opacity = rig.currentLvl * 0.09;
  }});
  renderer.render(scene, camera);
}}
animate();

addEventListener('resize', () => {{
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
}});
</script>
</body>
</html>
"""
    (out_dir / "屏東藝術館_3D燈光預演.html").write_text(html, encoding="utf-8")


def export_focus_chart(venue_spec: dict[str, Any], plot: dict[str, Any], out_dir: Path) -> None:
    """Generate a printable Focus Chart HTML with per-fixture throw, beam diameter, and mini stage diagram."""
    cards = []
    for f in sorted(plot["fixtures"], key=lambda x: (x["positionId"], x["unitNumber"])):
        throw = max(1.0, float(f.get("throwDistanceM", 7.0)))
        beam_deg = float(f.get("beamAngleDeg", 26.0))
        beam_diam = round(2.0 * throw * math.tan(math.radians(beam_deg / 2.0)), 2)
        tx, _, tz = f["targetPos"]
        # Mini SVG map: stage -7..+7m X, -9.5..0m Z -> 140x95 px
        mx = 70 + tx * 9.0
        my = 90 + tz * 9.0
        fx_mx = max(6, min(134, 70 + f["x"] * 9.0))
        fx_my = max(6, min(90, 90 + f["z"] * 9.0))
        mr = max(6, min(28, beam_diam * 4.5))
        gobo_str = f.get("gobo") or "無"
        cards.append(f"""
        <div class="card">
          <div class="card-head">
            <span class="ch">Ch {f['channel']}</span>
            <span class="pos">{f['positionId']} #{f['unitNumber']}</span>
            <span class="gel" style="background:{f['gelHex']}">{f['gel']}</span>
          </div>
          <div class="card-body">
            <svg width="140" height="96" viewBox="0 0 140 96" style="background:#0f172a;border-radius:6px;flex-shrink:0;">
              <rect x="8" y="4" width="124" height="86" fill="#1e293b" stroke="#475569" stroke-width="1"/>
              <line x1="8" y1="90" x2="132" y2="90" stroke="#ef4444" stroke-width="1.5"/>
              <line x1="{fx_mx:.1f}" y1="{fx_my:.1f}" x2="{mx:.1f}" y2="{my:.1f}" stroke="{f['gelHex']}" stroke-width="1" stroke-dasharray="3,2"/>
              <circle cx="{mx:.1f}" cy="{my:.1f}" r="{mr:.1f}" fill="{f['gelHex']}" fill-opacity="0.28" stroke="{f['gelHex']}" stroke-width="1.5"/>
              <circle cx="{fx_mx:.1f}" cy="{fx_my:.1f}" r="3.5" fill="#fbbf24"/>
            </svg>
            <div class="meta">
              <div><b>型號：</b>{f['model']}</div>
              <div><b>用途：</b>{f['purpose']}</div>
              <div><b>對焦點：</b>X={tx:.1f}m, Z={tz:.1f}m</div>
              <div><b>投射距 / 光斑：</b>{throw:.1f}m / Ø {beam_diam:.1f}m ({beam_deg:.0f}°)</div>
              <div><b>Gobo：</b>{gobo_str} | <b>Dimmer：</b>{f['dimmer']}</div>
            </div>
          </div>
        </div>""")

    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<title>{venue_spec["venueName"]} — 裝台對焦參考圖 (Focus Chart)</title>
<style>
  body {{ font-family: "Microsoft JhengHei", sans-serif; background: #f8fafc; color: #0f172a; margin: 20px; }}
  h1 {{ font-size: 20px; margin-bottom: 4px; }}
  .sub {{ color: #475569; font-size: 13px; margin-bottom: 16px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 12px; }}
  .card {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px 12px; break-inside: avoid; }}
  .card-head {{ display: flex; align-items: center; gap: 8px; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px; margin-bottom: 8px; }}
  .ch {{ background: #0f172a; color: #fff; font-weight: 700; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
  .pos {{ font-weight: 700; font-size: 13px; color: #1e293b; flex: 1; }}
  .gel {{ padding: 2px 7px; border-radius: 4px; font-size: 11px; font-weight: 700; border: 1px solid #94a3b8; color: #0f172a; }}
  .card-body {{ display: flex; gap: 10px; align-items: center; }}
  .meta {{ font-size: 11.5px; line-height: 1.55; color: #334155; }}
  @media print {{ body {{ margin: 8mm; }} button {{ display: none; }} }}
</style>
</head>
<body>
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <div>
      <h1>{venue_spec["venueName"]} — 現場裝台對焦參考圖 (Focus Chart)</h1>
      <div class="sub">劇目：{plot["projectTitle"]} | 共 {len(plot["fixtures"])} 盞燈具 | 紅線為鏡框線 PL (Z=0)</div>
    </div>
    <button onclick="window.print()" style="padding:8px 14px;background:#2563eb;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:700;">🖨 列印對焦小卡</button>
  </div>
  <div class="grid">{"".join(cards)}</div>
</body>
</html>"""
    (out_dir / "focus_chart.html").write_text(html, encoding="utf-8")


def export_usitt_ascii(plot: dict[str, Any], cues: dict[str, Any], out_dir: Path) -> None:
    """Export USITT ASCII Showfile (.asc) for direct import into ETC Eos / Element 2 consoles."""
    lines = [
        "IDENT 3:0",
        "MANUFACTURER ETC",
        "CONSOLE Eos",
        f"! StageLight Generated USITT ASCII Showfile - {plot.get('projectTitle', 'Untitled')}",
        "CLEAR ALL",
        "",
        "! === PATCH (Channel -> DMX Address) ===",
    ]
    for f in sorted(plot["fixtures"], key=lambda x: x["channel"]):
        if f["dmxUniverse"] > 0 and f["dmxAddress"] > 0:
            abs_addr = (f["dmxUniverse"] - 1) * 512 + f["dmxAddress"]
            lines.append(f"PATCH 1 {f['channel']} {abs_addr} 100")
            label = f"{f['positionId']} {f['model']} [{f['gel']}]"
            lines.append(f"! Ch {f['channel']}: {label} - {f['purpose']}")

    lines.append("")
    lines.append("! === CUE LIST ===")
    for idx, c in enumerate(cues.get("cues", []), start=1):
        m = re.search(r"(\d+(?:\.\d+)?)", str(c.get("cueId", idx)))
        cue_num = m.group(1) if m else str(idx)
        lines.append(f"CUE {cue_num}")
        lines.append(f"UP {c.get('fadeInSec', 3.0):.1f}")
        lines.append(f"DOWN {c.get('fadeOutSec', 3.0):.1f}")
        scene_txt = str(c.get("scene", "")).replace("\n", " ").strip()
        if scene_txt:
            lines.append(f"TEXT {scene_txt}")
        ch_pairs = [f"{ch} {int(lvl)}" for ch, lvl in sorted(c.get("channels", {}).items(), key=lambda kv: int(kv[0]))]
        for i in range(0, len(ch_pairs), 6):
            lines.append("CHAN " + " ".join(ch_pairs[i : i + 6]))
        lines.append("")

    lines.append("ENDDATA")
    (out_dir / "show_eos.asc").write_text("\n".join(lines), encoding="utf-8")


def export_mvr(venue_spec: dict[str, Any], plot: dict[str, Any], out_dir: Path) -> None:
    """Export MVR (.mvr) ZIP package containing GeneralSceneDescription.xml for grandMA3 / Eos v3.2+ / 3D vis."""
    root = ET.Element("GeneralSceneDescription", {"verMajor": "1", "verMinor": "6"})
    ET.SubElement(root, "UserData")
    scene_el = ET.SubElement(root, "Scene")
    layers_el = ET.SubElement(scene_el, "Layers")
    layer_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"stagelight.layer.{venue_spec['venueId']}"))
    layer_el = ET.SubElement(layers_el, "Layer", {"name": "StageLight Rig", "uuid": layer_uuid})
    child_list = ET.SubElement(layer_el, "ChildList")

    for f in sorted(plot["fixtures"], key=lambda x: x["channel"]):
        fx_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"stagelight.fx.{f['channel']}.{f['positionId']}"))
        fx_el = ET.SubElement(child_list, "Fixture", {"name": f"Ch{f['channel']} {f['model']}", "uuid": fx_uuid})

        # Convert StageBlock meters (X=+SL, Y=+Up, Z=+FOH) to MVR millimeters (Z=+Up, Y=-Z_stage)
        mx = f["x"] * 1000.0
        my = -f["z"] * 1000.0
        mz = f["y"] * 1000.0
        matrix_el = ET.SubElement(fx_el, "Matrix")
        matrix_el.text = f"{{1,0,0}}{{0,1,0}}{{0,0,1}}{{{mx:.1f},{my:.1f},{mz:.1f}}}"

        gdtf_el = ET.SubElement(fx_el, "GDTFSpec")
        gdtf_el.text = f"Generic@{f['fixtureId']}.gdtf"

        gdtf_mode = ET.SubElement(fx_el, "GDTFMode")
        gdtf_mode.text = "Standard"

        fx_id_el = ET.SubElement(fx_el, "FixtureID")
        fx_id_el.text = str(f["channel"])

        if f["dmxUniverse"] > 0 and f["dmxAddress"] > 0:
            addrs_el = ET.SubElement(fx_el, "Addresses")
            addr_el = ET.SubElement(addrs_el, "Address", {"break": "0"})
            addr_el.text = str((f["dmxUniverse"] - 1) * 512 + f["dmxAddress"])

    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    mvr_path = out_dir / "show_rig.mvr"
    with zipfile.ZipFile(mvr_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("GeneralSceneDescription.xml", xml_bytes)


def compile_director_design(
    venue_spec: dict[str, Any],
    director_data: dict[str, Any],
    out_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compile director-edited fixtures & cues back into venue-constrained paperwork & 2D/3D plots."""
    ctx = VenueContext(venue_spec)
    blocking = director_data["blocking"]
    raw_fixtures = director_data["plot"]["fixtures"]
    raw_cues = director_data["cues"]
    areas = director_data["plot"].get("actingAreas") or solve_acting_areas(blocking)

    compiled_fixtures: list[dict[str, Any]] = []
    unit_counters: dict[str, int] = defaultdict(int)
    old_to_new_ch: dict[str, str] = {}
    cyc_cell_count = 0

    for rf in raw_fixtures:
        pos_id = rf["positionId"] if rf["positionId"] in ctx.positions else "LX1"
        pos = ctx.positions[pos_id]
        fx_id = rf["fixtureId"] if rf["fixtureId"] in ctx.inventory else "s4_26"
        if rf.get("system") == "cyc" and fx_id == "cyc_4cell":
            if cyc_cell_count % 4 == 0:
                item, is_rental = ctx.take_fixture(fx_id)
            else:
                item = ctx.inventory[fx_id]
                is_rental = False
            cyc_cell_count += 1
            eff_wattage, eff_weight, eff_model = 1000, 4.5, "CYC Light 1000W (單格)"
        else:
            item, is_rental = ctx.take_fixture(fx_id)
            eff_wattage, eff_weight, eff_model = item["wattage"], item["weightKg"], item["model"]

        dimmer = ctx.allocate_circuit(pos_id)
        if dimmer is None:
            fallback_id = "BOOM_SL" if rf.get("x", 0) >= 0 else "BOOM_SR"
            dimmer = ctx.allocate_circuit(fallback_id) or 0

        footprint = item.get("dmxChannels", 1)
        dmx_u, dmx_a = ctx.allocate_dmx(footprint)
        unit_counters[pos_id] += 1

        new_ch = ctx.next_channel
        ctx.next_channel += 1
        old_to_new_ch[str(rf["channel"])] = str(new_ch)

        fx_x = round(float(rf.get("x", 0.0)), 2)
        fx_y = pos["y"]
        fx_z = pos["z"]
        tpos = [round(float(v), 2) for v in rf.get("targetPos", [0.0, 1.5, -2.5])]
        throw_d = round(dist_3d((fx_x, fx_y, fx_z), tuple(tpos)), 2)
        phase = ["R", "S", "T"][(dimmer - 1) % 3] if dimmer > 0 else "R"
        gel = rf.get("gel", "N/C")
        gel_hex = rf.get("gelHex") or GEL_PALETTE.get(gel, GEL_PALETTE["N/C"])["hex"]

        compiled_fixtures.append({
            "channel": new_ch,
            "unitNumber": unit_counters[pos_id],
            "positionId": pos_id,
            "x": fx_x,
            "y": fx_y,
            "z": fx_z,
            "fixtureId": fx_id,
            "model": eff_model,
            "wattage": eff_wattage,
            "weightKg": eff_weight,
            "beamAngleDeg": float(rf.get("beamAngleDeg", item["beamAngleDeg"])),
            "gelFrameSize": item.get("gelFrameSize", ""),
            "purpose": rf.get("purpose", f"{rf.get('targetArea', 'STAGE')} 燈光"),
            "system": rf.get("system", "special"),
            "targetArea": rf.get("targetArea", "CUSTOM"),
            "targetPos": tpos,
            "throwDistanceM": throw_d,
            "dimmer": dimmer,
            "phase": phase,
            "dmxUniverse": dmx_u,
            "dmxAddress": dmx_a,
            "dmxFootprint": footprint,
            "gel": gel,
            "gelHex": gel_hex,
            "gobo": rf.get("gobo", ""),
            "isRental": is_rental,
        })

    compiled_cues = []
    for rc in raw_cues.get("cues", []):
        new_channels = {}
        for old_ch, lvl in rc.get("channels", {}).items():
            if old_ch in old_to_new_ch:
                new_channels[old_to_new_ch[old_ch]] = int(round(lvl))
        compiled_cues.append({
            "cueId": rc["cueId"],
            "blockingCueId": rc.get("blockingCueId", rc["cueId"]),
            "scene": rc["scene"],
            "triggerLine": rc.get("triggerLine", ""),
            "mood": rc.get("mood", "custom"),
            "timeOfDay": rc.get("timeOfDay", ""),
            "fadeInSec": float(rc.get("fadeInSec", 3.0)),
            "fadeOutSec": float(rc.get("fadeOutSec", 3.0)),
            "cycColor": rc.get("cycColor", "#3b6998"),
            "ambientLevel": float(rc.get("ambientLevel", 0.25)),
            "followSpotTarget": rc.get("followSpotTarget"),
            "fx": rc.get("fx", "none"),
            "channels": new_channels,
        })

    plot_out = {
        "venueId": venue_spec["venueId"],
        "projectTitle": director_data.get("projectTitle", blocking.get("projectTitle", "Untitled")),
        "actingAreas": areas,
        "fixtures": compiled_fixtures,
        "audit": validate_plot(venue_spec, compiled_fixtures),
    }
    cues_out = {"projectTitle": plot_out["projectTitle"], "cues": compiled_cues}

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "lighting_plot.json").write_text(json.dumps(plot_out, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "lighting_cues.json").write_text(json.dumps(cues_out, ensure_ascii=False, indent=2), encoding="utf-8")
    export_paperwork(plot_out, cues_out, out_dir)
    export_2d_svg(venue_spec, plot_out, out_dir)
    export_focus_chart(venue_spec, plot_out, out_dir)
    export_usitt_ascii(plot_out, cues_out, out_dir)
    export_mvr(venue_spec, plot_out, out_dir)
    return plot_out, cues_out


def main() -> None:
    parser = argparse.ArgumentParser(description="StageLight Auto-Plot & Director Design Compiler")
    parser.add_argument("--from-director", type=str, default=None, help="Path to director_design.json exported from 3D Studio")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent.parent
    venue_spec = json.loads((base_dir / "venues" / "pingtung_art_hall_lighting.json").read_text(encoding="utf-8"))
    out_dir = base_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.from_director:
        director_data = json.loads(Path(args.from_director).read_text(encoding="utf-8"))
        blocking = director_data["blocking"]
        plot, cues = compile_director_design(venue_spec, director_data, out_dir)
    else:
        blocking = json.loads((base_dir / "samples" / "sample_script_and_blocking.json").read_text(encoding="utf-8"))
        plot = auto_plot_stage(venue_spec, blocking)
        cues = generate_cues(blocking, plot)
        (out_dir / "lighting_plot.json").write_text(json.dumps(plot, ensure_ascii=False, indent=2), encoding="utf-8")
        (out_dir / "lighting_cues.json").write_text(json.dumps(cues, ensure_ascii=False, indent=2), encoding="utf-8")
        export_paperwork(plot, cues, out_dir)
        export_2d_svg(venue_spec, plot, out_dir)
        export_focus_chart(venue_spec, plot, out_dir)
        export_usitt_ascii(plot, cues, out_dir)
        export_mvr(venue_spec, plot, out_dir)

    venues_lib = []
    for vp in sorted((base_dir / "venues").glob("*.json")):
        venues_lib.append(json.loads(vp.read_text(encoding="utf-8")))

    from director_studio import build_director_studio_html
    (out_dir / "屏東藝術館_3D燈光預演.html").write_text(
        build_director_studio_html(venue_spec, blocking, plot, cues, venues_lib=venues_lib),
        encoding="utf-8",
    )

    print("StageLight pipeline completed!")
    print("Audit summary:", json.dumps(plot["audit"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
