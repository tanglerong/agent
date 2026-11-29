"""构建独立展示媒体注册表；不修改冻结商品集、价格或工具结果。

映射分三层，互不干扰：
1. 多语言目录（品牌 Lingua）按 25 类顺序取图；
2. 合成目录（品牌 Roamix）按 32 类顺序取图；
3. 其余目录（Atlas 系列、单件品牌）按标题关键词兜底。
"""
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 运行时真实目录优先；仓库内的历史冻结目录作为回退。
CATALOG_CANDIDATES = (ROOT / 'runtime/local/catalog-full.jsonl', ROOT / 'data/catalog-v3.jsonl')

# 多语言目录 25 类，顺序与 scripts/catalog_multilingual_data.FAMILY_SPECS 一致。
FAMILIES = 'backpack packing-cubes neck-pillow charger headphones power-bank usb-hub bottle lantern sleeping-bag curtain storage-box mug glass-container kettle food-bags desk-lamp laptop-stand notebook pet-carrier pet-fountain baby-towel toiletry-bottles hair-dryer camping-stool'.split()
EXTRA = 'suitcase travel-set trekking-poles eye-mask earbuds passport-pouch luggage-scale'.split()
# 合成目录 32 类，顺序与 scripts/generate_catalog_fixture._EXPANDED_FAMILIES 一致。
EXPANDED = (
    'backpack neck-pillow suitcase packing-cubes charger earbuds usb-hub power-bank curtain mug '
    'storage-box drying-rack lantern trekking-poles sleeping-bag bottle shaver toiletry-bottles hair-dryer '
    'face-towel glass-container cutlery kettle food-bags desk-lamp laptop-stand mouse file-folder '
    'pet-carrier pet-fountain baby-towel pet-brush'
).split()
# 第三张图集新增的 16 格素材，供关键词兜底使用。
ATLAS_C = 'drying-rack shaver face-towel cutlery mouse file-folder pet-brush desk-organizer toiletry-set bento waist-bag tea-set steamer umbrella slippers cable'.split()
# 仅在构建时为已知样例目录分配概念图；运行时按注册表中的精确 ID 读取。
# 顺序即优先级：专有词在前，通用词在后，避免“珠玉在前”被泛化规则抢占。
RULES = [
    ('travel-set', ('旅行三件套',)), ('suitcase', ('登机箱', '行李箱', '旅行箱', '捆扎带')),
    ('packing-cubes', ('收纳袋', '收纳套', '收纳包', '收纳立方', '收纳方块', '压缩收纳', '鞋袋')),
    ('neck-pillow', ('颈枕',)), ('headphones', ('头戴', '主动降噪蓝牙耳机')),
    ('earbuds', ('蓝牙耳机', '蓝牙耳塞', '耳塞')), ('charger', ('充电器', '转换插头')),
    ('waist-bag', ('腰包',)), ('file-folder', ('文件收纳夹',)), ('mouse', ('无线鼠标',)),
    ('power-bank', ('移动电源',)), ('usb-hub', ('扩展坞', '读卡器',)), ('cable', ('数据线',)),
    ('lantern', ('露营灯', '营地灯', '手电')), ('eye-mask', ('眼罩',)),
    ('passport-pouch', ('证件包',)), ('luggage-scale', ('行李秤', '行李称')),
    ('trekking-poles', ('登山杖', '登山绳')), ('pet-carrier', ('宠物出行包', '宠物背包', '宠物航空包')),
    ('pet-fountain', ('宠物饮水',)), ('pet-brush', ('梳毛',)),
    ('backpack', ('双肩包', '背包')), ('bottle', ('保温杯', '保温瓶', '水壶')),
    ('sleeping-bag', ('睡袋', '防潮垫', '外套')), ('curtain', ('遮光窗帘', '抱枕')),
    ('storage-box', ('收纳盒',)), ('mug', ('陶瓷杯', '马克杯', '咖啡杯', '香薰', '隔热垫')),
    ('glass-container', ('玻璃饭盒', '玻璃保鲜盒')),
    ('bento', ('便携餐盒',)), ('tea-set', ('茶具', '炊具')), ('cutlery', ('便携餐具', '餐具')),
    ('kettle', ('手冲壶',)), ('food-bags', ('保鲜袋',)),
    ('desk-lamp', ('台灯',)), ('laptop-stand', ('笔记本支架', '三脚架')),
    ('desk-organizer', ('桌面收纳', '收纳架')), ('notebook', ('笔记本', '记事本')),
    ('baby-towel', ('婴儿浴巾', '毛巾')), ('face-towel', ('洁面巾',)),
    ('toiletry-bottles', ('分装瓶',)), ('toiletry-set', ('洗护套装',)),
    ('steamer', ('挂烫机',)), ('umbrella', ('晴雨伞',)), ('slippers', ('拖鞋',)),
    ('hair-dryer', ('吹风机', '挂颈风扇')), ('camping-stool', ('折叠凳', '露营凳')),
]


def _catalog_path() -> Path:
    for candidate in CATALOG_CANDIDATES:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f'找不到目录文件：{[str(p) for p in CATALOG_CANDIDATES]}')


def _assets() -> dict:
    assets = {}
    for index, name in enumerate(FAMILIES + EXTRA):
        atlas = 'a' if index < 16 else 'b'
        assets[name] = {'url': f'/products/catalog-atlas-{atlas}-v1.png', 'cell': index % 16, 'columns': 4, 'rows': 4}
    for cell, name in enumerate(ATLAS_C):
        assets[name] = {'url': '/products/catalog-atlas-c-v1.png', 'cell': cell, 'columns': 4, 'rows': 4}
    return assets


def _key_for(record: dict) -> str | None:
    brand = record.get('brand')
    family = record.get('evaluation_family')
    if brand == 'Lingua' and type(family) is int and 0 <= family < len(FAMILIES):
        return FAMILIES[family]
    if brand == 'Roamix' and type(family) is int and 0 <= family < len(EXPANDED):
        return EXPANDED[family]
    title = record['title']
    return next((key for key, words in RULES if any(word in title for word in words)), None)


def build():
    records = [json.loads(line) for line in _catalog_path().read_text(encoding='utf-8').splitlines() if line.strip()]
    assets = _assets()
    products, skus, missing = {}, {}, []
    for record in records:
        key = _key_for(record)
        # 保留已有三张专属概念图；新增图库不覆盖它们。
        original = {'P1003': 'wanderlite.png', 'P1018': 'drypack.png', 'P1049': 'budgetpack.png'}.get(record['product_id'])
        if original:
            key = record['product_id']
            assets[key] = {'url': '/products/' + original}
        if key:
            products[record['product_id']] = key
            skus.update({sku['sku_id']: record['product_id'] for sku in record['skus']})
        else:
            missing.append(record['product_id'])
    manifest = {'version': '2026-11-29-v1', 'kind': 'illustration', 'assets': assets, 'products': products, 'skus': skus}
    (ROOT / 'app/presentation/assets/product-media-v1.json').write_text(json.dumps(manifest, ensure_ascii=False, separators=(',', ':'))+'\n')
    by_brand = Counter(record.get('brand') for record in records if record['product_id'] in products)
    return {
        'catalog': str(_catalog_path().relative_to(ROOT)),
        'catalog_total': len(records), 'covered': len(products), 'uncovered': len(missing),
        'missing_product_ids': missing, 'assets': len(assets),
        'covered_by_brand': dict(by_brand), 'families': dict(Counter(products.values())),
    }


if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
