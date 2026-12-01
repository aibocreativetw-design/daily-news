# 每日新聞情報站 v1.1

個人非商業 RSS 閱讀器。以中央通訊社、自由時報官方 RSS 及 NHK NEWS WEB EASY（經 NHK Easier 第三方 RSS）為白名單；未核准媒體全部排除。原始新聞連結必須為對應媒體網域；NHK Easy 允許 NHK Easier 的文章頁作為閱讀入口。不提供全文、圖片、AI 摘要、翻譯或跨裝置收藏同步。日本、旅遊、健康、社群行銷為標題關鍵字分類，非獨立新聞來源。同篇去重以同媒體的網域及網址路徑為準；不同媒體報導同一事件不合併。

## 本機使用（Windows）
1. 安裝 Python 3.10 以上：https://www.python.org/downloads/ 。安裝時勾選 Add Python to PATH。
2. 完整解壓縮 ZIP，雙擊 start.bat。瀏覽器會開啟 http://127.0.0.1:8765 。
3. 按「立即更新新聞」擷取當天與最近新聞。首次擷取可能需一段時間。此模式需保持程式開啟；不會自動定時更新。關閉黑色視窗即停止伺服器。
4. 直接開 site/index.html 可看版面及最近儲存的新聞，但不能擷取新新聞。

## GitHub Pages 雲端部署（可跨裝置閱讀）
先確認 RSS 使用條款允許你的用途；免費 GitHub Pages 公開網站不等於私有閱讀器。若不希望新聞頁面公開，先使用本機模式，或另設受保護的主機。
1. 建立一個 GitHub repository，將本資料夾內所有檔案上傳至預設分支（包含隱藏的 .github/workflows/news.yml）。
2. Settings > Pages > Build and deployment > Source 選 GitHub Actions。
3. Settings > Actions > General 確認允許工作流程執行及寫入（如有組織政策限制，需管理者允許）。預設分支須允許工作流程提交 news.js。
4. Actions > Update and publish news > Run workflow。執行成功後，Settings > Pages 會出現網站網址。
5. 排程為台灣時間每天 07:07、12:07、18:07、22:07（避開整點）。GitHub 排程可能延遲或停用；公開 repo 60 天無活動可能停用。網站的「重新讀取新聞」只重新載入已發布的資料，不會觸發 GitHub 工作流程。需要立即擷取時從 Actions 手動執行。

## 資料與限制
- 依台灣日期篩選，保留已擷取的最近 14 個日曆日（RSS 只提供有限筆數，不能保證完整歷史）。缺少可靠發稿日期的新聞略過，不以今日日期取代。
- 每次擷取狀態顯示於首頁；失敗保留未過期的舊資料。收藏於個別瀏覽器 localStorage，可長期保留。
- 目前只收錄三個指定新聞來源，不代表對其他媒體的政治立場定性。更多媒體需確認官方資料來源及使用條款，再修改 update.py 和 site/index.html 的白名單。
- 官方 RSS： https://www.cna.com.tw/about/rss.aspx ； https://service.ltn.com.tw/RSS 。目前僅供個人非商業用途，保留標示來源與原文連結；未來營利或公開大量轉載須先確認授權。
- 此交付未部署。製作環境無法對外連線，未實測即時 RSS 回應。首次更新若失敗，請檢查網路和來源是否仍提供 RSS。

## v1.1 NHK NEWS專區
- NHK 官方入口：https://news.web.nhk/news/easy/ 。舊版文章清單已有限制，未使用私人權杖或繞過存取限制。
- 第三方公開 RSS：https://nhkeasier.com/feed/?no-furiganas= 。NHK Easier 非 NHK 官方服務，提供 RSS 供閱讀器使用。只儲存標題、時間及文章連結；標題不翻譯。點入 NHK Easier 文章可使用 Original 連結。若 RSS 回傳不同格式或沒有符合規則的連結，可能沒有文章。
- 新增NHK NEWS分類、NHK 官方入口及官方節目在 Apple Podcasts 的連結；不內嵌音訊。NHK Easy 不保證每天發稿。媒體設定可關閉此來源。
- 既有部署更新：以新版 update.py、site/index.html、README.md 覆蓋相同檔案，保留原本 site/news.js（歷史資料），其餘排程不需變更。
- 本機環境 DNS 無法解析 RSS 主機，僅進行程式語法與模擬資料測試，尚未驗證 NHK Easier RSS 實際欄位及成功擷取。
