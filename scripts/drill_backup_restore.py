import os
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pathlib import Path
from sqlmodel import Session, select, create_engine, text
from app.models import Client
from app.services.backup import perform_backup, BACKUP_DIR

def main():
    if not os.getenv("TK_DATABASE_URL", "").startswith("postgresql"):
        print("❌ 必须在 PostgreSQL 环境下运行此演练")
        sys.exit(1)
        
    db_url = os.environ["TK_DATABASE_URL"]
    print(f"🚀 开始灾备演练，目标数据库: {db_url}")

    # 1. 灌入测试数据
    print("👉 [1/5] 插入测试标记数据...")
    engine = create_engine(db_url)
    with Session(engine) as s:
        # 删掉可能残留的标记数据
        s.exec(text("DELETE FROM client WHERE name = 'DRILL_TEST_CLIENT'"))
        s.commit()
        test_client = Client(name="DRILL_TEST_CLIENT", debt=999.99)
        s.add(test_client)
        s.commit()
    
    # 2. 执行备份
    print("👉 [2/5] 执行 pg_dump 备份...")
    if not perform_backup():
        print("❌ 备份失败")
        sys.exit(1)
        
    # 找到最新的备份文件
    backups = sorted(Path(BACKUP_DIR).glob("backup_*.sql"), key=os.path.getmtime, reverse=True)
    if not backups:
        print("❌ 找不到备份文件")
        sys.exit(1)
    latest_backup = backups[0]
    print(f"   备份文件: {latest_backup.name}")

    # 3. 模拟灾难：删表
    print("👉 [3/5] 模拟灾难：DROP SCHEMA public CASCADE...")
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE;"))
        conn.execute(text("CREATE SCHEMA public;"))
        
    # 验证表真的没了
    try:
        with Session(engine) as s:
            s.exec(select(Client)).first()
        print("❌ 灾难模拟失败，表居然还在！")
        sys.exit(1)
    except Exception:
        print("   表和结构已全部销毁，系统瘫痪。")

    # 4. 恢复数据
    print("👉 [4/5] 从 .sql 恢复数据库 (psql)...")
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    
    psql_bin = "psql"
    for path in ["/opt/homebrew/opt/postgresql@18/bin/psql", "/usr/bin/psql"]:
        if os.path.exists(path):
            psql_bin = path
            break

    cmd = [
        psql_bin, "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
        "-U", engine.url.username, "-d", engine.url.database, "-f", str(latest_backup)
    ]
    
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"❌ 恢复失败:\n{result.stderr}")
        sys.exit(1)
    
    # 5. 校验数据
    print("👉 [5/5] 恢复完成，校验测试标记数据...")
    with Session(engine) as s:
        restored = s.exec(select(Client).where(Client.name == "DRILL_TEST_CLIENT")).first()
        if not restored:
            print("❌ 恢复失败：找不到标记数据")
            sys.exit(1)
        if float(restored.debt) != 999.99:
            print(f"❌ 数据损坏，欠款金额不对: {restored.debt}")
            sys.exit(1)
            
    print("✅ 灾备演练大获成功！数据完美恢复。")

if __name__ == "__main__":
    main()
