
# import numpy as np
import matplotlib.pyplot as plt
from typing import Any

from tqdm import tqdm


plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei']


def time_it(func):
    def wrapper(*args, **kwargs):
        import time
        start = time.time()
        result = func(*args, **kwargs)
        print(f'{func.__name__} took {time.time() - start:.2f} seconds')
        return result
    return wrapper


def advance_seed(seed: int) -> int:
    seed ^= seed << 13
    seed = seed & 0xFFFFFFFF
    seed ^= seed >> 17
    seed ^= seed << 15
    seed = seed & 0xFFFFFFFF
    return seed


@time_it
def revert_seed(target: int) -> list[int]:
    # return (seed & 0xFFFFFFFF) == target
    result = []
    for seed in tqdm(range(2**32)):
        if advance_seed(seed) == target:
            result.append(seed)
    return result


def get_rarity(seed, rate_cum_sum):
    seed_mod = seed % 10000
    return next(idx for idx, cum_sum in enumerate(rate_cum_sum) if seed_mod < cum_sum)


def get_unit(seed, rarity, banner_units, removed_indices: list[int] | None = None) -> tuple[int, str]:
    # units = banner_units[rarity]
    # if removed_index != -1:
    #     print(f'{rarity=}, {banner_units=}, {removed_index=}')
    units = banner_units
    if removed_indices is None:
        seed_mod = seed % len(units)
        return seed_mod, units[seed_mod]

    num_units_in_pool = len(units) - len(removed_indices)
    seed_mod = seed % num_units_in_pool
    for removed_index in removed_indices:
        if seed_mod >= removed_index:
            seed_mod += 1
    # print(f'{units=}, {seed_mod=}, {units[seed_mod]=}')
    return seed_mod, units[seed_mod]


def check(seed, rolls, banner_rate_cum_sum, banner_units, banner_rerollable_pools):
    last_roll = -1
    for user_roll in rolls:
        seed = advance_seed(seed)
        rarity = get_rarity(seed, banner_rate_cum_sum)

        seed = advance_seed(seed)
        unit_index, unit_id = get_unit(seed, rarity, banner_units)
        if unit_id == last_roll and rarity in banner_rerollable_pools:
            seed = advance_seed(seed)
            _, rerolled_unit_id = get_unit(seed, rarity, banner_units, removed_index=unit_index)
            if user_roll != rerolled_unit_id:
                return False
            last_roll = rerolled_unit_id
        else:
            if user_roll != unit_id:
                return False
            last_roll = unit_id
    return True


def search_range(data):
    # worker_number = data['workerNumber']
    start_seed = data['startSeed']
    end_seed = data['endSeed']
    rolls = data['rolls']
    banner_rate_cum_sum = data['bannerRateCumSum']
    banner_units = data['bannerUnits']
    banner_rerollable_pools = data['bannerRerollablePools']

    one_tenth_block = (end_seed - start_seed) / 10
    percentage_searched = 0
    output_breakpoint = start_seed + one_tenth_block

    for seed in range(start_seed, end_seed):
        if seed >= output_breakpoint:
            percentage_searched += 10
            print(f"Percentage searched: {percentage_searched}")
            output_breakpoint += one_tenth_block
        seed_is_valid = check(seed, rolls, banner_rate_cum_sum, banner_units, banner_rerollable_pools)
        if seed_is_valid:
            print(f"Seed found: {seed}")


""""
export const generateAllRolls = (seed: number, numRolls: number) => {
  const selectedBanners = getQueryParam("banners").split(",");
  const banners = AllBanners.filter((banner) =>
    selectedBanners.includes(banner.shortName)
  );
  return banners.map((banner) => ({
    bannerName: banner.name,
    bannerShortName: banner.shortName,
    trackA: generateRolls(seed, numRolls, banner),
    trackB: generateRolls(advanceSeed(seed), numRolls, banner),
  }));
};
"""


