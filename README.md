
# VM 遠端控制 Telegram 機器人

這是一個透過 Telegram 機器人遠端控制多台 VM (虛擬機) 的專案。您可以透過發送指令來檢查特定行程的狀態，並終止它們。

## 功能

- **多主機狀態檢查**: 一次性在所有設定的 VM 上執行 `ps aux` 來檢查 `mysqldump` 或 `mydumper` 行程。
- **遠端行程終止**: 透過互動式選單選擇一台 VM，並發送 `kill -9` 指令來終止指定的 PID。
- **金鑰驗證**: 使用 SSH .pem 金鑰進行安全連線。
- **Sudo 支援**: 所有遠端指令都透過 `sudo` 執行。
- **Docker 支援**: 透過 Docker 和 Docker Compose 進行簡單的部署和管理。

## 前置準備

在開始之前，請確保您已經安裝了：

- [Docker](https://docs.docker.com/get-docker/)
- [Docker Compose](https://docs.docker.com/compose/install/)

## 設定教學

請依照以下步驟設定您的環境。

### 1. 準備設定檔和金鑰

- **SSH 金鑰**: 將您的 `.pem` SSH 金鑰檔案複製到這個專案的根目錄，並將其命名為 `your_key.pem`。如果您想使用不同的名稱，請務必在 `config.ini` 中更新 `key_filename` 的路徑。
- **設定檔**: 複製 `config.ini.example` (如果有的話，如果沒有就自己建立一個) 並將其命名為 `config.ini`。

### 2. 編輯 `config.ini`

用您自己的資訊填寫 `config.ini` 檔案：

```ini
[telegram]
token = YOUR_TELEGRAM_BOT_TOKEN

[vm1]
hostname = 192.168.1.11
username = your_user
key_filename = /app/your_key.pem

[vm2]
hostname = 192.168.1.12
username = your_user
key_filename = /app/your_key.pem

[vm3]
# ...
```

- `token`: 填入您從 Telegram **@BotFather** 取得的 Bot Token。
- `hostname`: 您的 VM 的 IP 位址或主機名稱。
- `username`: 用於 SSH 登入的使用者名稱。
- `key_filename`: **請保持 `/app/your_key.pem` 不變**。這是金鑰檔案在 Docker 容器中的路徑。

### 3. 設定遠端主機的 Sudo 權限

為了讓機器人可以無密碼執行 `sudo` 指令，您必須在**每一台**遠端的 VM 上設定 `sudoers`。

登入您的 VM，並執行 `sudo visudo`，在檔案的最後加上這一行 (請將 `your_user` 換成您在 `config.ini` 中設定的 `username`):

```
your_user ALL=(ALL) NOPASSWD: ALL
```

**警告**: 編輯 `sudoers` 檔案有風險，請謹慎操作。

## 執行機器人

完成以上設定後，在專案的根目錄執行以下指令：

```bash
docker-compose up --build -d
```

這個指令會建立 Docker 映像並在背景啟動容器。

## 如何使用

- **查看日誌**: `docker-compose logs -f`
- **停止機器人**: `docker-compose down`

### 機器人指令

- `/start` - 檢查機器人是否正在執行。
- `/status` - 逐一檢查所有 VM 的 SSH 連線狀態。
- `/check` - 檢查所有 VM 上的 `mysqldump` 和 `mydumper` 行程。
- `/test_ps` - 顯示所有 VM 上的所有執行序。
- `/kill` - 顯示一個 VM 選單，讓您選擇要終止行程的主機，然後根據提示輸入任何有效的 PID。
