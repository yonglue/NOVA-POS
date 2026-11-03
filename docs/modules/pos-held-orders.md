# 挂单管理 (Presupuestos / Pedidos Pendientes)

## 1. 使用场景
> (客户临时离开、等货、分单结账等需要暂存当前购物车的场景)

## 2. 数据模型
> (`HeldOrder` 字段、与主 `Order` 的关系、挂单有效期限)

## 3. API 接口
- `POST /api/pos/hold` - 挂起当前订单
- `GET /api/pos/hold` - 获取挂单列表
- `DELETE /api/pos/hold/{id}` - 取消挂单
- `POST /api/pos/hold/{id}/resume` - 恢复挂单

## 4. 恢复与并发策略
> (挂单取回时的冲突处理、过期清理机制)
