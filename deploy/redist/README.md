# PostgreSQL 16 离线安装包

构建 `NovaPOS_Setup_4.11.1.exe` 前，把官方 EDB PostgreSQL 16 Windows 安装包放到本目录，并重命名为：

```text
postgresql-16.x-windows-x64.exe
```

示例来源：

```text
https://www.postgresql.org/download/windows/
```

要求：

- 必须是完整离线安装包，不是 web installer。
- 文件必须存在，否则 `build_setup.bat` 会直接报错退出。
- 安装器会用无人值守参数安装到 `C:\Program Files\PostgreSQL\16`，端口 `5432`。
- 不要把 PostgreSQL 的 data 目录预先打包进安装器；数据目录必须在客户机首次安装时生成。

安装器执行的大致参数：

```text
--mode unattended
--unattendedmodeui minimal
--superpassword "<安装器里输入的 postgres 密码>"
--servicepassword "<同上>"
--serverport 5432
--prefix "C:\Program Files\PostgreSQL\16"
--datadir "C:\Program Files\PostgreSQL\16\data"
--enable-components server,commandlinetools
```
