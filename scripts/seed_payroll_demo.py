#!/usr/bin/env python3
"""初始化委内瑞拉工资 P0 参考参数、概念和 DEMO 员工。

默认只写 DRAFT 参数，不会让工资计算直接引用未经会计确认的费率。
要跑工资 demo 时显式加 --activate；这会把这些“参考值”置为 ACTIVE。

用法：
  .venv/bin/python scripts/seed_payroll_demo.py --activate
  .venv/bin/python scripts/seed_payroll_demo.py --activate --count 10
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlmodel import Session  # noqa: E402

from app.database import engine  # noqa: E402
from app.services.payroll_seed import (  # noqa: E402
    seed_demo_employees,
    seed_reference_concepts,
    seed_reference_parameters,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed payroll VE P0 reference data")
    parser.add_argument("--activate", action="store_true", help="把参考参数置为 ACTIVE（仅 demo/已确认时使用）")
    parser.add_argument("--count", type=int, default=10, choices=range(1, 11), metavar="1-10", help="DEMO 员工数量")
    parser.add_argument("--skip-employees", action="store_true", help="只建参数和概念，不建 DEMO 员工")
    args = parser.parse_args()

    with Session(engine) as session:
        params = seed_reference_parameters(session, activate=args.activate)
        concepts = seed_reference_concepts(session)
        employees = 0
        if not args.skip_employees:
            employees = seed_demo_employees(session, count=args.count)

    print(f"参数新增 {params} 条（activate={args.activate}）")
    print(f"概念新增 {concepts} 条")
    if not args.skip_employees:
        print(f"DEMO 员工新增 {employees} 人")
    print("注意：参数是参考值，不是法律意见；上线前必须由本地会计确认并审批。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
