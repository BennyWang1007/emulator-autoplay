from typing import Any

# import numpy as np
import matplotlib.pyplot as plt


plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei']


def advance_seed(seed: int) -> int:
    seed ^= seed << 13
    seed = seed & 0xFFFFFFFF
    seed ^= seed >> 17
    seed ^= seed << 15
    seed = seed & 0xFFFFFFFF
    return seed


def get_rarity(seed, rate_cum_sum):
    seed_mod = seed % 10000
    # print(f"seed_mod = {seed_mod}")
    # print(f"rarity = {next(idx for idx, cum_sum in enumerate(rate_cum_sum) if seed_mod < cum_sum)}")
    return next(idx for idx, cum_sum in enumerate(rate_cum_sum) if seed_mod < cum_sum)


def get_unit(seed, rarity, banner_units, removed_index=-1):
    # units = banner_units[rarity]
    units = banner_units
    if removed_index == -1:
        seed_mod = seed % len(units)
    else:
        seed_mod = seed % (len(units) - 1)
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
        print(f"unit_seed: {unit_seed}")
        print(f"rarity: {rarity}")
        print(f"banner['pools'][rarity]['units']: {banner['pools'][rarity]['units']}")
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
            while reroll_unit_name == last_roll:
                reroll_times += 1
                reroll_seed = advance_seed(reroll_seed)
                reroll_index, reroll_unit_name = get_unit(
                    reroll_seed, rarity, banner['pools'][rarity]['units'],
                    removed_index=reroll_removed_indices
                )
                reroll_removed_indices.append(reroll_index)
            roll['unitIfDupe'] = {
                'unitName': reroll_unit_name,
                'unitSeed': reroll_seed,
                'rerolledTimes': reroll_times,
            }
        last_roll = roll['unitIfDistinct']['unitName']
        rolls.append(roll)

    return rolls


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


