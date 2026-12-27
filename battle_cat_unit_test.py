

import os
import re
import unittest

import cv2

from battle_cat import get_budgets, get_slot_prices


TEST_DIR = R"cat\testcase"


class TestBudgetExtraction(unittest.TestCase):
    TEST_DIR = os.path.join("cat", "testcase", "budget")

    def test_budget(self):
        total = 0
        passed = 0
        failed_cases = []
        for filename in os.listdir(self.TEST_DIR):
            # match the name: budget_img_{budget}_{max_budget}.png
            match = re.match(r"budget_img_(\d+)_(\d+).png", filename)
            if not match:
                continue
            expected_budget = int(match.group(1))
            expected_max_budget = int(match.group(2))

            image = cv2.imread(os.path.join(self.TEST_DIR, filename))
            self.assertIsNotNone(image, f"Failed to read image {filename}")

            total += 1

            # check if the budget is correct
            budget, max_budget = get_budgets(image)

            try:
                self.assertEqual(budget, expected_budget,
                                 f"Failed for {filename}: expected budget {expected_budget}, got {budget}")
                self.assertEqual(max_budget, expected_max_budget,
                                 f"Failed for {filename}: expected max_budget {expected_max_budget}, got {max_budget}")
                passed += 1
            except AssertionError as e:
                print(e)
                failed_cases.append((
                    filename,
                    f"Expected ({expected_budget}, {expected_max_budget}), got ({budget}, {max_budget})"
                ))

        print(f"\nTest Summary: {passed}/{total} passed ({100 * passed / total:.1f}%)")
        if failed_cases:
            print("Failed cases:")
            for fname, reason in failed_cases:
                print(f"  {fname}: {reason}")


class TestSlotPricesExtraction(unittest.TestCase):
    TEST_DIR = os.path.join("cat", "testcase", "slot_prices")

    def test_slot_prices(self):
        total = 0
        passed = 0
        failed_cases = []
        for filename in os.listdir(self.TEST_DIR):
            # match the name: slot_prices_img_{price1}_{price2}.png
            SLOT_PRICES_PATTERN = r"slot_prices_img" + r"_(\d+)" * 10 + r".png"

            match = re.match(SLOT_PRICES_PATTERN, filename)
            if not match:
                continue
            expected_prices = tuple(int(match.group(i)) for i in range(1, 11))
            image = cv2.imread(os.path.join(self.TEST_DIR, filename))
            self.assertIsNotNone(image, f"Failed to read image {filename}")
            total += 1
            # check if the slot prices are correct
            prices = get_slot_prices(image)
            try:
                self.assertEqual(prices, expected_prices,
                                 f"Failed for {filename}: expected prices {expected_prices}, got {prices}")
                passed += 1
            except AssertionError as e:
                print(e)
                failed_cases.append((filename, f"Expected {expected_prices}, got {prices}"))
        print(f"\nTest Summary: {passed}/{total} passed ({100 * passed / total:.1f}%)")
        if failed_cases:
            print("Failed cases:")
            for fname, reason in failed_cases:
                print(f"  {fname}: {reason}")


if __name__ == "__main__":
    unittest.main(verbosity=2)

    # image = cv2.imread("cat/testcase/budget/budget_img_836_12000.png")
    # budget, max_budget = get_budgets(image)
    # print(f"Budget: {budget}, Max Budget: {max_budget}")