def generate_rolls(seed: int, num_rolls: int, banner):
    rolls = []

    last_roll = ""
    for _ in range(num_rolls):
        roll: dict[str, Any] = {}

        # Calculate rarity
        seed = advance_seed(seed)
        rarity_seed = seed
        rarity = get_rarity(rarity_seed, banner['rateCumSum'])
        roll['raritySeed'] = rarity_seed
        roll['rarity'] = rarity

        # Calculate unit if the previous unit was distinct
        seed = advance_seed(seed)
        unit_seed = seed
        # print(f"unit_seed = {unit_seed}")
        # print(f"rarity = {rarity}")
        # print(f"banner['pools'][rarity]['units'] = {banner['pools'][rarity]['units']}")
        unit_index, unit_name = get_unit(unit_seed, rarity, banner['pools'][rarity]['units'])
        roll['unitIfDistinct'] = {
            'unitName': unit_name,
            'unitSeed': unit_seed,
        }

        # Calculate unit if the previous unit was a dupe
        if banner['pools'][rarity]['reroll']:
            reroll_seed = unit_seed
            reroll_unit_name = unit_name
            reroll_removed_indices = [unit_index]
            reroll_times = 0
            while reroll_unit_name == unit_name:
                reroll_times += 1
                reroll_seed = advance_seed(reroll_seed)
                reroll_index, reroll_unit_name = get_unit(
                    reroll_seed, rarity, banner['pools'][rarity]['units'],
                    removed_indices=reroll_removed_indices,
                )
                # reroll_index, reroll_unit_name = get_unit(
                #     reroll_seed, rarity, banner['pools'][rarity]['units'],
                #     removed_index=reroll_removed_indices[0],
                # )
                reroll_removed_indices.append(reroll_index)
            roll['unitIfDupe'] = {
                'unitName': reroll_unit_name,
                'unitSeed': reroll_seed,
                'rerolledTimes': reroll_times,
            }

        if unit_name == last_roll and banner['pools'][rarity]['reroll']:
            roll['unitName'] = reroll_unit_name
            roll['unitSeed'] = reroll_seed
            roll['rerolledTimes'] = reroll_times
            seed = reroll_seed
        else:
            roll['unitName'] = unit_name
            roll['unitSeed'] = unit_seed

        # last_roll = roll['unitIfDistinct']['unitName']
        last_roll = roll['unitName']
        rolls.append(roll)

    return rolls, seed


def generate_roll_guarantee(seed: int, banner) -> dict[str, Any]:
    seed = advance_seed(seed)
    seed = advance_seed(seed)
    units = banner['pools'][3]['units']
    seed_mods = seed % len(units)
    roll = {}
    roll['unitName'] = units[seed_mods]
    roll['unitSeed'] = seed
    return roll


def gen_seed_mods(seed: int, num_rolls: int, skip_first=False, step=2):
    seed_mods = []
    if skip_first:
        seed = advance_seed(seed)
    for _ in range(num_rolls):
        seed = advance_seed(seed)
        seed_mods.append(seed % 10000)
        for _ in range(step - 1):
            seed = advance_seed(seed)
    return seed_mods


def next_nth_seed(seed: int, n: int):
    for _ in range(n):
        seed = advance_seed(seed)
    return seed


""" --------------------- main --------------------- """


