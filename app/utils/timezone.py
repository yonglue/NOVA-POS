"""时区工具。

所有业务日期/时间字段必须从这里 import，不要在各自模块重复定义。
详见 docs/architecture/timezone-policy.md。
"""
from datetime import timezone, timedelta

# 委内瑞拉时区（UTC-4，无夏令时）
VENEZUELA_TZ = timezone(timedelta(hours=-4))
