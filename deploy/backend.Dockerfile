FROM python:3.12-slim

WORKDIR /app

# 安装系统依赖（pg_dump 用于数据库备份，curl 用于健康检查）
RUN apt-get update && apt-get install -y \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制项目代码
COPY . .

# 暴露端口
EXPOSE 8000

# 启动命令（启动时会由 app/main.py 自动执行 alembic 迁移）
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
