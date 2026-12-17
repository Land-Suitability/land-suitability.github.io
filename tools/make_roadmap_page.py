#!/usr/bin/env python3
"""
Build roadmap.html: Phase 1 of the build, one module at a time.

The sequence (set with the project's academic lead):
  1  Agricultural land availability and suitability   (stage 01)
  2  Water resource availability mapping              (stage 02)
  3  Irrigated land suitability analysis              (stages 01 + 02)
  4  High-value crop production guidance              (stages 04 + 07)

Each module is finished (domain model, code, tests, demo, page, validation plan) before the next
starts, and each module's output is the next module's input.

Domain model of this page
  Module        one Phase 1 module: question, parts, inputs, hand-off record, validation plan
  Part          a piece of a module with its build status and page link
  Result        one headline number of a module's synthetic demo (value + what it means)
  FunnelStep    one row of "how the land narrows": hectares left after a module's rule
  PhaseResults  every number on the page, read from the modules' hand-off and demo files

All numbers come from the stage branches (git show origin/stage/...), never typed by hand, so the
page always matches the demos. Run `git fetch origin` first.

Usage (from the repository root, on main):
  python3 tools/make_roadmap_page.py           # write roadmap.html
  python3 tools/make_roadmap_page.py --check   # read and validate the numbers, write nothing
Run make_tools_page.py first: the page header is reused from tools.html.
"""
from __future__ import annotations

import json
import subprocess
import sys
import traceback
from dataclasses import dataclass
from html import escape as E
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUS = {"done": ("v0.1 built", "st-done"), "building": ("in progress", "st-build"),
          "next": ("next", "st-next"), "planned": ("planned", "st-plan")}
CELL_HA = 6.25            # 250 m demo cells


# ------------------------------------------------------------------ domain model
@dataclass(frozen=True)
class Part:
    name: str
    status: str                  # key of STATUS
    href: str = ""


@dataclass(frozen=True)
class Result:
    value: str                   # formatted headline, e.g. "18,200 ha"
    label: str                   # what it means, in plain words


@dataclass(frozen=True)
class Module:
    number: int
    title: str
    short: str                   # two or three words for the pipeline
    question: str
    stages: tuple[str, ...]      # stage slugs this module lives in
    icon: str
    art: str                     # illustration published by the stage branch
    href: str                    # main page of the module
    parts: tuple[Part, ...]
    inputs: tuple[str, ...]
    record: str                  # name of the record handed to the next module
    record_what: str             # what that record holds
    done_when: tuple[str, ...]   # validation with real data
    real_data: tuple[str, ...]   # what the pilot woreda must provide
    analogy: str = ""
    domain: str = "plan"

    @property
    def status(self) -> str:
        s = {p.status for p in self.parts}
        if s == {"done"}:
            return "done"
        if "done" in s or "building" in s:
            return "building"
        return "next" if "next" in s else "planned"


@dataclass(frozen=True)
class FunnelStep:
    module: int                  # 0 = the landscape itself
    label: str
    ha: float
    note: str
    kind: str = "narrow"         # narrow | limit | grow


@dataclass(frozen=True)
class PhaseResults:
    results: dict[int, tuple[Result, ...]]
    funnel: tuple[FunnelStep, ...]
    total_ha: float