def main():

    banner = {
        'rateCumSum': [7000, 9500, 10000],
        'pools': [
            {'rate': 7000,
             'units': [
                 '貓咪格鬥家', '鬥牛士貓', '貓咪探測器', '拳擊手貓', '樹剪貓',
                 '貓咪陰陽師', '超能力貓', '人魚貓', '搖滾貓', '發條貓',
                 '高蹺貓', '神槍手貓', '魔劍士貓', '弓箭手貓', '魔女貓',
                 '薩滿貓', '占卜貓', '僧侶貓', '小偷貓', '海賊貓',
                 '鬥士貓', '侏羅貓', '美容貓', '車輪貓', '跳跳貓'
             ],
             'reroll': False},
            {'rate': 2500,
             'units': [
                 '遭洗腦的貓咪', '遭洗腦的坦克貓', '遭洗腦的牛貓', '湖中女神貓', '擊劍貓',
                 '業餘撐杆跳貓', '衝浪貓', '麵包機貓', '冰刀二人組', '舉重貓',
                 '窗邊少女貓', '壽司貓', '浴缸貓', '蘋果貓', '快泳貓',
                 '御宅貓', '暖桌貓', '放浪貓弟', '貓咪番長', '菩薩貓'
             ],
             'reroll': False},
            {'rate': 500,
             'units': [
                '婚禮蛋糕機器貓', '婚紗異能貓', '祝福神克羅諾絲', '海龍達萊亞薩', '不死女薇薇',
                '白鶴貓', '前田慶次'
             ],
             'reroll': False},
        ],
    }

    banner = {
        'pools': [
            {'rate': 800, 'units': ['5k XP'], 'reroll': False},
            {'rate': 5000, 'units': ['加速', '貓型電腦', '10k XP', '30k XP'], 'reroll': True},
            {'rate': 3000, 'units': ['土豪貓', '洞悉先機', '狙擊手', '100k XP'], 'reroll': False},
            {'rate': 1000, 'units': ['蛋N205', '蛋N203', '蛋N201'], 'reroll': False},
            {'rate': 200, 'units': ['1M XP'], 'reroll': False},
        ],
        'rateCumSum': []
    }
    cum_sum = 0
    for pool in banner['pools']:
        cum_sum += pool['rate']
        banner['rateCumSum'].append(cum_sum)

    assert banner['rateCumSum'][-1] == 10000

    histroy_unit_result = {}
    histroy_rarity_result = {}

    items = [
        '5k XP', '10k XP', '加速', '土豪貓', '貓型電腦', '洞悉先機', '狙擊手', '30k XP', '100k XP',
        '蛋N205', '蛋N203', '蛋N201', '1M XP'
    ]

    # item_to_index = {item: i for i, item in enumerate(items)}
    index_to_item = {i: item for i, item in enumerate(items)}

    seeds = []
    rarity_seed_mods = []
    unit_seed_mods = []
    results = []
    seed_result_pairs = []

    seed = 0

    def process_one_pull(result_str: str):
        nonlocal seed, seeds, rarity_seed_mods, unit_seed_mods, results, seed_result_pairs
        seed_result_pairs.append((seed, result_str))
        seeds.append(seed)
        seed = advance_seed(seed)
        rarity_seed_mods.append(seed % 10000)
        seed = advance_seed(seed)
        unit_seed_mods.append(seed % 10000)
        results.append(result_str)
        # seed = next_nth_seed(seed, step - skip_first)

    # process_one_pull('5k XP') # 804175646

    def process_histroy_result(histroy_result, seed_mods, result, skip_end=False):
        for i in range(len(seed_mods) - skip_end):
            histroy_result[seed_mods[i]] = result[i]
            # histroy_result[seed_mods[i]] = item_to_index[result[i]]

    seed = 804175646

    # seed = 73275311 # 大B新娘池
    # for _ in range(3):
    #     pred_rolls, guarantee_seed= generate_rolls(seed, 9, banner)
    #     guarantee_roll = generate_roll_guarantee(guarantee_seed, banner)
    #     pred_rolls.append(guarantee_roll)

    #     pred_rolls = [roll['unitName'] for roll in pred_rolls]

    #     print(f'{pred_rolls=}')

    #     seed = next_nth_seed(guarantee_seed, 2)

    # # print(f'{seed=}')

    # exit()

    pull_results = []
    seeds = []

    # process_one_pull('洞悉先機') # 804175646
    # process_one_pull('100k XP') # 1310109673
    # process_one_pull('10k XP') # 3540099919
    # process_one_pull('加速') # 859174014
    # process_one_pull('狙擊手') # notsure like 802....
    # process_one_pull('蛋N205') # 869332214
    # process_one_pull('土豪貓') # 2467264071
    # process_one_pull('100k XP') # 2415077092
    # process_one_pull('30k XP') # 3816806159
    # process_one_pull('蛋N201') # 3995589187 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('洞悉先機') # 4256402801
    # process_one_pull('洞悉先機') # 4232122649
    # process_one_pull('5k XP') # 2601239409
    # process_one_pull('貓型電腦') # 3140134637
    # process_one_pull('100k XP') # 3078774201
    # process_one_pull('狙擊手') # 2804225387
    # process_one_pull('30k XP') # 4216813562
    # process_one_pull('10k XP') # 2838170467
    # process_one_pull('貓型電腦') # 36493383
    # seed = advance_seed(seed)
    # # seed = next_nth_seed(seed, 3)
    # process_one_pull('蛋N205') # 1039175929 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('10k XP') # 1630278474
    # process_one_pull('30k XP') # 1384319454
    # seed = advance_seed(seed)
    # # seed = next_nth_seed(seed, 3)
    # process_one_pull('100k XP') # 3436270136
    # process_one_pull('100k XP') # 3795337331
    # process_one_pull('土豪貓') # 34639999
    # process_one_pull('土豪貓') # 4024130020
    # process_one_pull('貓型電腦') # 2231541432
    # process_one_pull('洞悉先機') # 3301862545
    # process_one_pull('狙擊手') # 1430946333
    # process_one_pull('蛋N205') # 1766821938 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('加速') # 695688846
    # process_one_pull('貓型電腦') # 1911654020
    # seed = advance_seed(seed)
    # # seed = next_nth_seed(seed, 3)
    # process_one_pull('100k XP') # 2495137434
    # process_one_pull('30k XP') # 225727163
    # process_one_pull('5k XP') # 1432537571
    # process_one_pull('洞悉先機') # 3392604396
    # process_one_pull('土豪貓') # 285994597
    # process_one_pull('加速') # 339122148
    # process_one_pull('洞悉先機') # 3772548492
    # process_one_pull('蛋N203') # 1838909753 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('蛋N205') # 1655214742
    # process_one_pull('5k XP') # 3549681282
    # process_one_pull('10k XP') # 285352488
    # process_one_pull('5k XP') # 1414703234
    # process_one_pull('10k XP') # 2589131784
    # process_one_pull('蛋N201') # 3551368646
    # process_one_pull('加速') # 3799661249
    # process_one_pull('10k XP') # 3727174736
    # process_one_pull('30k XP') # 4215713832
    # seed = advance_seed(seed)
    # # seed = next_nth_seed(seed, 3)
    # process_one_pull('蛋N203') # 1681700047 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('貓型電腦') # 325092721
    # process_one_pull('10k XP') # 1847170589
    # process_one_pull('土豪貓') # 456069510
    # process_one_pull('30k XP') # 1580214292
    # process_one_pull('100k XP') # 1842506031
    # process_one_pull('30k XP') # 3288381167
    # process_one_pull('10k XP') # 194405111
    # process_one_pull('洞悉先機') # 1026706594
    # process_one_pull('30k XP') # 3694676593
    # process_one_pull('蛋N203') # 3089996367 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('貓型電腦') # 3728927311
    # process_one_pull('100k XP') # 1368914945
    # process_one_pull('土豪貓') # 3519698547
    # process_one_pull('30k XP') # 1511704368
    # process_one_pull('10k XP') # 477203143
    # process_one_pull('土豪貓') # 3783383574
    # process_one_pull('蛋N205') # 1808279740
    # process_one_pull('洞悉先機') # 1167511221
    # process_one_pull('土豪貓') # 3998543001
    # process_one_pull('蛋N205') # 949870224 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('狙擊手') # 2204473518
    # process_one_pull('10k XP') # 2791881858
    # process_one_pull('土豪貓') # 547712986
    # process_one_pull('加速') # 155343632
    # process_one_pull('洞悉先機') # 1366835760
    # process_one_pull('加速') # 1074046833
    # process_one_pull('蛋N203') # 2797089504
    # process_one_pull('10k XP') # 2747907181
    # process_one_pull('5k XP') # 4024915098
    # process_one_pull('蛋N201') # 2761445488 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('5k XP') # 2567571917
    # process_one_pull('100k XP') # 2685519077
    # process_one_pull('貓型電腦') # 3689612359
    # process_one_pull('加速') # 1349829029
    # process_one_pull('10k XP') # 2927388828
    # seed = next_nth_seed(seed, 1)
    # process_one_pull('貓型電腦') # 1583519854
    # process_one_pull('5k XP') # 2428637749
    # process_one_pull('洞悉先機') # 2633896287
    # process_one_pull('蛋N203') # 3012645681
    # process_one_pull('蛋N203') # 4000636735 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('加速') # 2832743965
    # process_one_pull('100k XP') # 3666989280
    # process_one_pull('狙擊手') # 3987444419
    # process_one_pull('加速') # 1306965598
    # process_one_pull('30k XP') # 876096272
    # seed = next_nth_seed(seed, 1)
    # process_one_pull('5k XP') # 3676951616
    # process_one_pull('蛋N205') # 3572311853
    # process_one_pull('1M XP') # 234081045
    # process_one_pull('狙擊手') # 390062679
    # process_one_pull('蛋N203') # 236404946 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('加速') # 1678813978 -- not sure
    # # seed = next_nth_seed(seed, 2)
    # process_one_pull('5k XP') # 4289878728
    # process_one_pull('加速') # 3050595052
    # process_one_pull('狙擊手') # 404406916
    # process_one_pull('加速') # 1196282886
    # process_one_pull('30k XP') # 1776883728
    # process_one_pull('貓型電腦') # 1438313631
    # process_one_pull('狙擊手') # 3999753781
    # process_one_pull('30k XP') # 1479713690
    # process_one_pull('蛋N203') # 2826704047 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('蛋N201') # 3277662916
    # process_one_pull('30k XP') # 1263199529
    # process_one_pull('土豪貓') # 1415772787
    # process_one_pull('5k XP') # 4179164276
    # process_one_pull('30k XP') # 3544844104
    # process_one_pull('加速') # 2302609415
    # process_one_pull('蛋N203') # 2899354304
    # process_one_pull('10k XP') # 2170466953
    # process_one_pull('5k XP') # 117716826
    # process_one_pull('蛋N203') # 740917707 -- 保底
    # # seed = next_nth_seed(seed, 2)

    # process_one_pull('30k XP') # 3496651975
    # process_one_pull('10k XP') # 1291804587
    # process_one_pull('100k XP') # 1705620066
    # process_one_pull('加速') # 3921697087
    # process_one_pull('10k XP') # 337401768
    # process_one_pull('洞悉先機') # 2174083090
    # process_one_pull('蛋N201') # 2869222473
    # process_one_pull('10k XP') # 1871627018
    # process_one_pull('洞悉先機') # 282312890
    # process_one_pull('蛋N203') # 4149421761 -- 保底
    # # seed = next_nth_seed(seed, 2)

    seeds.append(804175646)
    pull_results.append(['洞悉先機', '100k XP', '10k XP', '加速', '狙擊手', '蛋N205', '土豪貓', '100k XP', '30k XP', '蛋N201'])

    seeds.append(4256402801)
    pull_results.append(['洞悉先機', '洞悉先機', '5k XP', '貓型電腦', '100k XP', '狙擊手', '30k XP', '10k XP', '貓型電腦', '蛋N205'])

    seeds.append(1630278474)
    pull_results.append(['10k XP', '30k XP', '100k XP', '100k XP', '土豪貓', '土豪貓', '貓型電腦', '洞悉先機', '狙擊手', '蛋N205'])

    seeds.append(695688846)
    pull_results.append(['加速', '貓型電腦', '100k XP', '30k XP', '5k XP', '洞悉先機', '土豪貓', '加速', '洞悉先機', '蛋N203'])

    seeds.append(1655214742)
    pull_results.append(['蛋N205', '5k XP', '10k XP', '5k XP', '10k XP', '蛋N201', '加速', '10k XP', '30k XP', '蛋N203'])

    seeds.append(325092721)
    pull_results.append(['貓型電腦', '10k XP', '土豪貓', '30k XP', '100k XP', '30k XP', '10k XP', '洞悉先機', '30k XP', '蛋N203'])

    seeds.append(3728927311)
    pull_results.append(['貓型電腦', '100k XP', '土豪貓', '30k XP', '10k XP', '土豪貓', '蛋N205', '洞悉先機', '土豪貓', '蛋N205'])

    seeds.append(2204473518)
    pull_results.append(['狙擊手', '10k XP', '土豪貓', '加速', '洞悉先機', '加速', '蛋N203', '10k XP', '5k XP', '蛋N201'])

    seeds.append(2567571917)
    pull_results.append(['5k XP', '100k XP', '貓型電腦', '加速', '10k XP', '貓型電腦', '5k XP', '洞悉先機', '蛋N203', '蛋N203'])

    seeds.append(2832743965)
    pull_results.append(['加速', '100k XP', '狙擊手', '加速', '30k XP', '5k XP', '蛋N205', '1M XP', '狙擊手', '蛋N203'])

    seeds.append(1678813978)
    pull_results.append(['加速', '5k XP', '加速', '狙擊手', '加速', '30k XP', '貓型電腦', '狙擊手', '30k XP', '蛋N203'])

    seeds.append(3277662916)
    pull_results.append(['蛋N201', '30k XP', '土豪貓', '5k XP', '30k XP', '加速', '蛋N203', '10k XP', '5k XP', '蛋N203'])

    seeds.append(3496651975)
    pull_results.append(['30k XP', '10k XP', '100k XP', '加速', '10k XP', '洞悉先機', '蛋N201', '10k XP', '洞悉先機', '蛋N203'])

    print_dict = False
    show_plot = False
    # show_plot = True
    # test_result = False
    test_result = True

    if test_result:
        correct_count, total_count = 0, 0
        # print(f'{len(seeds)=}, {len(unit_seed_mods)=}, {len(results)=}')
        # for i in range(len(seeds)):
        #     cur_seed = seeds[i * 10]
        for seed, result in zip(seeds, pull_results):

            pred_rolls, guarantee_seed = generate_rolls(seed, 9, banner)
            guarantee_roll = generate_roll_guarantee(guarantee_seed, banner)
            pred_rolls.append(guarantee_roll)

            for j in range(10):
                correct = result[j] == pred_rolls[j]['unitName']
                if correct:
                    correct_count += 1
                total_count += 1
                print(f'{'Correct' if correct else 'Wrong'}: {result[j]} -> {pred_rolls[j]["unitName"]}')

        print(
            f'correct_count = {correct_count}, total_count = {total_count}, '
            f'match_rate = {correct_count / total_count * 100:.2f}%'
        )

    exit()

    # print(f'{seeds=}')
    # print(f'{unit_seed_mods=}')
    # print(f'{results=}')
    process_histroy_result(histroy_unit_result, unit_seed_mods, results)
    process_histroy_result(histroy_rarity_result, rarity_seed_mods, results)

    histroy_unit_result = {k: v for k, v in sorted(histroy_unit_result.items())}
    histroy_rarity_result = {k: v for k, v in sorted(histroy_rarity_result.items())}

    histroy_unit_result = {k: v for k, v in sorted(histroy_unit_result.items())
                           if v != '5k XP' and v != '1M XP' and not v.startswith('蛋')}

    interval = []
    cut = 32
    interval_width = 10000 / cut

    for i in range(cut):
        interval.append(i * interval_width)

    if print_dict:
        print(f'{histroy_unit_result=}')
        print(f'{histroy_rarity_result=}')

    item_unit_keys = {}
    item_rarity_keys = {}

    for k, v in histroy_unit_result.items():
        if v not in index_to_item:
            item = v
        else:
            item = index_to_item[v]
        # print(f'{k=}, {v=}, {item=}')
        if item not in item_unit_keys:
            item_unit_keys[item] = [k]
        else:
            item_unit_keys[item].append(k)

    for k, v in histroy_rarity_result.items():
        if v not in index_to_item:
            item = v
        else:
            item = index_to_item[v]
        if item not in item_rarity_keys:
            item_rarity_keys[item] = [k]
        else:
            item_rarity_keys[item].append(k)

    if print_dict:
        # print two dict by item
        for item in items:
            print(f'{item} -> ', end='')
            if item in item_unit_keys:
                print(f'unit: {item_unit_keys[item]}', end=' ')
            if item in item_rarity_keys:
                print(f'rarity: {item_rarity_keys[item]}')
            print()

    if show_plot:
        fig, axs = plt.subplots(2)
        fig.suptitle('unit and rarity result')

        x, y = zip(*histroy_unit_result.items())
        axs[0].plot(x, y)
        axs[0].set_title('unit result')

        # for x in interval:
        #     axs[0].axvline(x=x, color='r', linestyle='--')

        x, y = zip(*histroy_rarity_result.items())
        axs[1].plot(x, y)
        axs[1].set_title('rarity result')

        # add a vertical line at x = 800, 8800, 9800
        axs[1].axvline(x=800, color='r', linestyle='--')
        axs[1].axvline(x=8800, color='r', linestyle='--')
        axs[1].axvline(x=9800, color='r', linestyle='--')

        plt.show()
        # plt.savefig('output.png')

    # exit()

    # seed = 804175646
    # pull_count = 20

    # rolls = generate_rolls(804175646, pull_count, banner)
    # # start_idx = -pull_count + pull_count // 10 + 1
    # idx = 0
    # for i, roll in enumerate(rolls):
    #     if i % 10 == 0:
    #         continue
    #     print(roll, '->', results[idx])
    #     idx += 1

    if test_result:
        match_count, total_count = 0, 0
        for seed, result in seed_result_pairs:
            roll = generate_rolls(seed, 1, banner)[0]
            # print(roll['unitIfDistinct']['unitName'], '->', result)
            if roll['unitIfDistinct']['unitName'] == result:
                match_count += 1
            total_count += 1

        print(
            f'match_count = {match_count}, total_count = {total_count}, '
            f'match_rate = {match_count / total_count * 100:.2f}%'
        )

    print(f'next seed = {seed}')

    # for _ in range(10):
    #     seed = advance_seed(seed)
    #     print(seed)


if __name__ == '__main__':
    main()
