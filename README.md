# FocusPi

樹莓派 AI 專注力蕃茄鐘系統。結合實體硬體互動、即時影像辨識（滑手機、打瞌睡、離席偵測）與數據追蹤推播，打造可獨立運作於書桌的防分心專注裝置。

目前是以 **Python 3** 為核心建立的三人協作架構，分為**硬體與狀態機（組員 A）**、**AI 視覺辨識（組員 B）**、資料庫與推播儀表板（組員 C／軟體組）三大獨立模組。組員可在各自的樹莓派與功能目錄中平行開發，最後透過 GitHub 整合至主樹莓派。

## 快速開始

以下步驟直接在樹莓派的 **終端機（Terminal）** 或 **VS Code Remote - SSH 整合式終端機** 操作，請依序執行。每位組員都需要在自己的樹莓派完成首次設定；同一份本機專案切換 branch 時，通常不必重新建立虛擬環境。

### 1. 取得專案並確認環境

先將團隊專案 clone 到樹莓派中，並進入含有 `requirements.txt` 的專案根目錄：

```
git clone <團隊的_GitHub_Repo_網址>
cd focus-pi
```

建議使用 **Raspberry Pi OS (64-bit)** 與 **Python 3.11+**。確認終端機位於專案根目錄後，逐行貼上以下指令確認環境版本：

```
python3 --version
git --version
```

兩行都應顯示版本號。若樹莓派尚未安裝虛擬環境工具，請先執行 `sudo apt update && sudo apt install -y python3-venv`。

### 2. 建立虛擬環境並安裝專案套件

為避免破壞樹莓派系統內建的 Python 套件，所有組員請統一在專案根目錄建立名為 `.venv` 的虛擬環境（若硬體組需存取系統層級 GPIO／相機套件，可加上 `--system-site-packages`）：

```
python3 -m venv .venv --system-site-packages
source .venv/bin/activate
```

啟動成功後，終端機提示字元最前方會出現 `(.venv)`。接著安裝團隊共用的基礎套件：

```
pip install -r requirements.txt
```

等待指令成功結束後再進行下一步。若各模組有專屬重型套件（例如 AI 組的 OpenCV/MediaPipe 或軟體組的 Flask/LINE SDK），可依需求更新 `requirements.txt`。安裝需要網路；若出現錯誤，先處理錯誤再執行程式。

### 3. 建立本機環境設定

在專案根目錄操作，複製環境變數範本：

```
cp .env.example .env
```

若已有 `.env`，直接編輯既有檔案，保留已填好的本機設定。目前開發初期可先將未使用的欄位保持空白；後續串接服務時，再編輯根目錄的 `.env`：

- `LINE_CHANNEL_ACCESS_TOKEN`：LINE Bot 推播權杖（軟體組使用）。
- `LINE_CHANNEL_SECRET`：LINE Bot 驗證密鑰（軟體組使用）。
- `LINE_USER_ID`：接收每日專注日報的使用者 ID。
- `LINE_FRIEND_ID`：分心超過 3 次時「監督告狀模式」的推播對象 ID。
- `DB_PATH`：SQLite 資料庫檔案路徑（預設為 `data/focus_pi.db`）。

此檔案與 `main.py` 同一層，不提交 Git。新增任何環境變數時，請同步更新 `.env.example`。

**所有 LINE Bot 金鑰與個人 ID 皆屬機密資訊，嚴禁寫死在程式碼中或提交至 GitHub。** 修改 `.env` 後，需停止並重新啟動對應程式。

### 4. 啟動測試程式

三人各自獨立開發時，可直接執行自己模組的獨立測試入口：

```
# 軟體組（組員 C）：啟動本地 Web 儀表板（預設埠號 5000）
python3 software/dashboard.py

# AI 視覺組（組員 B）：單獨測試鏡頭與辨識狀態輸出
python3 vision/detector.py

# 硬體與核心組（組員 A）：啟動主程式（整合測試或鍵盤模擬模式）
python3 main.py
```

軟體組啟動儀表板後，可於同網域電腦或樹莓派瀏覽器開啟 `http://<樹莓派IP>:5000` 查看圖表。停止程式請按 `Ctrl+C`。

