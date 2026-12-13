"""工资（Nómina）装配入口。

分域（各自独立子路由，主模块只做 include）：
- 预支 → payroll_advances.py
- 档案/参数/概念 → payroll_master_data.py
- 期间/明细/审批/成本 → payroll_periods.py
- 付款/逆转 → payroll_payments.py
- 福利 → payroll_benefits.py
- 离职结算 → payroll_settlements.py
- 汇总 CSV / 银行 TXT / 导出留痕 → payroll_exports.py
- 工资条与周期 PDF → payroll_payslips.py

财务闭环口径：
- 审批 = 权责发生制确认工资成本（工资 + 雇主成本），只进 Finanzas，不碰现金箱；
- 付款 = 结算应付工资，现金付款进入 Caja 班次，银行付款进入银行渠道；
- 不再生成 Expense，避免和工资成本重复计入。
"""
from fastapi import APIRouter

from app.routers.payroll_advances import router as payroll_advances_router
from app.routers.payroll_benefits import router as payroll_benefits_router
from app.routers.payroll_exports import router as payroll_exports_router
from app.routers.payroll_master_data import router as payroll_master_data_router
from app.routers.payroll_payments import router as payroll_payments_router
from app.routers.payroll_payslips import router as payroll_payslips_router
from app.routers.payroll_periods import router as payroll_periods_router
from app.routers.payroll_settlements import router as payroll_settlements_router


router = APIRouter(tags=["工资 Nómina"])
router.include_router(payroll_advances_router)
router.include_router(payroll_master_data_router)
router.include_router(payroll_periods_router)
router.include_router(payroll_payments_router)
router.include_router(payroll_exports_router)
router.include_router(payroll_benefits_router)
router.include_router(payroll_settlements_router)
router.include_router(payroll_payslips_router)
