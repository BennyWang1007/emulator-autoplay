import os
import time
import unittest

import cv2

from tos_toolkit import CardScreenAnalyzer


class TestCardScreenAnalyzer(unittest.TestCase):
    SCREENSHOT_DIR = R"C:\Users\benny\Desktop\Python\script\tos_material\screenshots"

    def __init__(self, methodName="runTest"):
        super().__init__(methodName)
        self.analyzer = CardScreenAnalyzer(screen_size=(900, 1600), dont_load_templates=False)

    def test_template_loading(self):
        while not self.analyzer.is_templates_ready():
            time.sleep(0.5)

        self.assertTrue(self.analyzer.is_templates_ready())
        self.assertGreater(len(self.analyzer.template_safezone_cache), 0)
        self.assertGreater(len(self.analyzer.template_safezone_blur_cache), 0)

    def test_card_matching(self):
        # self.analyzer = CardScreenAnalyzer(screen_size=(900, 1600))

        while not self.analyzer.is_templates_ready():
            time.sleep(0.5)

        screen_image_path = os.path.join(self.SCREENSHOT_DIR, "battle_terry_emilia.png")
        screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
        self.assertIsNotNone(screen_image)
        self.analyzer.set_screen(screen_image)

        result_tuples = self.analyzer.get_member_ids_and_avails()
        # print("Matched card Results (ID, Available):", result_tuples)

        # expect_names = ["terry", "愛蜜莉雅與帕克", "", "", "", "terry"]
        expected_ids = [self.analyzer.name_to_id("terry"),
                        self.analyzer.name_to_id("愛蜜莉雅與帕克"),
                        2924,
                        2092,
                        2924,
                        self.analyzer.name_to_id("terry")]
        expected_avails = [True, True, False, False, True, True]

        self.assertEqual(len(result_tuples), 6)
        for (card_id, avail), (expected_id, expected_avail) in zip(result_tuples, zip(expected_ids, expected_avails)):
            self.assertIsInstance(card_id, int)
            self.assertIsInstance(avail, bool)
            self.assertEqual(card_id, expected_id)
            self.assertEqual(avail, expected_avail)

        res, avail = self.analyzer.test_position_and_avail(0, self.analyzer.name_to_id("terry"))
        self.assertTrue(res)
        self.assertTrue(avail)

        res, avail = self.analyzer.test_position_and_avail(0, self.analyzer.name_to_id("愛蜜莉雅與帕克"))
        self.assertFalse(False)

        res, avail = self.analyzer.test_position_and_avail(1, self.analyzer.name_to_id("愛蜜莉雅與帕克"))
        self.assertTrue(res)
        self.assertTrue(avail)

    def test_test_choose_coleader(self):
        # self.analyzer = CardScreenAnalyzer(screen_size=(900, 1600))

        while not self.analyzer.is_templates_ready():
            time.sleep(0.5)

        screen_image_path = os.path.join(self.SCREENSHOT_DIR, "coleader_list_terry.png")
        screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
        self.analyzer.set_screen(screen_image)

        found, (x1, x2) = self.analyzer.test_choose_coleader("terry")
        self.assertTrue(found)
        self.assertIsInstance(x1, int)
        self.assertIsInstance(x2, int)

    def test_chrono_icon_detection(self):
        # self.analyzer = CardScreenAnalyzer(screen_size=(900, 1600), dont_load_templates=True)

        screen_image_path = os.path.join(self.SCREENSHOT_DIR, "battle_terry_double_skills.png")
        screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
        self.analyzer.set_screen(screen_image)

        found_chrono, (grid_x, grid_y) = self.analyzer.test_chrono_icon()
        self.assertTrue(found_chrono)
        self.assertEqual(grid_x, 2)
        self.assertEqual(grid_y, 0)

        screen_image_path = os.path.join(self.SCREENSHOT_DIR, "battle_moriarty_chrono.png")
        screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
        self.analyzer.set_screen(screen_image)

        found_chrono, (grid_x, grid_y) = self.analyzer.test_chrono_icon()
        self.assertTrue(found_chrono)
        self.assertEqual(grid_x, 4)
        self.assertEqual(grid_y, 0)

        screen_image_path = os.path.join(self.SCREENSHOT_DIR, "battle_terry_emilia.png")
        screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
        self.analyzer.set_screen(screen_image)

        found_chrono, (grid_x, grid_y) = self.analyzer.test_chrono_icon()
        self.assertTrue(found_chrono)
        self.assertEqual(grid_x, 2)
        self.assertEqual(grid_y, 1)

        screen_image_path = os.path.join(self.SCREENSHOT_DIR, "battle_chrono_hidden_runes.png")
        screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
        self.analyzer.set_screen(screen_image)

        found_chrono, (grid_x, grid_y) = self.analyzer.test_chrono_icon()
        self.assertTrue(found_chrono)
        self.assertEqual(grid_x, 5)
        self.assertEqual(grid_y, 3)

        screen_image_path = os.path.join(self.SCREENSHOT_DIR, "battle_moriarty.png")
        screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
        self.analyzer.set_screen(screen_image)
        self.assertFalse(found_chrono)
        self.assertEqual(grid_x, -1)
        self.assertEqual(grid_y, -1)

    def test_gen_simple_route(self):
        # self.analyzer = CardScreenAnalyzer(screen_size=(900, 1600), dont_load_templates=True)

        route = self.analyzer.gen_simple_route((2, 1), (0, -1))
        expected_route_grid = [(2, 1), (1, 1), (0, 1), (0, 0), (0, -1)]
        expected_route = [self.analyzer.grid_to_coords(pos) for pos in expected_route_grid]
        self.assertEqual(route, expected_route)

        route = self.analyzer.gen_simple_route((5, 4), (0, 0))
        expected_route_grid = [(5, 4), (4, 4), (3, 4), (2, 4), (1, 4), (0, 4), (0, 3), (0, 2), (0, 1), (0, 0)]
        expected_route = [self.analyzer.grid_to_coords(pos) for pos in expected_route_grid]
        self.assertEqual(route, expected_route)


if __name__ == "__main__":
    unittest.main()