### 日常開發與切換 branch

**虛擬環境是以本機專案資料夾為單位，不是每個 branch 各建一次。** 同一個資料夾切換分支時，`.venv/`、`.env` 與本機測試用的 `.db` 檔案都會保留；它們已被 Git 忽略，不會隨分支切換而被覆蓋。

| 情境 | 需要執行的指令或操作 |
| --- | --- |
| 每位組員首次取得專案 | 完成上方步驟 1～4。 |
| 同一台樹莓派，隔天繼續開發 | 執行 `source .venv/bin/activate` 後啟動對應程式。 |
| 切換 branch，套件清單沒有變更 | 直接執行程式，不必重裝套件。 |
| 切換 branch、pull 或 merge 後，`requirements.txt` 有變更 | 啟動 `.venv` 後執行 `pip install -r requirements.txt`。 |
| 換樹莓派、重新 clone 專案 | 在新的專案資料夾重新建立 `.venv`、安裝套件並建立 `.env`。 |
| `.env.example` 新增變數 | 將新欄位補進本機 `.env`，填入值後重啟程式。 |

切換分支前先按 `Ctrl+C` 停止執行中的程式，並妥善提交或暫存目前修改。例如切換到軟體組開發分支：

```
git switch feat/software
```

若要從目前分支新建功能分支，使用 `git switch -c feat/software`。

需要為自己的模組新增 Python 套件時，請在啟動 `(.venv)` 的狀態下安裝並更新清單：

```
pip install 套件名稱
pip freeze > requirements.txt
```

將更新後的 `requirements.txt` 一起提交，其他組員拉取更新後再執行 `pip install -r requirements.txt`。

### 獨立驗證與整合前檢查

提交 PR（Pull Request）回 `main` 分支前，請在專案根目錄確認自己的模組能以「假資料（Mock）」獨立通過測試，不依賴其他組員尚未完成的硬體或鏡頭：

| 指令 | 用途 |
| --- | --- |
| `python3 software/mock_seed.py` | 軟體組：寫入測試用假專注紀錄至 SQLite，驗證儀表板圖表與 LINE 推播。 |
| `python3 vision/detector.py --debug` | 視覺組：於終端機即時印出判定狀態與 FPS，確認未造成 CPU 過載。 |
| `python3 main.py --mock` | 核心組：以鍵盤按鍵模擬 AI 分心訊號，驗證螢幕、燈號與蜂鳴器反應。 |

## 專案架構

### 整體目錄樹

以下為專案根目錄骨架；`.venv/` 與 `data/` 內的 `.db` 檔為本機執行產生，不提交 Git：

```
focus-pi/
├── .env.example                 # 環境變數範本（含 LINE Bot 與資料庫路徑設定）
├── .gitignore                   # 排除 .venv、__pycache__、.env、*.db 等本機檔案
├── README.md                    # 專案說明、目錄結構與三人協作指南
├── requirements.txt             # 三人共用的 Python 套件清單
├── main.py                      # 系統主程式入口：整合狀態機、硬體、AI 與資料庫
├── shared/                      # 跨模組共用的常數、設定與資料契約（見下方說明）
├── hardware/                    # 組員 A：實體互動元件驅動與音效控制
├── vision/                      # 組員 B：鏡頭擷取、手機／打瞌睡／離席辨識
├── software/                    # 組員 C（軟體組）：SQLite、LINE Bot、Web 儀表板
├── data/                        # 執行期本機資料存放區（SQLite 資料庫檔，不提交 Git）
│   └── .gitkeep                 # 保留空資料夾結構用
├── assets/                      # 靜態資源（白噪音音檔、休息提示音、圖示）
│   └── audio/                   # 放置 rain.mp3、bell.wav 等音效檔
└── .venv/                       # Python 虛擬環境，不提交 Git
```

### 核心模組目錄樹

各組員的專屬邏輯請嚴格放在對應資料夾內；跨模組共用的狀態常數與資料結構統一放在 `shared/`。