MODULES = (
    Module(1, "Agricultural land availability and suitability", "Land", "Which land may be farmed, and how well would each crop grow there?",
           ("01-land-intelligence",), "i-01", "/stages/01-land-intelligence/assets/availability-hero.svg", "/stages/01-land-intelligence/availability/",
           (Part("1a Land availability: in use, expandable, conditional, excluded", "done", "/stages/01-land-intelligence/availability/"),
            Part("1b Land suitability: FAO, AHP and deep learning, S1 to N per crop", "done", "/stages/01-land-intelligence/")),
           ("Land cover", "Elevation and slope", "Soils", "Season rainfall and temperature", "Protected areas, church forests, exclosures", "Roads and communal grazing"),
           "AvailableLand", "hectares available, and S1 or S2 per crop and cluster",
           ("Thresholds agreed with the woreda office and kebele land committees", "Cropland, forest and suitability checked on field visits"),
           ("Land-cover and protected-area maps", "Soil samples or the EthioSIS soil layers", "Kebele land-use and grazing rules"),
           "First the land's calendar (is it free?), then its skills (is it good?)."),
    Module(2, "Water resource availability mapping", "Water", "Where can water come from for that land, and how much in each month?",
           ("02-water-resources",), "i-02", "/stages/02-water-resources/assets/water-availability-hero.svg", "/stages/02-water-resources/water-availability/",
           (Part("2a Monthly water budget for a cluster (river, wells, environmental flow)", "done", "/stages/02-water-resources/"),
            Part("2b Water source maps: streams and monthly flow, springs, groundwater potential", "done", "/stages/02-water-resources/water-availability/"),
            Part("2c Water access per available field: gravity, pumped, shallow wells or harvest only", "done", "/stages/02-water-resources/water-availability/")),
           ("AvailableLand from module 1", "River network and flow records", "Rainfall and evapotranspiration", "Geology and recharge for groundwater", "Existing schemes and water-user associations"),
           "WaterAvailabilityMap", "per field, the reachable sources and the water they can give each month",
           ("Source maps checked against woreda water office records", "Monthly volumes kept within agreed environmental-flow limits"),
           ("Gauged river flows or spot measurements", "Well and spring inventory with yields", "Existing schemes and their users"),
           "A map of the wells and taps, not just the size of the tank.", "produce"),
    Module(3, "Irrigated land suitability analysis", "Irrigable land", "Which available land can be irrigated well, by which method?",
           ("01-land-intelligence", "02-water-resources"), "i-04", "/stages/02-water-resources/assets/irrigated-suitability-hero.svg", "/stages/02-water-resources/irrigated-suitability/",
           (Part("3a Irrigation land factors per method: slope, soil depth, drainage", "done", "/stages/02-water-resources/irrigated-suitability/"),
            Part("3b Water access from module 2, and command areas per water body", "done", "/stages/02-water-resources/irrigated-suitability/"),
            Part("3c Classes S1 to N per method (surface, sprinkler, drip) and water-limited hectares", "done", "/stages/02-water-resources/irrigated-suitability/")),
           ("AvailableLand from module 1", "WaterAvailabilityMap from module 2", "Soil physical properties", "Irrigation method requirements"),
           "IrrigatedSuitability", "S1 to N per method, and irrigable command areas with their water",
           ("Classes checked against existing irrigation schemes", "Command areas agreed with water-user associations"),
           ("Soil texture and salinity samples", "Performance of existing schemes", "Method costs from local suppliers"),
           "Good land and good water are not enough; they must meet at the right height and on the right soil."),
    Module(4, "High-value crop production guidance", "Crops", "Which high-value crops suit each irrigable area, and how should they be grown?",
           ("04-crop-planning", "07-farm-production"), "i-07", "/stages/04-crop-planning/assets/high-value-hero.svg", "/stages/04-crop-planning/high-value-crops/",
           (Part("4a Crop profiles for onion, tomato, hot pepper, potato and garlic", "done", "/stages/04-crop-planning/high-value-crops/"),
            Part("4b Crops and planting dates per command area within monthly water and markets", "done", "/stages/04-crop-planning/high-value-crops/"),
            Part("4c Dated production guides: nursery, irrigation per stage, inputs, harvest", "done", "/stages/04-crop-planning/high-value-crops/")),
           ("IrrigatedSuitability from module 3", "Monthly water from module 2", "Prices and market windows (stage 05)", "Agronomic practice from research partners"),
           "CropGuide", "recommended crops per command area, with calendar, inputs and irrigation schedule",
           ("Guides reviewed by extension and research partners", "Recommendations tested on demonstration plots"),
           ("Local yields, costs and farm-gate prices", "Market volumes per crop and month", "Variety and practice advice from research centres"),
           "The menu is written only after we know the kitchen and the ingredients.", "sell"),
)


