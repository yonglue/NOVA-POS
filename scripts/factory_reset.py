"""出厂重置：清空所有业务数据，清空管理员，并删除所有备份和上传文件。"""
import os
import sys
import shutil
from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from app.database import engine
from app.services.backup import BACKUP_DIR

TABLES_TO_CLEAR = [
    "order_items",
    "orders",
    "held_orders",
    "clientpaymentrecord",
    "inventorytransaction",
    "purchase_orders",
    "supplierpaymentrecord",
    "quotationrecord",
    "expenses",
    "auditlog",
    "cashregistersession",
    "products",
    "client",
    "suppliers",
    "adminuser",
]

def factory_reset():
    print("🚨 即将执行【出厂重置】：清空所有业务数据、账号和物理文件！")
    confirm = input("确认执行请输入大写 'RESET': ")
    if confirm != "RESET":
        print("❌ 已取消。")
        return

    dialect = engine.dialect.name

    # 🌟 核心修复：在清空之前，强制踢掉所有活动的数据库连接
    engine.dispose()
    if dialect == "postgresql":
        with engine.connect() as conn:
            try:
                conn.execute(text("""
                    SELECT pg_terminate_backend(pid)
                    FROM pg_stat_activity
                    WHERE datname = current_database()
                      AND pid <> pg_backend_pid();
                """))
                conn.commit()
            except Exception as e:
                print(f"⚠️ 踢出旧连接时出错: {e}")

    with Session(engine) as session:
        if dialect == "postgresql":
            quoted_tables = ", ".join([f'"{t}"' for t in TABLES_TO_CLEAR])
            try:
                session.execute(text(f"TRUNCATE TABLE {quoted_tables} RESTART IDENTITY CASCADE;"))
                print("✅ PG 数据库表已清空。")
            except Exception as e:
                print(f"❌ PG 清空失败：{e}")
                session.rollback()
                return
        else:
            for table in TABLES_TO_CLEAR:
                try:
                    session.execute(text(f"DELETE FROM {table};"))
                except Exception:
                    pass
            print("✅ 数据库表已清空。")
        session.commit()

    # 清理 backups 文件夹
    if os.path.exists(BACKUP_DIR):
        for f in os.listdir(BACKUP_DIR):
            file_path = os.path.join(BACKUP_DIR, f)
            try:
                if os.path.isfile(file_path):
                    os.remove(file_path)
            except Exception:
                pass
        print("✅ 所有本地备份文件已删除。")

    # 清理 uploads 文件夹
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
    if os.path.exists(UPLOADS_DIR):
        for f in os.listdir(UPLOADS_DIR):
            file_path = os.path.join(UPLOADS_DIR, f)
            try:
                if os.path.isfile(file_path):
                    os.remove(file_path)
            except Exception:
                pass
        print("✅ 所有上传附件已删除。")

    print("\n🎉 出厂重置彻底完成！系统已恢复为纯净的 0 数据状态。")
    print("💡 请刷新前端页面，进入首次 Setup 界面。")

if __name__ == "__main__":
    factory_reset()
