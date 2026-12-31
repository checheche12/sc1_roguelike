"""Regression cases for the submitted campaign reports. No player record access."""
from collections import Counter
from copy import deepcopy
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from sc1.campaign import air_legend_balance, checkpoint_growth, phased_growth, rework_growth, talent_balance
from sc1.campaign.catalog import ORIGINAL_PROFILE, missions_for_profile
from sc1.campaign.runtime_catalog import load_catalog
from sc1.manager.catalog_view import CatalogWindow, catalog_entries, matching_entries
from sc1.manager.store import GrowthChoicesPending, open_campaign_store


class FeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(expected_version=2)
        cls.rows = catalog_entries()

    def test_catalog_includes_unowned_entries_and_separates_old_records(self):
        current = matching_entries(self.rows)
        self.assertEqual(Counter(e.kind for e in current), {"재능": 266, "저주": 33})
        self.assertEqual(Counter(e.race for e in current if e.kind == "재능"),
                         {"공통": 20, "테란": 81, "저그": 75, "프로토스": 90})
        self.assertTrue(all(e.name and e.description for e in current))
        all_ids = {x["id"] for kind in ("talents", "curses") for x in self.catalog[kind]}
        self.assertEqual({e.identity for e in matching_entries(self.rows, include_old=True)}, all_ids)
        self.assertEqual(len(self.rows), len(all_ids))
        self.assertFalse(any(rework_growth.option_has_retired({"id": e.identity}, self.catalog) for e in current))

    def test_korean_aliases_filters_and_misses(self):
        names = lambda *a, **kw: {e.name for e in matching_entries(self.rows, *a, **kw)}
        self.assertIn("기사단 정신 비축", names("다크아칸 마나", "재능", "프로토스"))
        self.assertEqual(names("다칸 마나"), names("다크 아콘 에너지"))
        self.assertTrue({"위상탄 가속","드라군 화력 교범"} <= names("드라군 공속"))
        self.assertIn("공격 간격은 그대로",matching_entries(self.rows,"위상탄 가속")[0].description)
        self.assertTrue({"위상탄 가속", "위상탄 재유도", "보조 위상탄"} <= names("용기병 위상탄"))
        self.assertEqual(names("드라군", race="저그", kind="재능"), set())
        self.assertEqual(names("하늘의 지배자들", "저주", "공통", "전설"), {"하늘의 지배자들"})
        self.assertEqual(names("하늘의 지배자들", rarity="일반"), set())

    def test_catalog_window_can_be_filtered_reset_and_closed_without_a_record(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        root.withdraw()
        self.addCleanup(root.destroy)
        view = CatalogWindow(root)
        view.withdraw()
        self.assertEqual(len(view.tree.get_children()), 299)
        view.query.set("위상탄 가속")
        self.assertIn("100%", view.details.get("1.0", "end"))
        view.query.set("not_a_result")
        self.assertIn("검색 결과가 없습니다", view.details.get("1.0", "end"))
        view.include_old.set(True)
        view.query.set("")
        self.assertEqual(len(view.tree.get_children()), len(self.rows))
        view.reset()
        self.assertEqual(len(view.tree.get_children()), 299)
        view.destroy()

    def test_shared_ordinal_cannot_retire_a_curse(self):
        for key, expected in (("talents", True), ("curses", False)):
            item = next(x for x in self.catalog[key] if x.get("rework_revision") == 5 and x["effect_ordinal"] == 33)
            self.assertEqual(rework_growth.unit_offer_removed(item), expected)
            self.assertEqual(rework_growth.option_has_retired(item, self.catalog), expected)
            self.assertEqual(rework_growth.option_has_retired({"id": item["id"]}, self.catalog), expected)

    def test_repeated_balance_steps_preserve_later_catalog_revisions(self):
        rebuilt = deepcopy(self.catalog)
        talent_balance.decorate(rebuilt)
        air_legend_balance.decorate(rebuilt)
        self.assertEqual(rebuilt, self.catalog)
        for n, key, value in ((46, "nuclear_warning_frames", 36), (103, "swarm_radius_tiles", 5),
                              (113, "shield_armor_bonus", 3)):
            card = rebuilt["talents"][238 + n]
            card["effect"]["qa_revision"] = 2026101610
            card["effect"].pop(key)
            talent_balance.decorate(rebuilt)
            air_legend_balance.decorate(rebuilt)
            self.assertEqual(card["effect"][key], value)

    def test_reconnect_preserves_actual_legendary_curse_offer_in_both_protocols(self):
        mission = 105
        entry = next(m for m in missions_for_profile(ORIGINAL_PROFILE) if m.mission_id == mission)

        def fixed_draw(conn, mid, offer, eligible, rng):
            # Pick a valid set deterministically without changing the eligible pool.
            return sorted(eligible, key=lambda item: item["effect_ordinal"] != 33)[:3]

        for version, engine, last in ((1, phased_growth, 2), (2, checkpoint_growth, 3)):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as folder:
                db = Path(folder) / "test.sqlite3"
                store = open_campaign_store(db, curses_per_mission=3)
                with closing(sqlite3.connect(db)) as conn:
                    conn.execute("UPDATE campaign SET completed_mask=? WHERE id=1", (entry.required_mask,))
                    conn.commit()

                nonce = None

                def load():
                    try:
                        return store.restore_growth_phase(mission, 2, phase, nonce=nonce, phase_version=version)
                    except GrowthChoicesPending as pending:
                        return pending.state

                with patch.object(engine, "_diverse_curses", side_effect=fixed_draw):
                    for phase in range(1, last + 1):
                        state = load()
                        while state.get("offer"):
                            offer = state["offer"]
                            if phase == last and offer["kind"] == "curse":
                                break
                            state = store.choose_growth_phase_slot(
                                offer["offer_id"], 1, offer["revision"], mission, 2,
                                choice_kind=1 if offer["kind"] == "talent" else 2,
                                phase=phase, nonce=nonce, phase_version=version)
                        if phase != last:
                            nonce = load()["nonce"]
                saved = state["offer"]
                self.assertEqual(saved["candidates"][0]["name"], "하늘의 지배자들")
                store = open_campaign_store(db, curses_per_mission=3)
                self.assertEqual(load()["offer"], saved)
                store.choose_growth_phase_slot(saved["offer_id"], 1, saved["revision"], mission, 2,
                                               choice_kind=2, phase=phase, nonce=nonce, phase_version=version)
                self.assertEqual(load()["completed_phase"], phase)
