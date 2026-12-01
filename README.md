# SECOM 半導體製程 SPC 儀表板

![tests](https://github.com/moonsun0813/spc-dashboard/actions/workflows/test.yml/badge.svg)

以真實半導體產線資料建立的統計製程管制（SPC）儀表板：自行實作 I-MR 管制圖與 Western Electric 判異規則，可即時切換感測器、調整 Phase I 範圍並匯出異常點。

**線上展示：** https://secom-spc-dashboard.streamlit.app/

![I 管制圖與 MR 管制圖](docs/i_chart.png)

## 資料

- 來源：[UCI SECOM Dataset](https://archive.ics.uci.edu/dataset/179/secom)
- 1567 筆生產紀錄、590 個感測器，期間 2008/07/19～2008/10/17
- 不通過 104 筆（6.6%）
- 清理方式：
  - 刪除缺值超過 50% 的感測器（28 個）與常數感測器（116 個），保留 446 個
  - 其餘缺值不填補，避免製造不存在的數據、低估變異
  - 依時間排序；32 個時間點有重複紀錄（數值皆不同），以穩定排序保留原始順序

## 方法

- **I-MR 管制圖**：以移動全距估計標準差 σ̂ = MR̄ / d₂（d₂ = 1.128），比樣本標準差更不受長期偏移影響；缺值兩側不計算 MR
- **Phase I / II**：管制界限只用前 N 筆（預設 300）計算並固定，再監控後續資料，避免異常點撐寬界限
- **Western Electric 規則**：
  1. 1 點超出 3σ
  2. 連續 3 點中 2 點在同側 2σ 外
  3. 連續 5 點中 4 點在同側 1σ 外
  4. 連續 8 點在中心線同側
  - 缺值本身不觸發；已知的點足以滿足條件時才觸發

## 主要發現

- 以 s011 為例（Phase I = 600）：四條規則全開時有 387 個異常點，只用規則 1、2 時剩 6 個，代表主要是**小幅且持續的平均值偏移**，而非突發異常；Phase II 期間異常點集中在中心線上方
- 一段持續的偏移會讓每一點都觸發規則 4，因此「異常點數」會高估「異常事件數」

## 架構

```
原始檔 (data/raw) → load_data.py 清理 → SQLite (measurements, sensors)
                                         ↓ SQL 查詢
                         spc.py 計算界限與判異 → Streamlit + Plotly 儀表板
```

- `sensors` 表採長格式（id, sensor, value），任一感測器只需 `WHERE sensor = ?`
- 雲端部署時資料庫不存在，app 啟動會自動從原始檔重建

## 測試

- `tests/test_spc.py`：16 個測試，全部以**手算的已知答案**驗證
  - 管制界限數值、缺值兩側不計算 MR、資料不足時報錯
  - 每條規則各有「應觸發」與「差一點就觸發」的案例，確認判斷界線正確
- GitHub Actions 在每次 push 時自動執行

## 開發說明

所有 SPC 計算皆以手算案例寫成單元測試驗證。驗證過程中發現判異規則在資料開頭與缺值附近的行為與預期不同，因而重新設計為「已知點足以滿足條件即觸發」並補上對應測試。

## 在本機執行

```bash
git clone https://github.com/moonsun0813/spc-dashboard.git
cd spc-dashboard
python -m venv .venv          # 啟動方式依作業系統不同
pip install -r requirements.txt
python src/load_data.py
streamlit run app.py
```

## 限制與未來改進

- Western Electric 規則假設資料獨立且近似常態；SECOM 感測器可能有自相關或偏態分佈，誤報率會高於理論值
- Phase I 未排除其中的異常點（例如 s011 在 8/28 的極端值會撐寬界限）；可改為反覆移除超界點後重算
- 缺值超過 50% 的門檻為經驗值，s112、s247、s385、s519 缺值約 46%，接近門檻
- 未來：良率關聯分析（Mann-Whitney U + Benjamini-Hochberg）、Nelson 規則、I 圖與 MR 圖共用時間軸