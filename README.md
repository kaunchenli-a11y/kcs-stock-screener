# 台股財報估值篩選（手機網頁版）

每個交易日收盤後，GitHub Actions 會自動抓證交所、櫃買中心、公開資訊觀測站與 PTT 股板的公開資料，
算好估值、紅綠黃燈號、公式排名 Top 5、討論熱度，存成 `docs/data/latest.json`；
網頁放在 GitHub Pages，手機或電腦打開網址就能看，也能「加入主畫面」當 App 用。

> 依公開資料以固定公式計算，僅供研究參考，不構成任何投資建議或推介。請勿收費或用於招攬付費會員。

## 一、部署（約 10 分鐘）

1. 到 GitHub 建立新的 repository，例如 `kcs-stock-screener`，選 **Public**（免費帳號的 GitHub Pages 需要公開 repo）。
2. 把這個資料夾的所有檔案推上去（包含隱藏的 `.github` 資料夾）：
   ```bash
   git init
   git add .
   git commit -m "init"
   git branch -M main
   git remote add origin https://github.com/<你的帳號>/kcs-stock-screener.git
   git push -u origin main
   ```
3. 開啟 Actions 寫入權限：repo → **Settings → Actions → General → Workflow permissions** → 選 **Read and write permissions** → Save。
4. 第一次手動跑資料：repo → **Actions → 每日更新資料 → Run workflow**。第一次要查幾百檔現金流量表，約 10–20 分鐘。
5. 開啟網站：repo → **Settings → Pages** → Source 選 **Deploy from a branch**，Branch 選 `main`、資料夾選 `/docs` → Save。
6. 1–2 分鐘後網址會出現在同一頁，格式是 `https://<你的帳號>.github.io/kcs-stock-screener/`。

之後每週一到週五台北時間 17:47 會自動更新，不用管它。

## 二、加到手機主畫面

- **iPhone（Safari）**：打開網址 → 下方「分享」按鈕 → **加入主畫面**。
- **Android（Chrome）**：打開網址 → 右上角 ⋮ → **加到主畫面** 或 **安裝應用程式**。

釘選、設定存在每支手機自己的瀏覽器，不會互相同步。

## 三、第一次執行要檢查的事

打開 Actions 的執行紀錄，看「抓資料並計算」這一步的輸出：

| 看到的訊息 | 意思 | 怎麼辦 |
|---|---|---|
| `本次新查 N 檔，失敗 0 檔` | 一切正常 | 不用處理 |
| `公開資訊觀測站連續失敗，停止查詢` | 觀測站擋了 GitHub 的國外主機 | 用下方「備案」在自己電腦跑 |
| `PTT 讀取失敗` | PTT 擋了 GitHub 主機 | 討論熱度會是空的，其他正常；或用備案 |
| 下載 `tw_q` 等失敗 | 證交所／櫃買暫時無法連線 | 隔天會自動重試，或手動 Run workflow |

### 備案：在自己的 Windows 電腦更新

1. 安裝 [Python 3.12](https://www.python.org/downloads/)（安裝時勾選 Add to PATH）和 [Git](https://git-scm.com/download/win)。
2. 把 repo clone 到電腦，雙擊 `run_local.bat`，它會抓資料、算好、推上 GitHub。
3. 想每天自動跑：Windows「工作排程器」→ 建立基本工作 → 每天 17:50 → 啟動程式選 `run_local.bat`。
4. 若改用這個方式，可以把 `.github/workflows/update-data.yml` 裡的 `schedule` 那兩行刪掉，避免重複。

## 四、檔案說明

| 路徑 | 用途 |
|---|---|
| `scripts/build_data.py` | 抓資料、算估值基礎數字、查現金流量表、PTT 熱度（只用 Python 標準函式庫） |
| `docs/index.html` | 網頁本體；估值倍數、燈號規則在網頁內計算，使用者可自行調整 |
| `docs/data/latest.json` | 每天產生的資料 |
| `docs/data/cf_cache.json` | 現金流量表快取，同一季只查一次 |
| `docs/sw.js`、`manifest.webmanifest` | 讓網頁可以加入主畫面、離線開啟 |
| `.github/workflows/update-data.yml` | 每日排程 |

## 五、注意

- 公開 repo 的程式碼與資料任何人都看得到；資料本身都是政府公開資料，程式碼若不想公開，可改用 GitHub Pro 的私有 Pages 或 Cloudflare Pages。
- GitHub 規定公開 repo 60 天沒有活動會暫停排程；本專案每天都有資料提交，正常情況不會被暫停。若被暫停，到 Actions 頁面按 Enable 即可。
- 資料來源：臺灣證券交易所 OpenAPI、證券櫃檯買賣中心 OpenAPI、公開資訊觀測站、PTT 股板文章標題。