# ------------------------------------------------------------------ reading the modules' numbers
def git_json(branch: str, path: str) -> dict:
    """Read a JSON file from a stage branch without checking it out."""
    ref = f"origin/{branch}:{path}"
    try:
        out = subprocess.run(["git", "show", ref], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError as e:
        raise FileNotFoundError(f"cannot read {ref} ({e.stderr.strip()}); run `git fetch origin` first") from e
    try:
        return json.loads(out)
    except json.JSONDecodeError as e:
        raise ValueError(f"{ref} is not valid JSON: {e}") from e


def expect(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def ha(x: float) -> str:
    return f"{x:,.0f} ha"


def read_results() -> PhaseResults:
    avail = git_json("stage/01-land-intelligence", "assets/demo-availability.json")
    land = git_json("stage/01-land-intelligence", "assets/handoff-available-land.json")
    water = git_json("stage/02-water-resources", "assets/handoff-water-availability.json")
    irr = git_json("stage/02-water-resources", "assets/handoff-irrigated-suitability.json")
    crops = git_json("stage/04-crop-planning", "assets/demo-high-value.json")

    expect(land.get("contract") == "aiae.phase1.available_land", "module 1 hand-off has an unexpected contract")
    expect(water.get("contract") == "aiae.phase1.water_availability", "module 2 hand-off has an unexpected contract")
    expect(irr.get("contract") == "aiae.phase1.irrigated_suitability", "module 3 hand-off has an unexpected contract")

    # module 1: land
    total = float(avail["total_ha"])
    by_status = avail["hectares_by_status"]
    available = total - float(by_status["EXCLUDED"])
    now = float(by_status["IN_USE"]) + float(by_status["EXPANDABLE"])
    teff_ok = sum(avail["available_and_suitable_ha"]["teff"][c] for c in ("S1", "S2"))
    teff_share = teff_ok / float(avail["suitable_anywhere_ha"]["teff"])

    # module 2: water reach, counted on module 1's grid so both use the same cells
    status, access = land["layers"]["status"], water["layers"]["access"]
    expect(len(status) == len(access) and len(status[0]) == len(access[0]), "module 1 and module 2 grids differ in size")
    codes = water["codes"]["access"]
    reach_codes = {codes["GRAVITY"], codes["PUMPED"], codes["GROUNDWATER"]}
    excluded = land["codes"]["status"]["EXCLUDED"]
    conditional = land["codes"]["status"]["CONDITIONAL"]
    assessed = reach = gravity = 0.0
    for srow, arow in zip(status, access):
        for s, a in zip(srow, arow):
            if s in (excluded, conditional):
                continue
            assessed += CELL_HA
            reach += CELL_HA if a in reach_codes else 0.0
            gravity += CELL_HA if a == codes["GRAVITY"] else 0.0
    expect(abs(assessed - now) < 1e-6, f"module 2 assessed {assessed} ha but module 1 has {now} ha in use or expandable")

    # module 3: irrigable land
    areas = irr["command_areas"]
    drip_ok = sum(a["suitable_ha"]["drip"] for a in areas)
    drip_water = sum(a["irrigable_ha"]["drip"] for a in areas)
    surf_water = sum(a["irrigable_ha"]["surface"] for a in areas)

    # module 4: crops
    planted = float(crops["planted_ha"])
    income = float(crops["net_income_birr"])
    comp = crops["comparisons"]
    stagger = comp["recommended"] / comp["single_date_nov"] - 1
    n_crops = len(crops["ha_by_crop"])
    expect(abs(float(crops["suitable_ha"]) - drip_ok) < 1.0, "module 4 read a different module 3 hand-off than the one published")

    results = {
        1: (Result(ha(available), f"of the {total:,.0f} ha demo landscape may be farmed ({available / total:.0%})"),
            Result(f"{teff_share:.0%}", "of the land suited to teff is also available to farm")),
        2: (Result(f"{reach / now:.0%}", f"of the land in use or expandable can reach a water source ({ha(reach)})"),
            Result(f"{gravity / now:.0%}", "could take water by gravity, without pumping")),
        3: (Result(ha(drip_ok), "suitable (S1 or S2) for drip irrigation"),
            Result(ha(drip_water), f"the dry-season water can actually irrigate by drip; {ha(surf_water)} by surface")),
        4: (Result(ha(planted), f"planted with {n_crops} high-value crops in the dry season"),
            Result(f"+{stagger:.0%}", "more net income from staggering the planting dates, with the same water")),
    }
    funnel = (
        FunnelStep(0, "The demo landscape", total, "A synthetic 16 km by 16 km highland woreda."),
        FunnelStep(1, "May be farmed", available, "Forest, water, wetland, steep and protected land are excluded."),
        FunnelStep(1, "In use or expandable now", now, "Conditional land (terraces, grazing, remote) waits for consent."),
        FunnelStep(2, "Can reach a water source", reach, "By gravity, pumping or shallow wells; the rest relies on rain."),
        FunnelStep(3, "Suitable for drip irrigation", drip_ok, "Slope, soil depth and drainage fit the method (S1 or S2)."),
        FunnelStep(3, "Dry-season water can irrigate", drip_water, "A full-cover reference crop in every dry month: water is the real limit.", "limit"),
        FunnelStep(4, "Planted with high-value crops", planted, "Real crop curves and staggered planting stretch the same water.", "grow"),
    )
    for a, b in zip(funnel, funnel[1:-1]):
        expect(b.ha <= a.ha + 1e-6, f"funnel step '{b.label}' ({b.ha:.0f} ha) is larger than '{a.label}' ({a.ha:.0f} ha)")
    return PhaseResults(results, funnel, total)


# ------------------------------------------------------------------ page
CSS = '''<style>
    .rm-hero { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(280px, 1fr); gap: 32px; align-items: center; padding: 34px 0 8px; max-width: 1320px; }
    .rm-hero h1 { margin: 6px 0 12px; font-size: clamp(34px, 4.2vw, 58px); line-height: 1.05; }
    @media (max-width: 900px) { .rm-hero { grid-template-columns: 1fr; gap: 20px; } }
    .rm-hero .lead { margin: 0 0 14px; }
    .rm-jump { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
    .rm-jump a { display: inline-flex; align-items: center; gap: 6px; }
    .rm-jump a i { font-style: normal; font-weight: 700; color: var(--d); }
    .rm-status { background: var(--surface); border: 1px solid var(--border); border-radius: 18px; padding: 20px 22px; box-shadow: 0 8px 28px rgba(0,0,0,.05); }
    .rm-status .ring { display: flex; align-items: center; gap: 16px; margin-bottom: 12px; }
    .rm-status .ring svg { width: 92px; height: 92px; flex: none; }
    .rm-status .ring b { font-family: var(--display); font-size: 22px; display: block; line-height: 1.2; }
    .rm-status .ring span { color: var(--muted); font-size: 14px; }
    .rm-steps { list-style: none; margin: 0; padding: 0; }
    .rm-steps li { display: grid; grid-template-columns: 22px 1fr; gap: 10px; padding: 8px 0; border-top: 1px dashed var(--border); font-size: 14.5px; }
    .rm-steps li i { width: 18px; height: 18px; border-radius: 50%; margin-top: 3px; border: 2px solid var(--accent); }
    .rm-steps li.done i { background: var(--accent); box-shadow: inset 0 0 0 3px var(--surface); }
    .rm-steps li small { display: block; color: var(--muted); font-size: 13px; }

    .rm-funnel { max-width: 1240px; background: var(--surface); border: 1px solid var(--border); border-radius: 18px; padding: 18px 20px 8px; margin: 18px 0 12px; }
    .rm-row { display: grid; grid-template-columns: 34px minmax(170px, 250px) minmax(0, 1fr) 96px; gap: 14px; align-items: center; padding: 9px 0; border-top: 1px solid var(--border); }
    .rm-row:first-child { border-top: 0; }
    .rm-row .m { width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; font-weight: 700; font-size: 13px; background: var(--d-bg); color: var(--d); }
    .rm-row .m.land { background: var(--surface-2); color: var(--muted); }
    .rm-row .t b { display: block; font-size: 15px; font-weight: 600; line-height: 1.3; }
    .rm-row .t small { color: var(--muted); font-size: 12.5px; line-height: 1.35; display: block; }
    .rm-row .bar { height: 16px; background: var(--surface-2); border-radius: 999px; overflow: hidden; }
    .rm-row .bar span { display: block; height: 100%; min-width: 4px; border-radius: 999px; background: var(--d); }
    .rm-row:not([class*="d-"]) .bar span { background: var(--muted); opacity: .55; }
    .rm-row.limit .bar span { background: #c0392b; }
    .rm-row.grow .bar span { background: repeating-linear-gradient(135deg, var(--d) 0 6px, color-mix(in srgb, var(--d) 70%, transparent) 6px 12px); }
    .rm-row .v { text-align: right; font-family: var(--display); font-weight: 700; font-size: 17px; white-space: nowrap; }
    .rm-row .v small { display: block; font-family: var(--font); font-weight: 400; font-size: 12px; color: var(--muted); }
    @media (max-width: 760px) {
      .rm-row { grid-template-columns: 30px 1fr 80px; row-gap: 6px; }
      .rm-row .bar { grid-column: 2 / 4; grid-row: 2; }
    }
    .rm-takeaways { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; max-width: 1240px; }

    .rm-pipe { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0; max-width: 1320px; margin: 18px 0 8px; }
    .rm-node { position: relative; margin-right: 34px; background: var(--surface); border: 1px solid var(--border); border-top: 5px solid var(--d); border-radius: 14px; padding: 14px 16px; text-decoration: none; color: var(--text); transition: box-shadow .15s ease, transform .15s ease; }
    .rm-node:hover { box-shadow: 0 8px 24px rgba(0,0,0,.08); transform: translateY(-2px); }
    .rm-node .n { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .08em; color: var(--d); }
    .rm-node b { display: block; font-family: var(--display); font-size: 19px; font-weight: 700; margin: 2px 0 8px; }
    .rm-node code { display: inline-block; font-size: 12px; padding: 3px 8px; border-radius: 8px; background: var(--d-bg); color: var(--text); }
    .rm-node small { display: block; color: var(--muted); font-size: 12.5px; margin-top: 6px; line-height: 1.4; }
    .rm-node:not(:last-child)::after { content: ""; position: absolute; right: -27px; top: 50%; width: 12px; height: 12px; border-top: 3px solid var(--muted); border-right: 3px solid var(--muted); transform: translateY(-50%) rotate(45deg); }
    .rm-node:last-child { margin-right: 0; }
    @media (max-width: 900px) {
      .rm-pipe { grid-template-columns: 1fr; gap: 26px; }
      .rm-node { margin-right: 0; }
      .rm-node:not(:last-child)::after { right: 50%; top: auto; bottom: -21px; transform: translateX(50%) rotate(135deg); }
    }

    .rm-mod { display: grid; grid-template-columns: minmax(240px, 380px) minmax(0, 1fr); gap: 28px; padding: 30px 0; border-top: 1px solid var(--border); max-width: 1400px; scroll-margin-top: 80px; }
    .rm-mod .art { position: sticky; top: 84px; align-self: start; }
    .rm-mod .art a { display: block; border-radius: 16px; overflow: hidden; border: 1px solid var(--border); box-shadow: 0 8px 26px rgba(0,0,0,.08); }
    .rm-mod .art img { display: block; width: 100%; height: auto; }
    .rm-mod .art .btn { margin-top: 12px; }
    .rm-mod .eyebrow { color: var(--d); display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    .rm-mod h2 { margin: 6px 0 4px; font-size: clamp(24px, 2.4vw, 32px); }
    .rm-mod .q { font-size: 18px; margin: 0 0 6px; color: var(--text); }
    .rm-mod .analogy { font-style: italic; color: var(--muted); margin: 0 0 16px; }
    .rm-results { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin: 0 0 16px; max-width: 760px; }
    .rm-results div { background: var(--d-bg); border-radius: 14px; padding: 12px 16px; }
    .rm-results b { display: block; font-family: var(--display); font-size: 28px; font-weight: 800; color: var(--d); line-height: 1.1; letter-spacing: -0.02em; }
    .rm-results span { font-size: 13.5px; color: var(--text); line-height: 1.4; display: block; margin-top: 4px; }
    .rm-mod h3 { font-size: 13px; text-transform: uppercase; letter-spacing: .08em; color: var(--muted); margin: 0 0 8px; font-weight: 600; }
    .rm-parts { list-style: none; margin: 0 0 16px; padding: 0; display: grid; gap: 6px; }
    .rm-parts li { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 8px; align-items: start; font-size: 15px; }
    .rm-parts li svg { width: 18px; height: 18px; margin-top: 3px; color: var(--d); }
    .rm-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 14px; }
    .rm-cols .box { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; }
    .rm-cols ul { margin: 0; padding-left: 18px; } .rm-cols li { margin: 3px 0; font-size: 14px; }
    .rm-tags { display: flex; flex-wrap: wrap; gap: 6px; }
    .rm-tags span { font-size: 13px; padding: 3px 10px; border-radius: 999px; background: var(--surface-2); border: 1px solid var(--border); }
    .rm-out { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; padding: 10px 14px; border-radius: 12px; border: 1px dashed var(--d); font-size: 14.5px; }
    .rm-out code { font-size: 13px; padding: 2px 8px; border-radius: 6px; background: var(--d-bg); color: var(--text); }
    .rm-out .arrow { color: var(--d); font-weight: 700; }
    .rm-where { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
    @media (max-width: 900px) {
      .rm-mod { grid-template-columns: 1fr; gap: 16px; }
      .rm-mod .art { position: static; max-width: 520px; }
      .rm-cols { grid-template-columns: 1fr; }
    }
    @media (max-width: 480px) { .rm-results { grid-template-columns: 1fr; } }

    .rm-next { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; max-width: 1400px; counter-reset: v; }
    .rm-next .card { border-top: 4px solid var(--d); }
    .rm-next .card h3 { margin: 4px 0 8px; font-size: 17px; }
    .rm-next .card .k { font-size: 12px; font-weight: 700; color: var(--d); text-transform: uppercase; letter-spacing: .08em; }
    .rm-next ul { margin: 0; padding-left: 18px; } .rm-next li { font-size: 14px; margin: 3px 0; }
    @media (max-width: 1000px) { .rm-next { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 560px) { .rm-next { grid-template-columns: 1fr; } }
    .rm-cta { display: flex; flex-wrap: wrap; gap: 14px 24px; align-items: center; justify-content: space-between; margin-top: 16px; padding: 18px 22px; border-radius: 16px; background: var(--surface); border: 1px solid var(--border); max-width: 1400px; }
    .rm-cta p { margin: 0; max-width: 70ch; }

    .rm-principles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; max-width: 1400px; counter-reset: p; }
    .rm-principles .card { position: relative; padding-top: 44px; }
    .rm-principles .card::before { counter-increment: p; content: counter(p); position: absolute; top: 14px; left: 18px; width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; font-size: 13px; font-weight: 700; background: var(--accent); color: var(--accent-contrast); }
    @media (max-width: 1000px) { .rm-principles { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 560px) { .rm-principles { grid-template-columns: 1fr; } }

    .rm-chain { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 6px; max-width: 1240px; margin: 12px 0 6px; }
    .rm-chain a { display: grid; justify-items: center; gap: 4px; padding: 10px 4px; border-radius: 12px; border: 1px solid var(--border); background: var(--surface); text-decoration: none; color: var(--muted); font-size: 12.5px; font-weight: 600; opacity: .7; }
    .rm-chain a svg { width: 22px; height: 22px; color: var(--d); }
    .rm-chain a.on { opacity: 1; color: var(--text); border-color: var(--d); background: var(--d-bg); box-shadow: inset 0 -3px 0 var(--d); }
    .rm-chain a small { font-size: 11px; font-weight: 700; color: var(--d); }
    @media (max-width: 760px) { .rm-chain { grid-template-columns: repeat(6, minmax(0, 1fr)); } }
    .badge { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; white-space: nowrap; }
    .st-done { background: #3f6b34; color: #fff; } .st-build { background: #1f63b8; color: #fff; } .st-next { background: #e3a64b; color: #1f2a20; } .st-plan { background: var(--surface-2); color: var(--muted); border: 1px solid var(--border); }
  </style>'''

CHECK = '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="currentColor" opacity=".16"/><path d="M5.5 10.4l3 3 6-6.4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def ring(done: int, total: int) -> str:
    """Segmented progress ring: one arc per module, filled when built."""
    import math
    r, c = 38, 2 * math.pi * 38
    seg, gap = c / total, 6
    arcs = []
    for i in range(total):
        on = i < done
        arcs.append(f'<circle cx="46" cy="46" r="{r}" fill="none" stroke="{"var(--accent)" if on else "var(--border)"}" stroke-width="9" '
                    f'stroke-dasharray="{seg - gap:.2f} {c - seg + gap:.2f}" stroke-dashoffset="{-i * seg:.2f}" transform="rotate(-90 46 46)"/>')
    return (f'<svg viewBox="0 0 92 92" role="img" aria-label="{done} of {total} modules built">{"".join(arcs)}'
            f'<text x="46" y="52" text-anchor="middle" font-size="22" font-weight="800" fill="currentColor" font-family="Outfit, sans-serif">{done}/{total}</text></svg>')


def stage_titles() -> dict[str, tuple[int, str, str]]:
    data = json.loads((ROOT / "stages.json").read_text(encoding="utf-8"))
    return {s["slug"]: (s["number"], s.get("short") or s["title"], s["domain"]) for s in data["stages"]}


def build(pr: PhaseResults) -> str:
    tools = (ROOT / "tools.html").read_text(encoding="utf-8")
    header = tools.split("<main", 1)[0]
    rep = {"<title>Calculators | AIAE</title>": "<title>Phase 1 Roadmap | AIAE</title>",
           "tools.html\">": "roadmap.html\">",
           "social/page-tools.jpg": "social-card.png",
           "Twelve calculators, one per stage": "Phase 1: built one module at a time",
           "Move a slider, see the answer: the same formulas as each stage's Python code, on your own numbers.":
               "Land availability and suitability, water availability mapping, irrigated land suitability, high-value crop guidance."}
    for a, b in rep.items():
        if a not in header:
            raise ValueError(f"tools.html header changed, cannot find: {a[:40]}")
        header = header.replace(a, b)
    d0 = header.index('<meta name="description" content="') + len('<meta name="description" content="')
    header = header[:d0] + ("Phase 1 of the Amhara Integrated Agriculture Ecosystem, built one module at a time: agricultural land availability "
                            "and suitability, water resource availability mapping, irrigated land suitability, and high-value crop production guidance.") + header[header.index('">', d0):]
    s0, s1 = header.index("<style>"), header.index("</style>") + len("</style>")
    header = header[:s0] + CSS + header[s1:]

    built = sum(m.status == "done" for m in MODULES)
    n_parts = sum(len(m.parts) for m in MODULES)
    parts_done = sum(p.status == "done" for m in MODULES for p in m.parts)
    by_num = {m.number: m for m in MODULES}

    jump = "".join(f'<a class="chip d-{m.domain}" href="#module-{m.number}"><i>{m.number}</i>{E(m.short)}</a>' for m in MODULES)
    hero = f'''  <section class="rm-hero">
    <div>
      <span class="eyebrow">Build roadmap</span>
      <h1>Phase 1: built one module at a time</h1>
      <p class="lead">The twelve stages describe the whole system. Phase 1 builds its foundation in a fixed order: first the land, then the water, then where the two meet for irrigation, and finally what to grow there. Each module is finished before the next one starts, and each one's output is the next one's input.</p>
      <p class="note">Sequence set with the project's academic lead. All numbers on this page come from synthetic demos, not real land.</p>
      <nav class="rm-jump" aria-label="Jump to a module">{jump}</nav>
    </div>
    <aside class="rm-status" aria-label="Phase 1 status">
      <div class="ring">{ring(built, len(MODULES))}<div><b>{"All modules built" if built == len(MODULES) else f"{built} of {len(MODULES)} modules built"}</b><span>{parts_done} of {n_parts} parts at v0.1, each with code, tests, a demo and a page</span></div></div>
      <ol class="rm-steps">
        <li class="done"><i></i><span>Build the four modules <small>Domain model, code, tests, synthetic demo, page</small></span></li>
        <li><i></i><span>Validate with the pilot woreda's real data <small>Same order: land, water, irrigable land, crops</small></span></li>
        <li><i></i><span>Phase 2: the rest of the chain <small>Inputs, field work, harvest, storage, transport, markets</small></span></li>
      </ol>
    </aside>
  </section>'''

    rows = []
    for st in pr.funnel:
        m = by_num.get(st.module)
        dom = f" d-{m.domain}" if m else ""
        badge = f'<span class="m">{st.module}</span>' if m else '<span class="m land" title="The landscape">&#9650;</span>'
        pct = st.ha / pr.total_ha
        rows.append(f'''    <div class="rm-row {st.kind}{dom}">{badge}<div class="t"><b>{E(st.label)}</b><small>{E(st.note)}</small></div>'''
                    f'''<div class="bar" role="img" aria-label="{pct:.1%} of the landscape"><span style="width:{max(pct, 0.004) * 100:.2f}%"></span></div>'''
                    f'''<div class="v">{st.ha:,.0f} ha<small>{pct:.1%}</small></div></div>''')
    limit = next(s for s in pr.funnel if s.kind == "limit")
    grow = next(s for s in pr.funnel if s.kind == "grow")
    funnel = f'''  <section id="story" style="padding-top:30px">
    <h2>One landscape, four questions</h2>
    <p class="section-intro">All four modules ran on the same synthetic highland landscape, and each one read the previous module's hand-off file. Follow the hectares down: every module removes the land that fails its question.</p>
    <div class="rm-funnel" aria-label="How the land narrows through the four modules">
{chr(10).join(rows)}
    </div>
    <div class="rm-takeaways">
      <div class="callout d-plan"><strong>Water, not land, is the limit.</strong> Only {limit.ha / pr.total_ha:.1%} of the landscape can be irrigated in the dry season, although {next(s for s in pr.funnel if s.label.startswith("Suitable")).ha:,.0f} ha has the right slope and soil. That is why module 2 maps water month by month instead of as a yearly total.</div>
      <div class="callout d-sell"><strong>Why {grow.ha:,.0f} ha after {limit.ha:,.0f} ha?</strong> Module 3 assumes full crop cover in every dry month. Real crops use less water early and late in their cycle, and planting from October to January spreads their peaks, so module 4 fits more land into the same water.</div>
    </div>
  </section>'''

    nodes = "".join(f'''      <a class="rm-node d-{m.domain}" href="#module-{m.number}"><span class="n">Module {m.number} · <span class="badge {STATUS[m.status][1]}">{STATUS[m.status][0]}</span></span><b>{E(m.short)}</b><code>{E(m.record)}</code><small>{E(m.record_what[0].upper() + m.record_what[1:])}</small></a>
''' for m in MODULES)
    pipe = f'''  <section id="handoffs" style="padding-top:26px">
    <h2>How the modules hand over</h2>
    <p class="section-intro">Each module writes one versioned record, and the next module reads only that record, never the other module's code. The record names below are the contracts between them.</p>
    <div class="rm-pipe">
{nodes}    </div>
  </section>'''

    titles = stage_titles()
    blocks = []
    for m in MODULES:
        res = "".join(f"<div><b>{E(r.value)}</b><span>{E(r.label)}</span></div>" for r in pr.results[m.number])
        parts = "".join(f'<li>{CHECK if p.status == "done" else ""}<span>' + (f'<a href="{p.href}">{E(p.name)}</a>' if p.href else E(p.name))
                        + (f' <span class="badge {STATUS[p.status][1]}">{STATUS[p.status][0]}</span>' if p.status != "done" else "") + "</span></li>" for p in m.parts)
        where = "".join(f'<a class="chip" href="/stages/{s}/">Stage {s[:2]}: {E(titles[s][1])}</a>' for s in m.stages)
        nxt = by_num.get(m.number + 1)
        to = f'module {nxt.number}' if nxt else "stages 04 and 07 (planning and field work)"
        blocks.append(f'''  <section class="rm-mod d-{m.domain}" id="module-{m.number}">
    <div class="art">
      <a href="{m.href}" aria-label="Open module {m.number}"><img src="{m.art}" alt="" width="640" height="400" loading="lazy"></a>
      <a class="btn" href="{m.href}">Open module {m.number} &rarr;</a>
    </div>
    <div>
      <span class="eyebrow">Module {m.number} <span class="badge {STATUS[m.status][1]}">{STATUS[m.status][0]}</span></span>
      <h2>{E(m.title)}</h2>
      <p class="q">{E(m.question)}</p>
      {f'<p class="analogy">{E(m.analogy)}</p>' if m.analogy else ""}
      <h3>What the demo found</h3>
      <div class="rm-results">{res}</div>
      <h3>Parts</h3>
      <ul class="rm-parts">{parts}</ul>
      <div class="rm-cols">
        <div class="box"><h3>Reads</h3><div class="rm-tags">{"".join(f"<span>{E(i)}</span>" for i in m.inputs)}</div></div>
        <div class="box"><h3>Done when</h3><ul>{"".join(f"<li>{E(d)}</li>" for d in m.done_when)}</ul></div>
      </div>
      <div class="rm-out"><span>Hands to {E(to)}:</span><code>{E(m.record)}</code><span class="arrow">&rarr;</span><span>{E(m.record_what)}</span></div>
      <div class="rm-where">{where}</div>
    </div>
  </section>''')

    nxt_cards = "".join(f'''      <div class="card d-{m.domain}"><span class="k">Step {m.number}</span><h3>{E(m.short)}</h3><ul>{"".join(f"<li>{E(x)}</li>" for x in m.real_data)}</ul></div>
''' for m in MODULES)
    validate = f'''  <section id="validate" style="padding-top:30px">
    <h2>Next: validate with real data</h2>
    <p class="section-intro">The methods are built; the landscape is still synthetic. Validation follows the same order as the build, because each module's real output becomes the next module's real input. This is the data each step needs from the pilot woreda.</p>
    <div class="rm-next">
{nxt_cards}    </div>
    <div class="rm-cta"><p><strong>Hold some of this data, or can help collect it?</strong> Research institutes, woreda offices, water-user associations and cooperatives are potential partners for each step.</p><a class="btn primary" href="/contact.html">Collaborate on validation</a></div>
  </section>'''

    phase_stages = {s for m in MODULES for s in m.stages}
    chain = "".join(f'''<a class="d-{dom}{' on' if slug in phase_stages else ''}" href="/stages/{slug}/" title="{num:02d}. {E(t)}"><svg aria-hidden="true"><use href="/assets/img/icons.svg#i-{num:02d}"/></svg>{num:02d}{'<small>Phase 1</small>' if slug in phase_stages else ''}</a>'''
                    for slug, (num, t, dom) in sorted(titles.items(), key=lambda kv: kv[1][0]))

    return header + f'''<main class="container">
{hero}

{funnel}

{pipe}

{chr(10).join(blocks)}

{validate}

  <section style="padding-top:30px">
    <h2>How each module is finished</h2>
    <div class="rm-principles">
      <div class="card"><h3>Domain model first</h3><p>The words, records and rules are agreed before code: what "available", "water access" or "irrigable" mean, and who decides the thresholds.</p></div>
      <div class="card"><h3>Code with tests</h3><p>Python (PyTorch where learning helps), with tests for every rule and clear error messages when data is missing or misaligned.</p></div>
      <div class="card"><h3>Demo, then real data</h3><p>A synthetic demo shows how the method behaves; the pilot woreda's real layers replace it, with field checks.</p></div>
      <div class="card"><h3>A page and a hand-off</h3><p>Each module gets a page with maps and a calculator, and a versioned record that the next module reads.</p></div>
    </div>
  </section>

  <section style="padding-top:30px">
    <h2>Phase 1 and the twelve stages</h2>
    <p class="section-intro">Phase 1 does not replace the chain; it builds the chain's foundation first. Modules 1 and 2 deepen stages 01 and 02, module 3 joins them, and module 4 feeds planning (04) and field work (07). Later phases complete the rest, from inputs to the market.</p>
    <nav class="rm-chain" aria-label="The twelve stages, Phase 1 stages highlighted">{chain}</nav>
    <p style="margin-top:14px"><a class="btn" href="/#chain">See all twelve stages</a> <a class="btn" href="/pilot-map.html">See them on the pilot map</a></p>
  </section>
</main>

<footer class="footer-v2">
  <div class="container"><div class="fine"><span>Status reflects the synthetic-demo versions on this site; real-data versions follow field validation.</span><span><a href="/">Back to the hub</a></span></div></div>
</footer>
</body>
</html>
'''


def main(argv: list[str]) -> int:
    nums = [m.number for m in MODULES]
    if nums != list(range(1, len(MODULES) + 1)):
        raise ValueError(f"modules must be numbered 1..n in order, got {nums}")
    for m in MODULES:
        bad = [p.status for p in m.parts if p.status not in STATUS]
        if bad:
            raise ValueError(f"module {m.number}: unknown status {bad}; use {list(STATUS)}")
    titles = stage_titles()
    for m in MODULES:
        missing = [s for s in m.stages if s not in titles]
        if missing:
            raise ValueError(f"module {m.number}: stages not in stages.json: {missing}")
    pr = read_results()
    for st in pr.funnel:
        print(f"  [funnel] module {st.module}: {st.label:<34} {st.ha:>10,.1f} ha")
    if "--check" in argv:
        print("[OK] numbers read and consistent; nothing written (--check)")
        return 0
    (ROOT / "roadmap.html").write_text(build(pr), encoding="utf-8")
    print("[OK] roadmap.html: " + ", ".join(f"{m.number} {m.status}" for m in MODULES))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:  # debugging block: say what failed and where
        print(f"[ERROR] {type(e).__name__}: {e}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)