```
├── shared/                      # 跨模組共用契約（修改前需三人共同確認）
│   ├── __init__.py
│   ├── config.py                # 讀取 .env 與全系統參數（蕃茄鐘分鐘數、緩衝秒數）
│   └── states.py                # 定義全系統統一狀態常數（專注、分心、離席等）
│
├── hardware/                    # 組員 A 負責區域
│   ├── __init__.py
│   ├── button.py                # 實體按鈕偵測（開始／暫停／重置）
│   ├── display.py               # 觸控螢幕／OLED 介面渲染（倒數時間、狀態、警告）
│   ├── feedback.py              # RGB LED 狀態燈號與蜂鳴器警告音控制
│   └── audio.py                 # 白噪音與休息提示音播放
│
├── vision/                      # 組員 B 負責區域
│   ├── __init__.py
│   ├── camera.py                # 樹莓派鏡頭／USB 攝影機畫面擷取
│   ├── phone_detector.py        # 輕量化物件偵測（person、cell phone）
│   ├── sleep_detector.py        # MediaPipe 閉眼（EAR）與低頭打瞌睡偵測
│   └── detector.py              # 視覺組對外唯一入口（含緩衝防誤判 Debounce 邏輯）
│
└── software/                    # 組員 C（軟體組）負責區域
    ├── __init__.py
    ├── database.py              # SQLite 初始化、資料表建立與讀寫函式
    ├── line_bot.py              # LINE Bot 每日專注日報與「分心超過 3 次告狀」推播
    ├── dashboard.py             # 本地 Web 儀表板（Flask / Streamlit）
    ├── mock_seed.py             # 獨立測試用：產生假資料寫入 SQLite
    └── templates/               # 若使用 Flask，放置儀表板 HTML 樣板
```

### 系統啟動與模組串接流程

```
main.py（系統大腦／狀態機）
  ├── 監聽 hardware/button.py（啟動／暫停蕃茄鐘）
  ├── 輪詢 vision/detector.py（取得目前專注狀態）
  ├── 更新 hardware/display.py & feedback.py（螢幕倒數、燈號、蜂鳴器、白噪音）
  └── 呼叫 software/database.py & line_bot.py（寫入紀錄、觸發監督推播）
```

為確保三台樹莓派最後能無縫合體，模組間統一透過以下 **Python 介面契約（Interface Contract）** 溝通：

1. **AI 視覺組 (`vision/detector.py`) 對外輸出**：
   - 提供函式 `get_focus_status() -> str`，經過防誤判緩衝（例如手機連續出現 > 10 秒、無人 > 30 秒）後，僅回傳 `shared/states.py` 定義的四種標準字串之一：
      - `"FOCUSED"`：正常專注中
      - `"PHONE"`：偵測到滑手機
      - `"SLEEP"`：偵測到打瞌睡／趴睡
      - `"AWAY"`：離席無人
2. **軟體數據組 (`software/database.py` & `line_bot.py`) 對外接口**：
   - `start_session(target_minutes: int) -> int`：建立一筆新的蕃茄鐘紀錄並回傳 `session_id`。
   - `log_distraction(session_id: int, event_type: str)`：記錄分心事件（`"PHONE"` 或 `"SLEEP"`），並回傳該次蕃茄鐘累計分心次數。
   - `end_session(session_id: int, completed: bool)`：結算本次專注時數。
   - `send_snitch_alert(distraction_count: int)`：當單次分心超過 3 次時，由 `main.py` 呼叫發送 LINE 監督警告。

## 開發與協作指南

### 功能分工與分支對照

| 負責模組 | 核心職責 | 檔案目錄 | 建議 Git 分支 | 負責人 |
| --- | --- | --- | --- | --- |
| **硬體與核心組** | 按鈕、觸控螢幕、LED、蜂鳴器、白噪音、蕃茄鐘狀態機 | `main.py`、`hardware/`、`assets/` | `feat/hardware` | 戴睿真 |
| **AI 視覺組** | 鏡頭串流、手機辨識、打瞌睡偵測、防誤判緩衝 | `vision/` | `feat/vision` | 蘇晏婷 |
| **軟體數據組** | SQLite 資料庫、LINE Bot 推播與告狀、Web 儀表板 | `software/` | `feat/software` | 張宜靜 |
| **共用契約** | 狀態常數、全域設定、環境變數範本 | `shared/`、`.env.example` | `main`（PR 協調） | 共同維護 |

