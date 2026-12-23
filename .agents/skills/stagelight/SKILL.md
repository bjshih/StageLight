---
name: stagelight
description: Construct 1:1 3D theater lighting rigs from venue technical specs, let directors interactively adjust lighting, Gobo projections, moving heads, and FX via mouse, keyboard, and AI Copilot in a serverless 3D workstation, and compile technician-ready paperwork (.xlsx, .csv, 2D SVG plot, Focus Chart) plus console showfiles (.asc for ETC Eos, .mvr for grandMA3/Eos). Use for StageLight、舞台燈光設計、燈位圖、迴路表、DMX Patch、3D 燈光預演、對焦圖、控台匯入檔.
---

# StageLight — 3D 舞台燈光設計、互動調光與技術報表技能（專案技能）

讓 **導演與劇組不須了解 DMX、迴路、光束角或電力計算等燈光專業技術細節**，即可在免伺服器 3D 工作台直觀完成燈光設計草案，並自動編譯為劇場技術人員所需的燈圖、Excel 報表與控台匯入檔。

## 核心工作流程

### 1. 場館燈光規格數位化（`venues/*.json`）
從場館技術資料（PDF／平面圖）提取實測尺寸與電力／懸吊限制，對齊 `StageBlock` 座標系（**1 單位 = 1 公尺，原點 `(0, 0, 0)` 位於鏡框線 `PL` × 中心線 `CL` 舞台地板面**）：
- **舞台尺寸**：鏡框寬高、舞台寬深、grid 高度、天幕（CYC）座標。
- **燈位與迴路**：前區貓道（FOH Catwalk）、舞台燈光吊桿（Electric Battens）、二樓包廂（Box Boom）、側燈架與地盒（Booms / Floor Pockets）、追蹤燈室，含 3D 座標、桿長、最大載重（`kg`）與 Dimmer 迴路範圍。
- **燈具庫存**：Profile（S4 / SPX）、Fresnel、PAR 64、CYC 天幕燈、追蹤燈與外租電腦燈（16CH / 12CH），含瓦數、光束角、重量、DMX 佔用頻道與色夾尺寸。
- 內建場館：`pingtung_art_hall_lighting.json`（屏東藝術館）、`pingtung_experimental_theater_lighting.json`（屏東演藝廳實驗劇場）。

### 2. 自動布光與劇本 Cue 生成（`src/stagelight_engine.py`）
- **演區劃分（`solve_acting_areas`）**：統計 `blocking.json` 演員站位熱區並映射至舞台九宮格（`DSR`–`USL`）。
- **幾何自動布光（`auto_plot_stage`）**：依 McCandless 45° 雙正面冷暖光（`R02` / `L201`）、逆光、側光、4 色 CYC 天幕與追蹤燈配置燈具，自動檢查庫存並標記外租缺口。
- **安全與電力稽核（`validate_plot`）**：檢查 DMX Address 碰撞、單迴路瓦數上限（`2.0kW` / `3.3kW`）、R/S/T 三相負載平衡與吊桿載重上限。

### 3. 導演免伺服器 3D 互動調光工作台（`src/director_studio.py`）
雙擊 `output/屏東藝術館_3D燈光預演.html`（`file://` 離線模式）即可使用：
- **滑鼠＋鍵盤調控**：點擊燈具／光錐選取調光、按 `F` 點舞台對焦、按 `N` 點舞台加燈（含外租電腦燈）、`↑`/`↓` 調亮度、`←`/`→` 切場、`B` 黑燈、`Del` 刪燈、`Ctrl+Z` 復原。
- **Gobo 投影與動態 FX**：支援 5 種 Gobo 圖案片（`WINDOW` / `FOLIAGE` / `WAVES` / `STARS` / `BREAKUP`）即時 3D 投影，以及燭光搖曳、海浪呼吸、閃電、脈動等 Cue FX。
- **AI 調光助手（Director Copilot）**：支援中文自然語言指令（如「整體壓暗 30%」、「給阿海加冷藍逆光」、「天幕改夕陽橘」）。
- **三層場館切換／匯入**：支援內建場館切換、下載／拖放標準 Excel 場館範本（`.xlsx`）、或 30 秒快速建館精靈。

### 4. 一鍵產出技術人員交付包
在工作台點擊 **「📦 一鍵產出技術交付包 (.zip)」**（或執行 `python src/stagelight_engine.py --from-director director_design.json`），產出全套 8 項專業文件：
- `lighting_paperwork.xlsx`（5 分頁：`Instrument Schedule`、`Channel Hookup`、`Color & Gobo Call`、`Power & Safety Audit`、`Cue Sheet`）
- `lighting_plot_2d.svg`（比例尺 2D 燈位平面圖）
- `focus_chart.html`（可列印之現場裝台對焦參考圖）
- `show_eos.asc`（USITT ASCII 格式，可直接匯入 ETC Eos / Element 2 控台）
- `show_rig.mvr`（MVR v1.6 標準檔，可直接匯入 grandMA3 / Eos v3.2+）
- `patch_eos.csv`、`lighting_plot.json`、`lighting_cues.json`
