# -*- coding: utf-8 -*-
"""校验重建后的 product-media manifest：品牌期望映射、asset 合法性与前端校验兼容性。"""
import json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(r'd:\agent\globex-agent')
sys.path.insert(0, str(ROOT))
from scripts.build_product_media import FAMILIES, EXTRA, EXPANDED, ATLAS_C  # noqa: E402
from scripts.catalog_multilingual_data import FAMILY_SPECS  # noqa: E402
from scripts.generate_catalog_fixture import _EXPANDED_FAMILIES  # noqa: E402

CAT = ROOT / 'runtime/local/catalog-full.jsonl'
MAN = ROOT / 'app/presentation/assets/product-media-v1.json'

recs = [json.loads(l) for l in CAT.read_text(encoding='utf-8').splitlines() if l.strip()]
man = json.loads(MAN.read_text(encoding='utf-8'))
prod, assets = man['products'], man['assets']

fail = []

# 0) 表顺序一致性
assert len(FAMILIES) == len(FAMILY_SPECS) == 25, (len(FAMILIES), len(FAMILY_SPECS))
assert len(EXPANDED) == len(_EXPANDED_FAMILIES) == 32, (len(EXPANDED), len(_EXPANDED_FAMILIES))
print('表长度一致：FAMILIES=25(与 FAMILY_SPECS 同长), EXPANDED=32(与 _EXPANDED_FAMILIES 同长)')

# 1) asset url 需匹配前端正则
url_re = re.compile(r'^/products/[a-zA-Z0-9_-]+\.png$')
for name, a in assets.items():
    if not url_re.match(a['url']):
        fail.append(f'asset url 非法: {name} {a["url"]}')
    if 'cell' in a:
        if not (0 <= a['cell'] < 16 and a['columns'] == 4 and a['rows'] == 4):
            fail.append(f'asset cell 非法: {name} {a}')

# 2) 逐件期望映射
bad = 0
for r in recs:
    pid, brand, fam = r['product_id'], r.get('brand'), r.get('evaluation_family')
    key = prod.get(pid)
    if key is None:
        fail.append(f'未覆盖: {pid} {r["title"][:30]}'); bad += 1; continue
    if key not in assets:
        fail.append(f'key 无资产: {pid} -> {key}'); bad += 1; continue
    if brand == 'Lingua':
        if key != FAMILIES[fam]:
            fail.append(f'Lingua 错: {pid} fam={fam} got={key} want={FAMILIES[fam]}'); bad += 1
    elif brand == 'Roamix':
        if key != EXPANDED[fam]:
            fail.append(f'Roamix 错: {pid} fam={fam} got={key} want={EXPANDED[fam]}'); bad += 1

# 3) 图集 C 16 格都被使用
used_c = {prod[p] for p in prod}
unused_c = [k for k in ATLAS_C if k not in used_c]
print('图集C 未被使用格:', unused_c)

# 4) 抽查：按品牌取样标题 -> key
def show(pids):
    idx = {r['product_id']: r for r in recs}
    for p in pids:
        r = idx[p]
        print(f'   {p} [{r.get("brand")}] {r["title"][:38]:40s} -> {prod[p]}')

print('\n抽查 Lingua:')
show(['P10000', 'P10001', 'P10028'])
print('抽查 Roamix（关键修正项）:')
rm = {r.get('evaluation_family'): r['product_id'] for r in recs if r.get('brand') == 'Roamix'}
show([rm[f] for f in (1, 2, 11, 16, 19, 21, 26)])
print('抽查 Atlas / 单件:')
atlas = [r['product_id'] for r in recs if str(r.get('brand','')).startswith('Atlas-')]
show(atlas[:1] + [r['product_id'] for r in recs if r.get('brand') in ('TerraCotta', 'SteamFree', 'MiniUmbrella', 'Wanderlite')])

print('\n覆盖率:', len(prod), '/', len(recs))
print('断言失败数:', len(fail), '逐件错误:', bad)
for m in fail[:30]:
    print('  !', m)
print('结论:', 'PASS' if not fail else 'FAIL')