### 開發需求對照表

| 開發需求 | 修改位置 |
| --- | --- |
| 調整蕃茄鐘預設時間、防誤判秒數 | `shared/config.py`。 |
| 新增或修改 AI 回傳狀態字串 | `shared/states.py`（須三人確認）。 |
| 實作資料庫表格與查詢統計 | `software/database.py`。 |
| 調整 LINE Bot 推播文案與觸發條件 | `software/line_bot.py`。 |
| 開發每週專注趨勢圖與分心時段網頁 | `software/dashboard.py`、`software/templates/`。 |
| 調整按鈕腳位、螢幕畫面或燈號顏色 | `hardware/` 對應檔案。 |
| 更換 AI 輕量化模型或調整 FPS | `vision/` 對應檔案。 |
| 新增環境變數（如新 API 金鑰） | 更新 `.env.example` 與本機 `.env`，並於 `shared/config.py` 讀取。 |
| 新增 Python 套件 | 在 `.venv` 安裝後更新 `requirements.txt`。 |

### 模組擴充範例（以軟體組為例）

軟體組可視儀表板複雜度，在 `software/` 內依需求擴充子目錄，不影響其他組員：

```
software/
├── database.py                 # 核心：SQLite 連線與 CRUD 介面
├── line_bot.py                 # 核心：LINE 推播與日報排程
├── dashboard.py                # 核心：Web 伺服器入口
├── mock_seed.py                # 測試：假資料產生腳本
├── templates/                  # 可新增：HTML 頁面（若使用 Flask）
└── static/                     # 可新增：儀表板 CSS 或圖表 JS
```

### 共用檔案與分支協作規則

- 共同維護一個 GitHub Repository，先由一人建立骨架合入 `main`，再各自切出專屬分支（`feat/hardware`、`feat/vision`、`feat/software`）。
- 平常只修改自己負責資料夾內的檔案，避免直接修改他人的目錄造成合併衝突（Merge Conflict）。
- 修改 `shared/`、`main.py` 或 `requirements.txt` 時，請透過 Pull Request（PR）通知組員檢視後再合併。
- 嚴禁提交 `.venv/`、`.env`、`__pycache__/` 與測試產生的 `*.db` 檔案（皆已列於 `.gitignore`）。

## 後續串接順序

1. **階段一（契約確認）**：三人確認 `shared/states.py` 的四種狀態字串與 `software/database.py` 的函式參數，將專案骨架推上 `main`。
2. **階段二（各自獨立開發）**：
   - 組員 C（你）用 `mock_seed.py` 塞入假資料，完成 SQLite 統計、Web 儀表板圖表與 LINE Bot 推播測試。
   - 組員 B 在自己的樹莓派調校鏡頭辨識準確率與緩衝時間，確保終端機穩定輸出狀態。
   - 組員 A 完成硬體接線與狀態機，並用鍵盤按鍵模擬分心訊號測試螢幕、燈號與蜂鳴器。
3. **階段三（第一次軟體合併）**：組員 C 先將 `feat/software` 合併回 `main`，組員 A 拉取後將 `main.py` 接上真實的 SQLite 寫入與 LINE 推播。
4. **階段四（最終全機整合）**：組員 B 將 `feat/vision` 合併回 `main`，在接滿硬體與鏡頭的主樹莓派拉取最終程式碼進行全系統實測。

## 主樹莓派整合與部署

最終 Demo 時，所有程式碼會匯聚到「接上螢幕、按鈕、LED、蜂鳴器與鏡頭的那一台主樹莓派」執行：

1. **拉取最新主線程式碼並同步套件**：

   ```
   git switch main
   git pull origin main
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **補上正式環境金鑰**：將軟體組測試好的 `.env`（含正式 LINE Bot Token）手動複製到主樹莓派的專案根目錄。
3. **同時啟動主系統與儀表板**：
   - 終端機 1（或背景執行）：`python3 main.py`（啟動蕃茄鐘與 AI 偵測）。
   - 終端機 2（或背景執行）：`python3 software/dashboard.py`（啟動區域網路 Web 儀表板）。
   - （選配）後續可將兩者註冊為 Linux `systemd` 服務，達成樹莓派插電開機即自動啟動。
