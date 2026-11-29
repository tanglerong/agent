"""把完整只读商品目录写入本地统一交易库，使全部 SPU/SKU 都成为可售商品。

背景：本地交易中心的可售商品来自交易库 merchant_products 表；仓库自带的演示
目录只写入 12 SPU / 13 SKU（见 bootstrap_local._seed_demo）。要让商品目录里
任意商品都能真实走通下单链路，需要按同样的记录结构把整份目录写入交易库。

安全边界：
- 仅面向本地独立开发环境（runtime/local），写入前自动用 SQLite backup API 备份；
- 售价、币种、库存取自目录每个 SKU 的原值，不臆造经营事实；
- 买家报价按 (sourceId, sourceSkuId) 唯一匹配，因此写入前会清空同一工作空间
  已有的可售商品，避免与演示商品产生 AMBIGUOUS_OFFER 冲突。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

TENANT_ID = "workspace-main"
SHOP_ID = "demo-amazon"
SHOP_NAME = "Amazon 本地演示店铺"
CATALOG_NOTICE = "共享商品目录；售价与库存为目录原值，仅用于本地演示，不对应真实平台经营记录。"


def _read_environment(runtime_dir: Path) -> dict:
    path = runtime_dir / "config.json"
    value = json.loads(path.read_text(encoding="utf-8"))
    environment = value.get("environment")
    if not isinstance(environment, dict):
        raise RuntimeError(f"本地配置缺少 environment：{path}")
    return environment


def _load_catalog(path: Path) -> list[dict]:
    if not path.is_file():
        raise RuntimeError(f"商品目录不存在：{path}")
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not records:
        raise RuntimeError(f"商品目录为空：{path}")
    return records


def _provenance(record: dict) -> str:
    raw = str(record.get("data_provenance", "")).lower()
    if "synthetic" in raw or str(record.get("external_product_id", "")).startswith("demo-"):
        return "SYNTHETIC"
    return "UNVERIFIED"


def _backup(db_path: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(db_path))
    try:
        target = sqlite3.connect(str(dest))
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def seed(db_path: Path, catalog_path: Path) -> dict:
    from commerce.persistence.database import CoreDatabase

    records = _load_catalog(catalog_path)
    database = CoreDatabase(str(db_path))
    with database.transaction(TENANT_ID, "seed-full-catalog") as repo:
        # 去掉演示/旧的可售商品，保证 (sourceId, sourceSkuId) 在报价索引里唯一。
        repo.conn.execute("DELETE FROM merchant_product_attributes WHERE tenant_id=?", (TENANT_ID,))
        removed = repo.conn.execute("DELETE FROM merchant_products WHERE tenant_id=?", (TENANT_ID,)).rowcount
        if not repo.get("shops", SHOP_ID, required=False):
            repo.save("shops", {
                "id": SHOP_ID, "name": SHOP_NAME, "platform": "Amazon", "site": "US",
                "externalId": "local-demo-amazon", "authorization": "本地已连接",
                "dataSource": "LOCAL_TEACHING", "sourceProvenance": "SYNTHETIC", "currency": "CNY",
            })
        spu = sku_total = 0
        for record in records:
            product_id = str(record.get("product_id") or "").strip()
            if not product_id:
                continue
            provenance = _provenance(record)
            for sku in record.get("skus", []):
                sku_id = str(sku.get("sku_id") or "").strip()
                if not sku_id:
                    continue
                repo.save("products", {
                    "id": sku_id, "name": record.get("title", ""), "sku": sku_id,
                    "sourceId": product_id, "sourceSkuId": sku_id, "spec": sku.get("spec", ""),
                    "salePrice": str(sku.get("price_major")), "saleCurrency": sku.get("currency"),
                    "stock": int(sku.get("stock", 0)), "reserved": 0, "quarantined": 0,
                    "salesShopIds": [SHOP_ID], "dataSource": "LOCAL_TEACHING",
                    "sourceProvenance": provenance, "sourceNotice": CATALOG_NOTICE,
                })
                sku_total += 1
            spu += 1
    return {"removed": removed, "spu": spu, "sku": sku_total, "catalog": str(catalog_path), "db": str(db_path)}


def main(argv: list[str] | None = None) -> int:
    project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-dir", type=Path, default=project / "runtime/local")
    parser.add_argument("--db", type=Path, help="覆盖交易库路径（默认取本地配置 COMMERCE_DB_PATH）")
    parser.add_argument("--catalog", type=Path, help="覆盖目录路径（默认取本地配置 COMMERCE_CATALOG_PATH）")
    args = parser.parse_args(argv)

    runtime_dir = args.runtime_dir.expanduser().resolve()
    environment = _read_environment(runtime_dir)
    db_path = (args.db or Path(environment["COMMERCE_DB_PATH"])).expanduser().resolve()
    catalog_path = (args.catalog or Path(environment.get("COMMERCE_CATALOG_PATH") or environment["GLOBEX_CATALOG_PATH"])).expanduser().resolve()

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db_path.with_name(f"{db_path.name}.bak-{stamp}")
    _backup(db_path, backup)
    result = seed(db_path, catalog_path)
    result["backup"] = str(backup)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
