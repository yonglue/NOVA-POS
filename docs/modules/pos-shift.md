# 交班与钱箱 (Cierre Z)

## 1. 业务含义
> (一个班次从开到关，收银员的操作范围，包含交班时的现金清点)

## 2. 数据模型
> (`CashRegisterSession` 字段：开/关时间、期初/期末现金、系统记录金额、差额)

## 3. API 接口
- `POST /api/pos/shift/open` - 开班
- `POST /api/pos/shift/close` - 交班结算

## 4. 对账逻辑
> (系统金额 vs 实点金额，差额如何记录与处理，是否影响财务凭证)
