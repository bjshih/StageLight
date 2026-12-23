# StageLight — 3D 舞台燈光設計、互動調光與技術報表系統

**StageLight** 是一套專為劇場導演、劇組與舞台技術人員打造的自動化系統。

### 為什麼做 StageLight？（解決核心痛點）
在劇場實務中，導演與劇組往往腦中有明確的畫面與氛圍，卻不熟悉 DMX 位址、迴路配接、燈具光束角或三相電力等專業技術細節；而技術人員則需要精確的燈位圖、迴路表與控台檔才能裝台。
**StageLight 讓導演和劇組「不須了解任何燈光專業技術細節」，就能透過滑鼠、鍵盤與口語 AI 助手直觀完成燈光設計草案，並一鍵轉換為符合真實場館限制、可直接交付技術人員執行的專業圖表與控台檔（`.asc` / `.mvr`）。**

---

## 核心特色

1. **純離線 3D 互動調光工作台（無須啟動伺服器）**
   * 雙擊 `output/屏東藝術館_3D燈光預演.html` 即可在瀏覽器使用。
   * **滑鼠操作**：點擊 3D 燈具／光錐調整亮度、光束角、位置與濾色片；`F` 鍵點地板對焦、`N` 鍵點地板加燈。
   * **鍵盤快捷鍵**：`←`/`→`（`1`–`9`）切場、`↑`/`↓` 調亮度（`Shift` ±2%）、`B` 黑燈、`Del` 刪燈、`Ctrl+Z` 復原。
   * **Gobo 3D 投影與動態 FX**：支援窗框、樹影、海浪、星光等 Gobo 投影，以及燭光、海浪、閃電、脈動等動態效果。
   * **🤖 AI 調光助手**：輸入中文指令（例如：`整體壓暗 30%`、`給阿海加冷藍逆光`、`天幕改夕陽橘`、`開啟閃電`）即時改光。

2. **三層場館切換與匯入**
   * **內建場館庫**：含「屏東藝術館」與「屏東演藝廳【實驗劇場】」實測規格。
   * **Excel / JSON 匯入**：支援一鍵下載空白 `.xlsx` 場館範本，填寫後拖放進瀏覽器即可重建 3D 舞台。
   * **30 秒快速建館精靈**：輸入寬、深、燈桿數與高度，立即生成 1:1 基礎 3D 舞台。

3. **一鍵產出技術人員交付包（`StageLight_技術交付包.zip`）**
   * `lighting_paperwork.xlsx`：含 `Instrument Schedule`、`Channel Hookup`、`Color & Gobo Call`、`Power & Safety Audit`、`Cue Sheet` 五大工作表。
   * `lighting_plot_2d.svg`：1m = 32px 比例尺 2D 燈位平面圖。
   * `focus_chart.html`：逐燈計算光斑直徑與投射距離的可列印裝台對焦參考圖。
   * `show_eos.asc`：USITT ASCII v3.0 劇目檔（可直接匯入 **ETC Element 2 / Eos** 控台）。
   * `show_rig.mvr`：MVR v1.6 封裝檔（可直接匯入 **grandMA3 / ETC Eos v3.2+ / Capture**）。
   * `patch_eos.csv`、`lighting_plot.json`、`lighting_cues.json`。

---

## 目錄結構

```text
StageLight/
├─ README.md
├─ requirements.txt
├─ .gitignore
├─ LICENSE
├─ schemas/
│  └─ stagelight_schemas.json          # 場館、燈圖與 Cue 標準 JSON Schema
├─ venues/
│  ├─ pingtung_art_hall_lighting.json              # 屏東藝術館技術規格
│  └─ pingtung_experimental_theater_lighting.json  # 屏東演藝廳實驗劇場技術規格
├─ samples/
│  └─ sample_script_and_blocking.json  # 《海風信箋》示範劇本與走位資料
├─ src/
│  ├─ stagelight_engine.py             # 自動布光、安全稽核、報表與 .asc/.mvr/.svg 編譯引擎
│  ├─ director_studio.py               # 3D 互動調光工作台與純前端交付包打包器生成程式
│  └─ stagelight_studio.py             # (選用) 本地 HTTP 伺服器模式
└─ output/
   ├─ 屏東藝術館_3D燈光預演.html        # 導演 3D 互動調光工作台（雙擊即可開啟）
   ├─ lighting_paperwork.xlsx          # 5 分頁劇場技術報表
   ├─ lighting_plot_2d.svg             # 2D 燈位圖
   ├─ focus_chart.html                 # 裝台對焦參考圖
   ├─ show_eos.asc                     # ETC Eos / Element 2 直入檔
   ├─ show_rig.mvr                     # grandMA3 / Eos v3.2+ 通用 MVR 檔
   ├─ patch_eos.csv                    # 控台 Patch CSV
   ├─ lighting_plot.json
   └─ lighting_cues.json
```

---

## 快速開始

### 方式一：免安裝直接開啟 3D 工作台（導演／設計端）
直接用 Chrome / Edge 雙擊開啟 `output/屏東藝術館_3D燈光預演.html`，即可進行 3D 調光並點擊「📦 一鍵產出技術交付包 (.zip)」。

### 方式二：透過 Python 引擎批次生成或反推編譯
```bash
pip install -r requirements.txt

# 依示範劇本與場館規格生成全套輸出
python src/stagelight_engine.py

# 或將導演匯出的 director_design.json 反推編譯為技術報表與控台檔
python src/stagelight_engine.py --from-director path/to/director_design.json
```

---

## 授權與分享（License & Contributing）

* 本專案遵循 **[MIT 開源協議](LICENSE)** 釋出。
* **歡迎註明來源後自由分享、使用於教學與演出製作**。
* **歡迎改進！** 非常歡迎提出 Issue、場館規格擴充或發起 Pull Request，一起讓劇場技術工作更直觀順暢。

