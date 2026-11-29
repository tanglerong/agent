# 运行服务复测（2026-11-29）

## 根因证据

重启前，`GET http://127.0.0.1:8000/commerce/product-media` 返回 `version=2026-10-10-v1`。
其中 `P3095=power-bank`，`P1023` 未映射；与截图中的充电宝错配和占位现象一致。

## 重启与复测

使用 `uv run python scripts/dev.py start` 重启本地后端。`uv run python scripts/dev.py status` 返回：

```
commerce: 在线
knowledge: 在线
globex: 在线
```

经前端代理请求 `http://127.0.0.1:5173/commerce/product-media?buyer_id=pao-coder`：

```
version= 2026-11-29-v1 assets= 51 products= 3700
P1023 earbuds /products/catalog-atlas-b-v1.png 13
P1004 headphones /products/catalog-atlas-a-v1.png 4
P1022 earbuds /products/catalog-atlas-b-v1.png 13
P3092 earbuds /products/catalog-atlas-b-v1.png 13
P3093 earbuds /products/catalog-atlas-b-v1.png 13
P3094 earbuds /products/catalog-atlas-b-v1.png 13
P3095 earbuds /products/catalog-atlas-b-v1.png 13
```

新增静态素材 `http://127.0.0.1:5173/products/catalog-atlas-c-v1.png` 返回 HTTP 200，`Content-Type: image/png`。

浏览器加载 `http://127.0.0.1:5173/` 后，网络面板确认 `/commerce/product-media?buyer_id=pao-coder` 返回 HTTP 200；
控制台未见应用错误。当前打开的会话没有商品卡，故本次没有对具体商品卡做像素级视觉复核。
用户原有页面需要刷新，`CatalogMediaProvider` 才会重新拉取 manifest。

## 重启过程说明

Globex 原由 `scripts/dev.py start` launcher 管理。外部终端无法对其投递定向 `CTRL_BREAK_EVENT`；
尝试优雅结束时，Windows 报告目标进程只能强制结束。随后结束 Globex 子进程，由 launcher 收尾停止另外两项服务，
再通过工程启动入口启动全组。重启后 commerce、knowledge、Globex 均健康在线。