def main():
    # seed = 3281919561

    banner = {
        'rateCumSum': [7000, 9500, 10000],
        'pools': [
            {'rate': 7000,
             'units': [
                '貓咪格鬥家', '鬥牛士貓', '貓咪探測器', '拳擊手貓', '樹剪貓',
                '貓咪陰陽師', '超能力貓', '人魚貓', '搖滾貓', '發條貓',
                '高蹺貓', '神槍手貓', '魔劍士貓', '弓箭手貓', '魔女貓',
                '薩滿貓', '占卜貓', '僧侶貓', '小偷貓', '海賊貓',
                '鬥士貓', '侏羅貓', '美容貓', '車輪貓', '跳跳貓',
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
                 '婚禮蛋糕機器貓', '婚紗異能貓', '祝福神克羅諾絲', '海龍達萊亞薩', '不死女薇薇', '白鶴貓', '前田慶次'
                 ],
             'reroll': False},
        ],
    }

    # 完美新娘
    # banner = {
    #     'pools': [
    #         {'rate': 800, 'units': ['5k XP'], 'reroll': False},
    #         {'rate': 8000,
    #          'units': [
    #             '加速', '土豪貓', '貓型電腦', '洞悉先機', '狙擊手',
    #             '10k XP', '30k XP', '100k XP'] * 3 +
    #             ['加速', '貓型電腦', '10k XP', '30k XP'] * 2,
    #          'reroll': False},
    #         {'rate': 1000, 'units': ['遠古的蛋N205', '遠古的蛋N203', '遠古的蛋N201'], 'reroll': False},
    #         {'rate': 200, 'units': ['1M XP'], 'reroll': False},
    #     ],
    #     'rateCumSum': []
    # }
    # cum_sum = 0
    # for pool in banner['pools']:
    #     cum_sum += pool['rate']
    #     banner['rateCumSum'].append(cum_sum)

    # assert banner['rateCumSum'][-1] == 10000

    histroy_unit_result = {}
    histroy_rarity_result = {}
    items = [
        '5k XP', '10k XP', '加速', '土豪貓', '貓型電腦', '洞悉先機', '狙擊手', '30k XP', '100k XP',
        '遠古的蛋N205', '遠古的蛋N203', '遠古的蛋N201', '1M XP'
    ]

    # item_to_index = {item: i for i, item in enumerate(items)}
    index_to_item = {i: item for i, item in enumerate(items)}

    unit_seed_mods = []
    rarity_seed_mods = []
    results = []

    def process_histroy_result(histroy_result, seed_mods, result):
        for i in range(len(seed_mods) - 1):
            histroy_result[seed_mods[i]] = result[i]
            # histroy_result[seed_mods[i]] = item_to_index[result[i]]

    def process_ten_pulls(result_list, change_seed=False):
        assert len(result_list) == 10
        nonlocal seed, rarity_seed_mods, unit_seed_mods, results
        if not change_seed:
            seed_bak = seed
        for _ in range(9):
            seed = advance_seed(seed)
            rarity_seed_mods.append(seed % 10000)
            seed = advance_seed(seed)
            unit_seed_mods.append(seed % 10000)

        results += result_list[:-1]
        # TODO: handle last one
        seed = advance_seed(seed)
        seed = advance_seed(seed)

        if not change_seed:
            seed = seed_bak

    skip_first = False
    # step = 2

    seed = 3163331776
    process_ten_pulls([
        '洞悉先機', '10k XP', '洞悉先機', '土豪貓', '30k XP',
        '5k XP', '加速', '貓型電腦', '加速', '遠古的蛋N201'
    ])
    # seed = next_nth_seed(seed, 46)

    seed = 3987674851
    process_ten_pulls([
        '土豪貓', '狙擊手', '30k XP', '貓型電腦', '10k XP',
        '加速', '30k XP', '貓型電腦', '5k XP', '遠古的蛋N201'
    ])
    # seed = next_nth_seed(seed, 22)

    seed = 15963329
    process_ten_pulls([
        '10k XP', '100k XP', '30k XP', '遠古的蛋N203', '30k XP',
        '10k XP', '加速', '10k XP', '遠古的蛋N203', '遠古的蛋N203'
    ])

    seed = 1188293641
    process_ten_pulls([
        '洞悉先機', '30k XP', '貓型電腦', '10k XP', '5k XP',
        '1M XP', '5k XP', '洞悉先機', '30k XP', '遠古的蛋N203'
    ])

    seed = 547441606
    process_ten_pulls([
        '10k XP', '狙擊手', '10k XP', '貓型電腦', '10k XP',
        '貓型電腦', '土豪貓', '貓型電腦', '狙擊手', '遠古的蛋N205'
    ])

    seed = 3735835968
    process_ten_pulls([
        '5k XP', '100k XP', '狙擊手', '遠古的蛋N205', '30k XP',
        '洞悉先機', '貓型電腦', '30k XP', '洞悉先機', '遠古的蛋N205'
    ])

    seed = 924399780
    process_ten_pulls([
        '5k XP', '遠古的蛋N205', '遠古的蛋N205', '5k XP', '貓型電腦',
        '100k XP', '洞悉先機', '100k XP', '土豪貓', '遠古的蛋N203'
    ])

    # seed = 975404801
    # seed = advance_seed(seed)
    # seed = advance_seed(seed)
    # process_ten_pulls(['10k XP', '5k XP', '加速', '貓型電腦', '30k XP', '貓型電腦', '10k XP', '貓型電腦', '10k XP', '遠古的蛋N201'])

    process_histroy_result(histroy_unit_result, unit_seed_mods, results)
    process_histroy_result(histroy_rarity_result, rarity_seed_mods, results)

    histroy_unit_result = {k: v for k, v in sorted(histroy_unit_result.items())}
    histroy_rarity_result = {k: v for k, v in sorted(histroy_rarity_result.items())}
    # print(histroy_result)
    histroy_rarity_result = {k: v for k, v in sorted(histroy_rarity_result.items())
                             if v != '5k XP' and v != '1M XP' and not v.startswith('遠')}

    item_unit_keys = {}
    item_rarity_keys = {}
    interval_width = 10000 / 32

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
            item_rarity_keys[item] = [k // interval_width]
        else:
            item_rarity_keys[item].append(k // interval_width)

    # print two dict by item
    for item in items:
        if item not in item_unit_keys or item not in item_rarity_keys:
            continue
        print(f'{item} -> unit: {item_unit_keys[item]}, rarity: {item_rarity_keys[item]}')
        print()

    x, y = zip(*histroy_unit_result.items())
    x, y = zip(*histroy_unit_result.items())
    plt.plot(x, y)
    plt.xlabel('seed')
    plt.ylabel('unit')
    plt.title('unit result')

    # create second figure
    plt.figure()
    x, y = zip(*histroy_rarity_result.items())
    plt.plot(x, y)
    plt.xlabel('seed')
    plt.ylabel('rarity')
    plt.title('rarity result')

    plt.show()
    # plt.savefig('output.png')

    # exit()

    if skip_first:
        seed = advance_seed(seed)
    rolls = generate_rolls(seed, 10, banner)

    for i, roll in enumerate(rolls[:-1]):
        print(roll, '->', results[-9 + i])

    for _ in range(20 - skip_first):
        seed = advance_seed(seed)

    # for i in range(30):
    #     seed = advance_seed(seed)
    #     print(f'{i=}, {seed=}')

    print(f'next seed = {seed}')


if __name__ == '__main__':
    main()
