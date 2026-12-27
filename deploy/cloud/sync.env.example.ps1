# 门店同步配置模板。复制为 sync.env.ps1，放在 C:\NovaPOS-CloudSync\ 并与 sync_push.ps1 同目录。
# 不要放到 C:\NovaPOS\deploy 下：升级安装器会删除该目录。权限只给运行账号。
# 不要提交真实密码到 Git。

# PostgreSQL 客户端
$PgDump = "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe"
$Psql   = "C:\Program Files\PostgreSQL\16\bin\psql.exe"
$DbHost = "127.0.0.1"
$DbPort = 5432
$DbName = "tos_erp"
$DbUser = "tos_erp"
$DbPassword = "CHANGE_ME"

# 云端接收机
$RemoteHost = "203.0.113.10"
$RemoteUser = "tos-sync"
$RemoteDir  = "/srv/tos-sync/incoming"
$Scp        = "C:\Windows\System32\OpenSSH\scp.exe"
$SshKey     = "C:\NovaPOS-CloudSync\sync_id_ed25519"
$SshPort    = 22

# 商品图片：推荐装 rclone，配置一个 SFTP remote，例如 nova-sync:/srv/tos-sync/uploads
# 留空则只同步数据库，不同步图片。
$Rclone       = "C:\Program Files\rclone\rclone.exe"
$RcloneRemote = ""
$UploadsDir   = "C:\NovaPOS\uploads"

$LogPath = "C:\NovaPOS\logs\sync_push.log"

# 手机回款同步（mobile_sync.ps1）
$CloudBaseUrl    = "https://pos.example.com"
$LocalBaseUrl    = "http://127.0.0.1:8000"
$MobileSyncToken = "CHANGE_ME_TO_A_LONG_RANDOM_TOKEN"
