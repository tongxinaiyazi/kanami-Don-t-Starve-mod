import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/python-deps"))
from lupa.lua51 import LuaRuntime


class DefenseCatalog(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime()
        scripts = ROOT / "mods/klbq_kanami/scripts"
        for module in ("klbq_kanami/defense_catalog_data", "klbq_kanami/defense_catalog"):
            source = scripts / f"{module}.lua"
            self.assertTrue(source.is_file(), f"Missing Lua module {module}")
            self.lua.execute(
                f"package.preload[...] = function()\n{source.read_text(encoding='utf-8')}\nend",
                module,
            )
        self.catalog = self.lua.eval('require("klbq_kanami/defense_catalog")')

    def test_default_candidates_are_sorted_and_do_not_need_spawned_entities(self):
        keys = list(self.catalog.Keys().values())
        self.assertEqual(keys, sorted(set(keys)))
        for creature in (
            "pigman", "spider_warrior", "beefalo", "worm", "penguin", "clayhound",
            "leif_sparse", "nightmarebeak", "alterguardian_phase3", "oceanfish_small_1",
            "shadowthrall_horns",
        ):
            with self.subTest(creature=creature):
                self.assertIn(creature, keys)
        for prefab in (
            "wilson", "spiderden", "crabking_cannontower", "silk", "charlie_boss_projectile",
            "oceanfish_small_1_inv",
        ):
            with self.subTest(prefab=prefab):
                self.assertNotIn(prefab, keys)

    def test_matches_english_names_prefab_ids_pinyin_and_chinese(self):
        for prefab, query in (
            ("shadowthrall_horns", " INK BL "),
            ("shadowthrall_horns", "thrall_hor"),
            ("spider_warrior", "zhu zhan"),
            ("spider_warrior", "ZHUZHAN"),
            ("spider_warrior", "蜘蛛战"),
            ("deerclops", "Du Yan Ju"),
            ("deerclops", "dú yǎn jù"),
            ("deerclops", "  "),
            ("canary_poisoned", "jinsiquezhongdu"),
            ("canary_poisoned", "Canary Volatile"),
            ("alterguardian_phase3", "tian ti ying xiong"),
        ):
            with self.subTest(prefab=prefab, query=query):
                self.assertIs(self.catalog.Match(prefab, query), True)
        self.assertIs(self.catalog.Match("spider_warrior", "spider queen"), False)
        self.assertIs(self.catalog.Match("spider_warrior", "%"), False)

    def test_modded_creature_matches_its_id_and_live_display_name(self):
        self.lua.execute('STRINGS = {NAMES = {EXAMPLE_MOB = "Marsh Wyvern"}}')
        self.assertIs(self.catalog.Match("example_mob", "MPLE_MO"), True)
        self.assertIs(self.catalog.Match("example_mob", "wyv"), True)
        self.lua.execute('STRINGS.NAMES.EXAMPLE_MOB = "沼泽飞龙"')
        self.assertIs(self.catalog.Match("example_mob", "沼泽"), True)

    def test_display_name_uses_the_live_localization_or_a_readable_fallback(self):
        self.assertEqual(self.catalog.Name("alterguardian_phase3"), "Celestial Champion")
        self.lua.execute('STRINGS = {NAMES = {HOUND = "猎犬"}}')
        self.assertEqual(self.catalog.Name("moonhound"), "猎犬")
        self.lua.execute('LOC = {GetLanguage = function() return 1 end}; LANGUAGE = {CHINESE_S = 1}')
        self.assertEqual(self.catalog.Name("alterguardian_phase3"), "天体英雄")
        self.assertEqual(self.catalog.Name("example_mob"), "example_mob")


if __name__ == "__main__":
    unittest.main()
