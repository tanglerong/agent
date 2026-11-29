# /commerce/product-media 契约验证（2026-11-29）

隔离挂载媒体路由（不触发 lifespan / Qdrant），在 8123 端口实测新 manifest。

命令（项目根，`uv run`）：

```
uv run python -c "import json,urllib.request as u; d=json.load(u.urlopen('http://127.0.0.1:8123/commerce/product-media')); a=d['assets']; p=d['products']; print('version',d.get('version'),'kind',d.get('kind')); print('assets',type(a).__name__,len(a)); print('products',type(p).__name__,len(p)); print('uncovered in body:', 'uncovered' in d); print('atlas-c entries', sum(1 for v in a.values() if 'atlas-c' in v['url'])); print('atlas-c cells', sorted(v['cell'] for v in a.values() if 'atlas-c' in v['url']))"
```

原始输出：

```
version 2026-11-29-v1 kind illustration
assets dict 51
products dict 3700
uncovered in body: False
atlas-c entries 16
atlas-c cells [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
```

按素材 URL 统计 products 分布（直接读 `app/presentation/assets/product-media-v1.json`）：

```
A 图 /products/catalog-atlas-a-v1.png : 2215
B 图 /products/catalog-atlas-b-v1.png : 1209
C 图 /products/catalog-atlas-c-v1.png :  273
专属 /products/wanderlite.png         :    1   (P1003)
专属 /products/drypack.png            :    1   (P1018)
专属 /products/budgetpack.png         :    1   (P1049)
未映射 product                         :    0
合计                                   : 3700
```

说明：先前在 8123 直接起完整实例（复刻 globex 角色环境）会因 Qdrant 本地存储被 8000 实例占用
（`Storage folder ... is already accessed by another instance of Qdrant client`）而启动失败；
故改为只挂载媒体路由的隔离实例做契约验证。写缓存 `lru_cache` 的实际全链路验证需重启 8000。
