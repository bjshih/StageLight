"""Interactive 3D Director's Lighting Studio HTML generator (with Gobo, Moving Head/FX, and AI Copilot)."""

from __future__ import annotations

import json
from typing import Any


def build_director_studio_html(
    venue_spec: dict[str, Any],
    blocking: dict[str, Any],
    plot: dict[str, Any],
    cues: dict[str, Any],
    venues_lib: list[dict[str, Any]] | None = None,
) -> str:
    """Build standalone interactive Three.js Director Lighting Workstation HTML."""
    data_blob = json.dumps(
        {
            "venue": venue_spec,
            "venuesLib": venues_lib or [venue_spec],
            "blocking": blocking,
            "plot": plot,
            "cues": cues,
        },
        ensure_ascii=False,
    )
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<title>{venue_spec["venueName"]} — StageLight 導演互動調光工作台</title>
<script src="https://cdn.jsdelivr.net/npm/jszip@3.10.1/dist/jszip.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: "Microsoft JhengHei", -apple-system, sans-serif; background: #090b10; color: #e2e8f0; overflow: hidden; user-select: none; }}
  #canvas-container {{ width: 100vw; height: 100vh; }}
  .panel {{ position: fixed; background: rgba(15, 20, 28, 0.90); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.13); border-radius: 10px; padding: 12px 14px; z-index: 10; box-shadow: 0 8px 28px rgba(0,0,0,0.45); }}
  #header {{ top: 12px; left: 12px; max-width: 460px; }}
  #header h1 {{ font-size: 15px; color: #fff; margin-bottom: 4px; }}
  #header p {{ font-size: 11.5px; color: #94a3b8; line-height: 1.45; }}

  #left-panel {{ top: 96px; left: 12px; width: 255px; max-height: calc(100vh - 200px); overflow-y: auto; }}
  #right-panel {{ top: 12px; right: 12px; width: 315px; max-height: calc(100vh - 24px); overflow-y: auto; }}
  #cue-banner {{ bottom: 64px; left: 12px; max-width: 480px; font-size: 12px; line-height: 1.45; }}
  #cue-banner .tag {{ display: inline-block; padding: 2px 7px; border-radius: 4px; background: #2563eb; color: #fff; font-weight: 700; font-size: 11px; margin-right: 6px; }}

  #copilot-bar {{ bottom: 12px; left: 12px; width: 640px; display: flex; gap: 6px; align-items: center; padding: 8px 12px; }}
  #copilot-input {{ flex: 1; background: #1e293b; border: 1px solid #475569; border-radius: 6px; padding: 7px 10px; color: #fff; font-size: 12.5px; outline: none; }}
  #copilot-input:focus {{ border-color: #38bdf8; }}

  .sec-title {{ font-size: 11px; color: #94a3b8; font-weight: 700; margin: 10px 0 6px; letter-spacing: 0.05em; text-transform: uppercase; }}
  .sec-title:first-child {{ margin-top: 0; }}
  .btn-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
  button {{ padding: 6px 8px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.14); background: rgba(255,255,255,0.07); color: #e2e8f0; cursor: pointer; font-size: 12px; transition: 0.15s; }}
  button:hover {{ background: rgba(255,255,255,0.15); }}
  button.active {{ background: #2563eb; border-color: #60a5fa; color: #fff; font-weight: 600; }}
  button.warn {{ background: #b91c1c; border-color: #f87171; color: #fff; font-weight: 600; }}
  button.primary {{ background: #059669; border-color: #34d399; color: #fff; font-weight: 700; width: 100%; margin-top: 6px; padding: 8px; }}
  button.primary:hover {{ background: #10b981; }}

  .cue-btn {{ display: block; width: 100%; text-align: left; margin-bottom: 5px; }}
  .ctrl-row {{ margin-bottom: 8px; font-size: 12px; }}
  .ctrl-row label {{ display: flex; justify-content: space-between; color: #cbd5e1; margin-bottom: 3px; }}
  .ctrl-row input[type=range] {{ width: 100%; accent-color: #3b82f6; }}
  .ctrl-row select, .ctrl-row input[type=color] {{ width: 100%; padding: 4px 6px; border-radius: 5px; background: #1e293b; color: #fff; border: 1px solid #334155; font-size: 12px; }}

  .swatches {{ display: flex; flex-wrap: wrap; gap: 5px; margin-top: 4px; }}
  .swatch {{ width: 26px; height: 22px; border-radius: 4px; border: 2px solid transparent; cursor: pointer; font-size: 9px; color: #0f172a; font-weight: 700; display: flex; align-items: center; justify-content: center; }}
  .swatch.active {{ border-color: #fff; transform: scale(1.08); }}

  #mode-pill {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 700; background: #334155; color: #f8fafc; margin-left: 6px; }}
  #mode-pill.focus {{ background: #d97706; color: #fff; }}
  #mode-pill.add {{ background: #059669; color: #fff; }}
  #mode-pill.blackout {{ background: #dc2626; color: #fff; }}

  #toast {{ position: fixed; top: 14px; left: 50%; transform: translateX(-50%); background: #1e293b; border: 1px solid #38bdf8; color: #f8fafc; padding: 9px 16px; border-radius: 8px; font-size: 12.5px; z-index: 30; display: none; box-shadow: 0 8px 24px rgba(0,0,0,0.5); }}
  kbd {{ background: #334155; padding: 1px 5px; border-radius: 3px; font-family: monospace; color: #fff; }}

  #venue-modal-bg {{ position: fixed; inset: 0; background: rgba(0,0,0,0.65); z-index: 50; display: none; align-items: center; justify-content: center; }}
  #venue-modal {{ width: 540px; max-width: 94vw; background: #0f172a; border: 1px solid #334155; border-radius: 12px; padding: 16px 18px; box-shadow: 0 16px 40px rgba(0,0,0,0.6); }}
  .tabs {{ display: flex; gap: 6px; margin: 10px 0 12px; border-bottom: 1px solid #1e293b; padding-bottom: 8px; }}
  .tab-btn {{ flex: 1; padding: 7px; border-radius: 6px; background: #1e293b; border: 1px solid #334155; color: #cbd5e1; font-size: 12px; cursor: pointer; }}
  .tab-btn.active {{ background: #2563eb; border-color: #60a5fa; color: #fff; font-weight: 700; }}
  .venue-card {{ padding: 10px 12px; border: 1px solid #334155; border-radius: 8px; margin-bottom: 8px; cursor: pointer; background: rgba(255,255,255,0.03); }}
  .venue-card:hover {{ border-color: #38bdf8; background: rgba(56,189,248,0.08); }}
  .dropzone {{ border: 2px dashed #475569; border-radius: 8px; padding: 20px; text-align: center; color: #94a3b8; font-size: 12.5px; cursor: pointer; margin-top: 8px; }}
  .dropzone:hover {{ border-color: #38bdf8; color: #e2e8f0; }}
</style>
</head>
<body>
<div id="canvas-container"></div>
<div id="toast"></div>

<div id="header" class="panel">
  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px;flex-wrap:wrap;">
    <h1 style="margin:0;">StageLight 導演互動調光工作台 <span id="mode-pill">瀏覽模式</span></h1>
    <div style="display:flex;gap:5px;">
      <button onclick="openScriptModal()" style="padding:3px 9px;font-size:11.5px;background:#7c3aed;border-color:#a78bfa;white-space:nowrap;">📖 匯入劇本編排 Cue</button>
      <button onclick="openVenueModal()" style="padding:3px 9px;font-size:11.5px;background:#1d4ed8;border-color:#60a5fa;white-space:nowrap;">🏛 切換 / 匯入場館</button>
    </div>
  </div>
  <p><span id="venue-name-lbl">{venue_spec["venueName"]}</span> | 劇目：<span id="proj-title-lbl">{blocking["projectTitle"]}</span> | <span id="rig-stats"></span></p>
</div>

<div id="script-modal-bg" style="position:fixed;inset:0;background:rgba(0,0,0,0.68);z-index:55;display:none;align-items:center;justify-content:center;" onclick="if(event.target===this) closeScriptModal()">
  <div style="width:660px;max-width:95vw;max-height:90vh;overflow-y:auto;background:#0f172a;border:1px solid #334155;border-radius:12px;padding:16px 18px;box-shadow:0 16px 40px rgba(0,0,0,0.6);">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <h2 style="font-size:15px;color:#fff;">📖 匯入劇本自動編排燈光 Cue 精靈</h2>
      <button onclick="closeScriptModal()" style="padding:2px 8px;">✕</button>
    </div>
    <p style="font-size:12px;color:#94a3b8;margin-bottom:10px;">上傳劇本（<code>.txt</code> / <code>.md</code>）或 StageBlock 走位檔（<code>.json</code>），或直接貼上劇本文字，系統會自動切分場次、辨識時空情緒與角色，並生成全套 3D 燈光 Cue 草案。</p>
    <div class="btn-row" style="margin-bottom:8px;">
      <input type="text" id="scr-title" value="新劇目草案" placeholder="劇目名稱" style="padding:6px 8px;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:6px;font-size:12px;" />
      <div style="display:flex;gap:6px;">
        <button onclick="document.getElementById('script-file-input').click()" style="flex:1;background:#1e293b;">📂 選取 .txt / .json</button>
        <button onclick="fillSampleScript()" style="background:#334155;">📝 填入範例劇本</button>
      </div>
    </div>
    <input type="file" id="script-file-input" accept=".txt,.md,.json" style="display:none;" onchange="handleScriptFile(this.files[0])" />
    <textarea id="scr-text" rows="7" placeholder="貼上劇本（支援：第一場、Scene 1、角色名：台詞、清晨/黃昏/暴風夜/獨白/黑燈 等關鍵字）..." style="width:100%;padding:8px;background:#090d16;color:#e2e8f0;border:1px solid #334155;border-radius:6px;font-size:12px;font-family:inherit;resize:vertical;"></textarea>
    <button onclick="previewParsedScript()" style="width:100%;margin-top:8px;background:#2563eb;border-color:#60a5fa;color:#fff;font-weight:700;padding:8px;">🔍 自動解析並預覽燈光 Cue 草案</button>
    <div id="scr-preview" style="margin-top:10px;display:none;">
      <div style="font-size:12px;font-weight:700;color:#38bdf8;margin-bottom:6px;" id="scr-preview-summary"></div>
      <div style="max-height:200px;overflow-y:auto;border:1px solid #1e293b;border-radius:6px;">
        <table style="width:100%;border-collapse:collapse;font-size:11.5px;text-align:left;" id="scr-preview-table"></table>
      </div>
      <button onclick="applyParsedScript()" class="primary" style="margin-top:10px;">✨ 套用至 3D 舞台並生成燈光 Cue</button>
    </div>
  </div>
</div>

<div id="venue-modal-bg" onclick="if(event.target===this) closeVenueModal()">
  <div id="venue-modal">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h2 style="font-size:15px;color:#fff;">🏛 切換或匯入場館技術資料</h2>
      <button onclick="closeVenueModal()" style="padding:2px 8px;">✕</button>
    </div>
    <div class="tabs">
      <button class="tab-btn active" onclick="switchVenueTab(0)">1. 內建場館庫</button>
      <button class="tab-btn" onclick="switchVenueTab(1)">2. 匯入 Excel / JSON</button>
      <button class="tab-btn" onclick="switchVenueTab(2)">3. 快速建館精靈</button>
    </div>
    <div id="vtab-0"></div>
    <div id="vtab-1" style="display:none;">
      <p style="font-size:12px;color:#94a3b8;margin-bottom:8px;">下載標準填寫範本，填入新場館尺寸、燈桿與燈具數量後，直接拖放或選檔匯入（免伺服器純前端解析）：</p>
      <button onclick="downloadVenueTemplateXlsx()" style="width:100%;background:#059669;border-color:#34d399;color:#fff;font-weight:700;padding:8px;">📥 下載空白 Excel 場館範本 (.xlsx)</button>
      <div class="dropzone" id="venue-dropzone" onclick="document.getElementById('venue-file-input').click()">
        📂 點擊選擇或拖放 <b>場館規格 .xlsx / .json</b> 到這裡
      </div>
      <input type="file" id="venue-file-input" accept=".xlsx,.xls,.json" style="display:none;" onchange="handleVenueFile(this.files[0])" />
    </div>
    <div id="vtab-2" style="display:none;">
      <p style="font-size:12px;color:#94a3b8;margin-bottom:8px;">手邊沒有完整技術資料？輸入 4 個基本數字，30 秒建立 1:1 基礎 3D 舞台：</p>
      <div class="ctrl-row"><label><span>場館名稱</span></label><input type="text" id="wiz-name" value="自訂演藝廳" style="width:100%;padding:5px;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:5px;" /></div>
      <div class="btn-row">
        <div class="ctrl-row"><label><span>鏡框寬 / 舞台寬 (m)</span></label><input type="number" id="wiz-w" value="12" min="4" max="30" style="width:100%;padding:5px;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:5px;" /></div>
        <div class="ctrl-row"><label><span>舞台深度 (m)</span></label><input type="number" id="wiz-d" value="10" min="4" max="25" style="width:100%;padding:5px;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:5px;" /></div>
        <div class="ctrl-row"><label><span>舞台燈桿數量</span></label><input type="number" id="wiz-bars" value="4" min="1" max="8" style="width:100%;padding:5px;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:5px;" /></div>
        <div class="ctrl-row"><label><span>燈桿高度 (m)</span></label><input type="number" id="wiz-h" value="6.5" step="0.5" min="3" max="14" style="width:100%;padding:5px;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:5px;" /></div>
      </div>
      <label style="font-size:12px;display:flex;align-items:center;gap:6px;margin:6px 0;"><input type="checkbox" id="wiz-cw" checked /> 包含前區貓道 (Catwalk 1 & 2)</label>
      <button onclick="applyQuickVenueWizard()" style="width:100%;background:#2563eb;border-color:#60a5fa;color:#fff;font-weight:700;padding:8px;margin-top:6px;">✨ 立即生成 3D 舞台並切換</button>
    </div>
  </div>
</div>

<div id="left-panel" class="panel">
  <div class="sec-title">場次 Cue List (<kbd>←</kbd><kbd>→</kbd> / <kbd>1-9</kbd>)</div>
  <div id="cue-list"></div>
  <div class="sec-title">本場氛圍與動態 FX</div>
  <div class="ctrl-row">
    <label><span>天幕色彩 CYC</span><span id="cyc-hex-lbl"></span></label>
    <input type="color" id="cyc-color" oninput="updateCueProp('cycColor', this.value)" />
  </div>
  <div class="ctrl-row">
    <label><span>環境補光 Ambient</span><span id="amb-lbl"></span></label>
    <input type="range" id="amb-slider" min="0" max="0.8" step="0.02" oninput="updateCueProp('ambientLevel', parseFloat(this.value))" />
  </div>
  <div class="ctrl-row">
    <label><span>Fade In 秒數</span><span id="fade-lbl"></span></label>
    <input type="range" id="fade-slider" min="0.2" max="10" step="0.2" oninput="updateCueProp('fadeInSec', parseFloat(this.value))" />
  </div>
  <div class="ctrl-row">
    <label><span>動態效果 FX</span></label>
    <select id="cue-fx" onchange="updateCueProp('fx', this.value)">
      <option value="none">無 (Static)</option>
      <option value="flicker">🕯 燭光搖曳 (Flicker)</option>
      <option value="wave">🌊 海浪呼吸 (Wave)</option>
      <option value="lightning">⚡ 暴風閃電 (Lightning)</option>
      <option value="pulse">💓 節奏脈動 (Pulse)</option>
    </select>
  </div>
  <div class="ctrl-row">
    <label><span>追蹤燈鎖定角色</span></label>
    <select id="fs-target" onchange="updateCueProp('followSpotTarget', this.value || null)"></select>
  </div>
</div>

<div id="right-panel" class="panel">
  <div class="sec-title">滑鼠操作模式</div>
  <div class="btn-row">
    <button id="btn-focus" onclick="toggleMode('focus')">🎯 點擊對焦 (<kbd>F</kbd>)</button>
    <button id="btn-add" onclick="toggleMode('add')">➕ 新增燈具 (<kbd>N</kbd>)</button>
    <button id="btn-blackout" onclick="toggleBlackout()">🌑 黑燈 (<kbd>B</kbd>)</button>
    <button onclick="toggleCones()">💡 光錐開關</button>
  </div>
  <div class="ctrl-row" style="margin-top:6px;">
    <label><span>加燈預設型號 (按 N 點地板)</span></label>
    <select id="add-fixture-type">
      <option value="s4_26">ETC Source Four 26° (館內傳統)</option>
      <option value="moving_spot_16ch">Moving Head Spot 300W (16CH 外租)</option>
      <option value="led_wash_12ch">LED Wash Moving Head (12CH 外租)</option>
    </select>
  </div>

  <div class="sec-title">視角切換</div>
  <div class="btn-row">
    <button onclick="setCam(0, 5.5, 16, 0, 1.5, -3)">導演席</button>
    <button onclick="setCam(0, 22, -3.5, 0, 0, -3.5)">俯視燈圖</button>
    <button onclick="setCam(13, 4.5, -3, 0, 1.5, -3)">左側台 SL</button>
    <button onclick="setCam(-13, 4.5, -3, 0, 1.5, -3)">右側台 SR</button>
  </div>

  <div class="sec-title">選取燈具調控（點擊 3D 燈具或光錐）</div>
  <div id="inspector-empty" style="font-size:12px;color:#64748b;padding:6px 0;">尚未選取燈具。請在 3D 畫面點擊任一燈具或光錐。</div>
  <div id="inspector" style="display:none;">
    <div style="font-size:12.5px;font-weight:700;color:#38bdf8;margin-bottom:6px;" id="ins-title"></div>
    <div class="ctrl-row">
      <label><span>亮度 Intensity (<kbd>↑</kbd><kbd>↓</kbd>)</span><span id="ins-lvl-lbl">0%</span></label>
      <input type="range" id="ins-lvl" min="0" max="100" step="1" oninput="setSelectedIntensity(parseInt(this.value))" />
    </div>
    <div class="ctrl-row">
      <label><span>光束角 Beam Angle</span><span id="ins-beam-lbl">26°</span></label>
      <input type="range" id="ins-beam" min="5" max="60" step="1" oninput="setSelectedBeam(parseInt(this.value))" />
    </div>
    <div class="ctrl-row">
      <label><span>Gobo 圖案片投影</span></label>
      <select id="ins-gobo" onchange="setSelectedGobo(this.value)">
        <option value="">無 (Open)</option>
        <option value="WINDOW">🪟 窗框 (Window)</option>
        <option value="FOLIAGE">🌿 樹影 (Foliage)</option>
        <option value="WAVES">🌊 海浪紋 (Waves)</option>
        <option value="STARS">✨ 星光點 (Stars)</option>
        <option value="BREAKUP">💠 碎光 (Breakup)</option>
      </select>
    </div>
    <div class="ctrl-row">
      <label><span>燈位 Position</span></label>
      <select id="ins-pos" onchange="setSelectedPosition(this.value)"></select>
    </div>
    <div class="ctrl-row">
      <label><span>沿燈桿左右 X (m)</span><span id="ins-x-lbl">0.0m</span></label>
      <input type="range" id="ins-x" min="-6.5" max="6.5" step="0.2" oninput="setSelectedX(parseFloat(this.value))" />
    </div>
    <div class="ctrl-row">
      <label><span>濾色片 Gel 色票</span><span id="ins-gel-lbl">R02</span></label>
      <div class="swatches" id="gel-swatches"></div>
    </div>
    <button class="warn" style="width:100%;margin-top:4px;" onclick="deleteSelectedFixture()">🗑 刪除這盞燈 (<kbd>Del</kbd>)</button>
  </div>

  <div class="sec-title">交付給技術人員（免伺服器）</div>
  <button class="primary" onclick="compileAndDownloadZip()">📦 一鍵產出技術交付包 (.zip)</button>
  <div class="btn-row" style="margin-top:6px;">
    <button onclick="openFocusChart()">🎯 檢視對焦圖</button>
    <button onclick="downloadDirectorJson()">💾 匯出設計檔</button>
  </div>
</div>

<div id="cue-banner" class="panel"></div>

<div id="copilot-bar" class="panel">
  <span style="font-size:12px;font-weight:700;color:#38bdf8;white-space:nowrap;">🤖 AI 調光助手</span>
  <input id="copilot-input" type="text" placeholder="試試：整體壓暗30% / 給阿海加冷藍逆光 / 天幕改夕陽橘 / 開啟閃電" />
  <button onclick="runCopilot()">執行</button>
  <button onclick="undoLast()" title="Ctrl+Z">↩ 復原</button>
</div>

<script type="importmap">
{{
  "imports": {{
    "three": "https://unpkg.com/three@0.164.1/build/three.module.js",
    "three/addons/": "https://unpkg.com/three@0.164.1/examples/jsm/"
  }}
}}
</script>
<script type="module">
import * as THREE from 'three';
import {{ OrbitControls }} from 'three/addons/controls/OrbitControls.js';

const DATA = {data_blob};
const GELS = [
  {{ code: 'R02', hex: '#ffdfb0' }},
  {{ code: 'L201', hex: '#b7d8ff' }},
  {{ code: 'R21', hex: '#f97316' }},
  {{ code: 'R80', hex: '#2563eb' }},
  {{ code: 'R26', hex: '#ef4444' }},
  {{ code: 'R124', hex: '#16a34a' }},
  {{ code: 'R54', hex: '#c084fc' }},
  {{ code: 'N/C', hex: '#fff7ed' }}
];

const MODEL_PRESETS = {{
  s4_26: {{ model: 'ETC Source Four Leko 26°', wattage: 750, weightKg: 7.0, beamAngleDeg: 26, gelFrameSize: '5吋', dmxFootprint: 1 }},
  moving_spot_16ch: {{ model: 'Moving Head Spot 300W (16CH 外租)', wattage: 350, weightKg: 16.0, beamAngleDeg: 18, gelFrameSize: '內建色輪', dmxFootprint: 16 }},
  led_wash_12ch: {{ model: 'LED Wash Moving Head (12CH 外租)', wattage: 250, weightKg: 10.5, beamAngleDeg: 32, gelFrameSize: 'RGBW', dmxFootprint: 12 }}
}};

let activeCueIdx = 0;
let selectedCh = null;
let interactionMode = 'browse';
let isBlackout = false;
let showCones = true;
const undoStack = [];

function pushUndo() {{
  undoStack.push(JSON.stringify({{ plot: DATA.plot, cues: DATA.cues }}));
  if (undoStack.length > 20) undoStack.shift();
}}

function showToast(msg, ms = 3500) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  clearTimeout(el._t);
  el._t = setTimeout(() => el.style.display = 'none', ms);
}}

// Procedural Gobo Textures
const goboCache = {{}};
function getGoboTexture(code) {{
  if (!code) return null;
  if (goboCache[code]) return goboCache[code];
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 256;
  const ctx = cv.getContext('2d');
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, 256, 256);
  ctx.fillStyle = '#fff';
  if (code === 'WINDOW') {{
    ctx.fillRect(48, 40, 72, 82); ctx.fillRect(136, 40, 72, 82);
    ctx.fillRect(48, 134, 72, 82); ctx.fillRect(136, 134, 72, 82);
  }} else if (code === 'FOLIAGE') {{
    for (let i = 0; i < 36; i++) {{
      ctx.beginPath();
      const x = 40 + ((i * 73) % 176), y = 40 + ((i * 137) % 176);
      ctx.ellipse(x, y, 16, 8, (i * 0.7), 0, Math.PI * 2);
      ctx.fill();
    }}
  }} else if (code === 'WAVES') {{
    ctx.lineWidth = 10; ctx.strokeStyle = '#fff';
    for (let y = 48; y <= 208; y += 32) {{
      ctx.beginPath();
      for (let x = 24; x <= 232; x += 8) ctx.lineTo(x, y + Math.sin(x * 0.08) * 10);
      ctx.stroke();
    }}
  }} else if (code === 'STARS') {{
    for (let i = 0; i < 48; i++) {{
      ctx.beginPath();
      ctx.arc(32 + ((i * 97) % 192), 32 + ((i * 53) % 192), (i % 3) + 2, 0, Math.PI * 2);
      ctx.fill();
    }}
  }} else if (code === 'BREAKUP') {{
    for (let i = 0; i < 28; i++) {{
      ctx.beginPath();
      ctx.arc(40 + ((i * 67) % 176), 40 + ((i * 113) % 176), 10 + (i % 8), 0, Math.PI * 2);
      ctx.fill();
    }}
  }}
  const tex = new THREE.CanvasTexture(cv);
  goboCache[code] = tex;
  return tex;
}}

// Three.js Setup
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x090b10);
const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 150);
camera.position.set(0, 5.5, 16);
const renderer = new THREE.WebGLRenderer({{ antialias: true }});
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
document.getElementById('canvas-container').appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 1.5, -3);
controls.update();

window.setCam = (x, y, z, tx, ty, tz) => {{
  camera.position.set(x, y, z);
  controls.target.set(tx, ty, tz);
  controls.update();
}};

const ambLight = new THREE.AmbientLight(0xffffff, 0.25);
scene.add(ambLight);

const cycMat = new THREE.MeshStandardMaterial({{ color: 0x3b6998, emissive: 0x102030, roughness: 0.9 }});
const prosMat = new THREE.MeshStandardMaterial({{ color: 0x1e222b, roughness: 0.9 }});
const stageWorldGroup = new THREE.Group();
scene.add(stageWorldGroup);
let floor = null;
let posMap = {{}};

const fixtureRig = {{}};
const fixturesGroup = new THREE.Group();
const conesGroup = new THREE.Group();
scene.add(fixturesGroup, conesGroup);
const pickables = [];

function rebuildStageForVenue(v) {{
  DATA.venue = v;
  posMap = Object.fromEntries(v.positions.map(p => [p.id, p]));
  stageWorldGroup.clear();

  const sw = v.stage.stageWidthM || 20.0;
  const sd = v.stage.stageDepthM || 10.0;
  const pw = v.stage.prosceniumWidthM || 12.0;
  const ph = v.stage.prosceniumHeightM || 6.5;
  const gh = v.stage.gridHeightM || 10.0;
  const cycZ = v.stage.cycZ ?? -(sd - 0.7);
  const cycW = v.stage.cycWidthM || Math.min(pw, 12.0);
  const cycH = v.stage.cycHeightM || Math.min(gh - 0.5, 7.0);

  floor = new THREE.Mesh(
    new THREE.BoxGeometry(sw, 0.6, sd),
    new THREE.MeshStandardMaterial({{ color: 0x26201b, roughness: 0.85 }})
  );
  floor.position.set(0, -0.3, -sd / 2);
  floor.receiveShadow = true;
  stageWorldGroup.add(floor);

  const cyc = new THREE.Mesh(new THREE.PlaneGeometry(cycW, cycH), cycMat);
  cyc.position.set(0, cycH / 2, cycZ);
  stageWorldGroup.add(cyc);

  if (sw > pw + 0.5) {{
    const sideW = (sw - pw) / 2;
    [
      [sideW, gh, 0.45, pw / 2 + sideW / 2, gh / 2, 0],
      [sideW, gh, 0.45, -(pw / 2 + sideW / 2), gh / 2, 0],
      [pw, Math.max(0.5, gh - ph), 0.45, 0, ph + Math.max(0.5, gh - ph) / 2, 0]
    ].forEach(b => {{
      const m = new THREE.Mesh(new THREE.BoxGeometry(b[0], b[1], b[2]), prosMat);
      m.position.set(b[3], b[4], b[5]);
      stageWorldGroup.add(m);
    }});
  }}

  const gSize = Math.ceil(Math.max(sw, sd));
  const grid = new THREE.GridHelper(gSize, gSize, 0x334155, 0x1e293b);
  grid.position.set(0, 0.01, -sd / 2);
  stageWorldGroup.add(grid);

  v.positions.forEach(p => {{
    if (p.type === 'electric_batten' || p.type === 'foh_catwalk') {{
      const bar = new THREE.Mesh(
        new THREE.CylinderGeometry(0.04, 0.04, p.lengthM, 8),
        new THREE.MeshStandardMaterial({{ color: 0xf59e0b }})
      );
      bar.rotation.z = Math.PI / 2;
      bar.position.set(0, p.y, p.z);
      stageWorldGroup.add(bar);
    }}
  }});

  document.getElementById('venue-name-lbl').textContent = v.venueName;
  const posSel = document.getElementById('ins-pos');
  if (posSel) {{
    posSel.innerHTML = '';
    v.positions.forEach(p => {{
      const opt = document.createElement('option');
      opt.value = p.id; opt.textContent = `${{p.id}} — ${{p.name}}`;
      posSel.appendChild(opt);
    }});
  }}

  // Re-map existing fixtures onto valid positions in the new venue
  const barIds = v.positions.map(p => p.id);
  const electrics = v.positions.filter(p => p.type === 'electric_batten');
  const fohs = v.positions.filter(p => p.type === 'foh_catwalk');
  DATA.plot.fixtures.forEach(f => {{
    if (!posMap[f.positionId]) {{
      if (f.system === 'front_warm' || f.system === 'front_cool') {{
        f.positionId = (fohs[0] || v.positions[0]).id;
      }} else if (f.system === 'cyc') {{
        f.positionId = (electrics[electrics.length - 1] || v.positions[0]).id;
      }} else {{
        f.positionId = (electrics[0] || v.positions[0]).id;
      }}
    }}
    const p = posMap[f.positionId];
    f.y = p.y;
    f.z = p.z;
    f.x = Math.max(-(p.lengthM || 10) / 2, Math.min((p.lengthM || 10) / 2, f.x));
    if (typeof fixtureRig !== 'undefined' && fixtureRig[String(f.channel)]) {{
      rebuildConeGeometry(fixtureRig[String(f.channel)]);
    }}
  }});
}}

rebuildStageForVenue(DATA.venue);

const focusRing = new THREE.Mesh(
  new THREE.RingGeometry(0.28, 0.40, 24),
  new THREE.MeshBasicMaterial({{ color: 0xfbbf24, side: THREE.DoubleSide }})
);
focusRing.rotation.x = -Math.PI / 2;
focusRing.position.y = 0.03;
focusRing.visible = false;
scene.add(focusRing);

function createFixtureRig(f) {{
  const ch = String(f.channel);
  const isMH = f.fixtureId && (f.fixtureId.includes('moving') || f.fixtureId.includes('led_wash'));
  const housing = new THREE.Mesh(
    isMH ? new THREE.CylinderGeometry(0.16, 0.2, 0.42, 10) : new THREE.BoxGeometry(0.26, 0.26, 0.38),
    new THREE.MeshStandardMaterial({{ color: isMH ? 0x1e293b : 0x111827, emissive: new THREE.Color(f.gelHex), emissiveIntensity: 0.25 }})
  );
  housing.position.set(f.x, f.y, f.z);
  housing.lookAt(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  housing.userData = {{ channel: ch }};
  fixturesGroup.add(housing);
  pickables.push(housing);

  const angleRad = THREE.MathUtils.degToRad(Math.min(55, Math.max(5, f.beamAngleDeg * 0.6)));
  const spot = new THREE.SpotLight(new THREE.Color(f.gelHex), 0, 34, angleRad, 0.45, 1.2);
  spot.position.set(f.x, f.y, f.z);
  spot.target.position.set(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  if (f.gobo) spot.map = getGoboTexture(f.gobo);
  scene.add(spot, spot.target);

  const len = Math.max(2, Math.hypot(f.x - f.targetPos[0], f.y - f.targetPos[1], f.z - f.targetPos[2]));
  const r = Math.tan(angleRad) * len * 0.7;
  const coneGeo = new THREE.ConeGeometry(r, len, 16, 1, true);
  coneGeo.translate(0, -len / 2, 0);
  coneGeo.rotateX(-Math.PI / 2);
  const coneMat = new THREE.MeshBasicMaterial({{ color: f.gelHex, transparent: true, opacity: 0.0, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending }});
  const cone = new THREE.Mesh(coneGeo, coneMat);
  cone.position.set(f.x, f.y, f.z);
  cone.lookAt(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  cone.userData = {{ channel: ch }};
  conesGroup.add(cone);
  pickables.push(cone);

  fixtureRig[ch] = {{ spec: f, housing, spot, cone, currentLvl: 0, targetLvl: 0 }};
}}

function rebuildConeGeometry(rig) {{
  const f = rig.spec;
  const angleRad = THREE.MathUtils.degToRad(Math.min(55, Math.max(5, f.beamAngleDeg * 0.6)));
  rig.spot.angle = angleRad;
  const len = Math.max(2, Math.hypot(f.x - f.targetPos[0], f.y - f.targetPos[1], f.z - f.targetPos[2]));
  f.throwDistanceM = Number(len.toFixed(2));
  const r = Math.tan(angleRad) * len * 0.7;
  rig.cone.geometry.dispose();
  const geo = new THREE.ConeGeometry(r, len, 16, 1, true);
  geo.translate(0, -len / 2, 0);
  geo.rotateX(-Math.PI / 2);
  rig.cone.geometry = geo;
  rig.cone.position.set(f.x, f.y, f.z);
  rig.cone.lookAt(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  rig.housing.position.set(f.x, f.y, f.z);
  rig.housing.lookAt(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
  rig.spot.position.set(f.x, f.y, f.z);
  rig.spot.target.position.set(f.targetPos[0], f.targetPos[1], f.targetPos[2]);
}}

DATA.plot.fixtures.forEach(createFixtureRig);

const actorMeshes = {{}};
DATA.blocking.characters.forEach(c => {{
  const grp = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.25, c.height - 0.3, 12), new THREE.MeshStandardMaterial({{ color: c.color }}));
  body.position.y = (c.height - 0.3) / 2;
  body.castShadow = true;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.15, 12, 12), new THREE.MeshStandardMaterial({{ color: 0xfde68a }}));
  head.position.y = c.height - 0.15;
  grp.add(body, head);
  grp.visible = false;
  scene.add(grp);
  actorMeshes[c.name] = grp;
}});
const propsGroup = new THREE.Group();
scene.add(propsGroup);

const posSelect = document.getElementById('ins-pos');
DATA.venue.positions.forEach(p => {{
  const opt = document.createElement('option');
  opt.value = p.id; opt.textContent = `${{p.id}} — ${{p.name}}`;
  posSelect.appendChild(opt);
}});

const fsSelect = document.getElementById('fs-target');
fsSelect.innerHTML = '<option value="">(不鎖定)</option>' +
  DATA.blocking.characters.map(c => `<option value="${{c.name}}">${{c.name}}</option>`).join('');

const swatchesEl = document.getElementById('gel-swatches');
GELS.forEach(g => {{
  const s = document.createElement('div');
  s.className = 'swatch';
  s.style.background = g.hex;
  s.textContent = g.code;
  s.onclick = () => setSelectedGel(g.code, g.hex);
  swatchesEl.appendChild(s);
}});

function updateStats() {{
  const rentals = DATA.plot.fixtures.filter(f => f.fixtureId && (f.fixtureId.includes('moving') || f.fixtureId.includes('led_wash'))).length;
  document.getElementById('rig-stats').textContent = `燈具：${{DATA.plot.fixtures.length}} 盞 (外租電腦燈：${{rentals}})`;
}}

function selectFixture(ch) {{
  selectedCh = ch ? String(ch) : null;
  Object.entries(fixtureRig).forEach(([k, rig]) => {{
    rig.housing.material.emissiveIntensity = (k === selectedCh) ? 1.2 : 0.25;
    rig.housing.scale.setScalar(k === selectedCh ? 1.35 : 1.0);
  }});
  const emptyEl = document.getElementById('inspector-empty');
  const insEl = document.getElementById('inspector');
  if (!selectedCh || !fixtureRig[selectedCh]) {{
    emptyEl.style.display = 'block';
    insEl.style.display = 'none';
    return;
  }}
  emptyEl.style.display = 'none';
  insEl.style.display = 'block';
  const f = fixtureRig[selectedCh].spec;
  const cue = DATA.cues.cues[activeCueIdx];
  const lvl = cue.channels[selectedCh] ?? 0;

  document.getElementById('ins-title').textContent = `Ch ${{f.channel}} — ${{f.model}} (${{f.purpose}})`;
  document.getElementById('ins-lvl').value = lvl;
  document.getElementById('ins-lvl-lbl').textContent = `${{lvl}}%`;
  document.getElementById('ins-beam').value = f.beamAngleDeg;
  document.getElementById('ins-beam-lbl').textContent = `${{f.beamAngleDeg}}°`;
  document.getElementById('ins-gobo').value = f.gobo || '';
  document.getElementById('ins-pos').value = f.positionId;
  document.getElementById('ins-x').value = f.x;
  document.getElementById('ins-x-lbl').textContent = `${{f.x.toFixed(1)}}m`;
  document.getElementById('ins-gel-lbl').textContent = f.gel;
  document.querySelectorAll('.swatch').forEach(el => el.classList.toggle('active', el.textContent === f.gel));
}}

window.setSelectedIntensity = (val) => {{
  if (!selectedCh) return;
  val = Math.max(0, Math.min(100, val));
  DATA.cues.cues[activeCueIdx].channels[selectedCh] = val;
  document.getElementById('ins-lvl').value = val;
  document.getElementById('ins-lvl-lbl').textContent = `${{val}}%`;
  if (!isBlackout && fixtureRig[selectedCh]) fixtureRig[selectedCh].targetLvl = val / 100.0;
}};

window.setSelectedBeam = (deg) => {{
  if (!selectedCh || !fixtureRig[selectedCh]) return;
  fixtureRig[selectedCh].spec.beamAngleDeg = deg;
  document.getElementById('ins-beam-lbl').textContent = `${{deg}}°`;
  rebuildConeGeometry(fixtureRig[selectedCh]);
}};

window.setSelectedGobo = (code) => {{
  if (!selectedCh || !fixtureRig[selectedCh]) return;
  const rig = fixtureRig[selectedCh];
  rig.spec.gobo = code;
  rig.spot.map = getGoboTexture(code);
  rig.spot.needsUpdate = true;
  showToast(code ? `Ch ${{selectedCh}} 已套用 Gobo：${{code}}` : `Ch ${{selectedCh}} 已移除 Gobo`);
}};

window.setSelectedPosition = (posId) => {{
  if (!selectedCh || !fixtureRig[selectedCh] || !posMap[posId]) return;
  const p = posMap[posId];
  const rig = fixtureRig[selectedCh];
  rig.spec.positionId = posId;
  rig.spec.y = p.y;
  rig.spec.z = p.z;
  rebuildConeGeometry(rig);
}};

window.setSelectedX = (x) => {{
  if (!selectedCh || !fixtureRig[selectedCh]) return;
  const rig = fixtureRig[selectedCh];
  rig.spec.x = x;
  document.getElementById('ins-x-lbl').textContent = `${{x.toFixed(1)}}m`;
  rebuildConeGeometry(rig);
}};

window.setSelectedGel = (code, hex) => {{
  if (!selectedCh || !fixtureRig[selectedCh]) return;
  const rig = fixtureRig[selectedCh];
  rig.spec.gel = code;
  rig.spec.gelHex = hex;
  rig.spot.color.set(hex);
  rig.cone.material.color.set(hex);
  rig.housing.material.emissive.set(hex);
  document.getElementById('ins-gel-lbl').textContent = code;
  document.querySelectorAll('.swatch').forEach(el => el.classList.toggle('active', el.textContent === code));
}};

window.deleteSelectedFixture = () => {{
  if (!selectedCh || !fixtureRig[selectedCh]) return;
  pushUndo();
  const rig = fixtureRig[selectedCh];
  fixturesGroup.remove(rig.housing);
  conesGroup.remove(rig.cone);
  scene.remove(rig.spot, rig.spot.target);
  delete fixtureRig[selectedCh];
  DATA.plot.fixtures = DATA.plot.fixtures.filter(f => String(f.channel) !== selectedCh);
  DATA.cues.cues.forEach(c => delete c.channels[selectedCh]);
  showToast(`已刪除 Ch ${{selectedCh}}`);
  selectFixture(null);
  // Venue Switcher, Excel Template Importer & Quick 30s Wizard
window.openVenueModal = () => {{
  const listEl = document.getElementById('vtab-0');
  listEl.innerHTML = '';
  (DATA.venuesLib || [DATA.venue]).forEach(v => {{
    const card = document.createElement('div');
    card.className = 'venue-card';
    const isCur = v.venueId === DATA.venue.venueId;
    card.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <b style="color:#fff;font-size:13px;">${{v.venueName}}</b>
        <span style="font-size:11px;color:${{isCur ? '#34d399' : '#38bdf8'}};">${{isCur ? '● 目前使用' : '點擊切換'}}</span>
      </div>
      <div style="font-size:11.5px;color:#94a3b8;margin-top:4px;">
        舞台 ${{v.stage.stageWidthM}}m × ${{v.stage.stageDepthM}}m | 燈位 ${{v.positions.length}} 處 | 迴路 ${{v.dimmers.totalDimmers}} 路 | 庫存 ${{v.inventory.length}} 種燈具
      </div>`;
    card.onclick = () => {{
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`🏛 已切換場館：${{v.venueName}}`);
    }};
    listEl.appendChild(card);
  }});
  document.getElementById('venue-modal-bg').style.display = 'flex';
}};

window.closeVenueModal = () => {{ document.getElementById('venue-modal-bg').style.display = 'none'; }};

window.switchVenueTab = (idx) => {{
  [0, 1, 2].forEach(i => {{
    document.getElementById(`vtab-${{i}}`).style.display = (i === idx) ? 'block' : 'none';
    document.querySelectorAll('#venue-modal .tab-btn')[i].classList.toggle('active', i === idx);
  }});
}};

window.downloadVenueTemplateXlsx = () => {{
  if (typeof XLSX === 'undefined') {{ showToast('⚠️ XLSX 套件尚未載入'); return; }}
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['欄位', '數值', '說明'],
    ['場館名稱', '範例演藝廳', '顯示於圖表標題'],
    ['鏡框寬(m)', 12.0, '舞台開口寬度'],
    ['鏡框高(m)', 6.5, '舞台開口高度'],
    ['舞台總寬(m)', 22.0, '含左右側台寬度'],
    ['舞台總深(m)', 10.0, '鏡框線 PL 至後牆深度'],
    ['單迴路上限(W)', 2000, '一般為 2000W 或 3300W']
  ]), '1_舞台基本尺寸');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈位ID', '名稱', '類型(foh_catwalk/electric_batten/side_boom)', '距PL距離Z(m,+觀眾/-舞台)', '高度Y(m)', '桿長(m)', '最大載重(kg)', '起始迴路', '結束迴路'],
    ['CW1', '第一貓道', 'foh_catwalk', 7.5, 7.6, 13.0, 500, 97, 108],
    ['LX1', '第一道燈桿', 'electric_batten', -1.5, 6.5, 14.0, 500, 1, 15],
    ['LX2', '第二道燈桿', 'electric_batten', -4.0, 6.5, 14.0, 500, 16, 30],
    ['LX3', '第三道燈桿', 'electric_batten', -6.8, 6.5, 14.0, 500, 31, 45]
  ]), '2_燈位與迴路');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈具ID', '型號', '類型(profile/fresnel/par/cyc)', '瓦數(W)', '光束角(度)', '重量(kg)', 'DMX頻道數', '色夾尺寸', '館內數量'],
    ['s4_26', 'ETC Source Four 26°', 'profile', 750, 26, 7.0, 1, '5吋', 16],
    ['fresnel_1k', 'Fresnel 1000W', 'fresnel', 1000, 35, 6.0, 1, '6吋', 20],
    ['par64_n', 'PAR 64 N 1000W', 'par', 1000, 18, 4.0, 1, '8吋', 24]
  ]), '3_燈具庫存');
  XLSX.writeFile(wb, 'StageLight_場館規格範本.xlsx');
  showToast('📥 已下載 StageLight_場館規格範本.xlsx');
}};

window.handleVenueFile = async (file) => {{
  if (!file) return;
  try {{
    if (file.name.endsWith('.json')) {{
      const v = JSON.parse(await file.text());
      if (!v.positions || !v.stage) throw new Error('JSON 缺少 stage 或 positions');
      DATA.venuesLib.push(v);
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`✅ 已匯入 JSON 場館：${{v.venueName}}`);
    }} else {{
      const buf = await file.arrayBuffer();
      const wb = XLSX.read(buf, {{ type: 'array' }});
      const s1 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], {{ header: 1 }});
      const s2 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[1]], {{ header: 1 }});
      const s3 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[2]], {{ header: 1 }});
      const cfg = Object.fromEntries(s1.slice(1).map(r => [r[0], r[1]]));
      const positions = s2.slice(1).filter(r => r[0]).map(r => {{
        const cStart = Number(r[7] || 1), cEnd = Number(r[8] || cStart);
        const circuits = [];
        for (let c = cStart; c <= cEnd; c++) circuits.push(c);
        return {{ id: String(r[0]), name: String(r[1] || r[0]), type: String(r[2] || 'electric_batten'), z: Number(r[3]), y: Number(r[4]), lengthM: Number(r[5] || 12), maxLoadKg: Number(r[6] || 500), circuits }};
      }});
      const inventory = s3.slice(1).filter(r => r[0]).map(r => ({{
        id: String(r[0]), model: String(r[1]), category: String(r[2] || 'profile'), wattage: Number(r[3] || 750),
        beamAngleDeg: Number(r[4] || 26), weightKg: Number(r[5] || 7), dmxChannels: Number(r[6] || 1),
        gelFrameSize: String(r[7] || ''), totalQty: Number(r[8] || 10)
      }}));
      const newVenue = {{
        venueId: 'custom_' + Date.now(), venueName: String(cfg['場館名稱'] || file.name),
        stage: {{ prosceniumWidthM: Number(cfg['鏡框寬(m)'] || 12), prosceniumHeightM: Number(cfg['鏡框高(m)'] || 6.5), stageWidthM: Number(cfg['舞台總寬(m)'] || 22), stageDepthM: Number(cfg['舞台總深(m)'] || 10), gridHeightM: 12.0 }},
        dimmers: {{ maxWattagePerDimmer: Number(cfg['單迴路上限(W)'] || 2000), totalDimmers: 120 }},
        positions, inventory
      }};
      DATA.venuesLib.push(newVenue);
      rebuildStageForVenue(newVenue);
      closeVenueModal();
      showToast(`✅ 已匯入 Excel 場館：${{newVenue.venueName}} (${{positions.length}} 燈位)`);
    }}
  }} catch (err) {{
    showToast('⚠️ 場館檔案解析失敗：' + err.message, 4500);
  }}
}};

const dz = document.getElementById('venue-dropzone');
dz.addEventListener('dragover', (e) => {{ e.preventDefault(); dz.style.borderColor = '#38bdf8'; }});
dz.addEventListener('dragleave', () => {{ dz.style.borderColor = '#475569'; }});
dz.addEventListener('drop', (e) => {{ e.preventDefault(); dz.style.borderColor = '#475569'; if (e.dataTransfer.files[0]) handleVenueFile(e.dataTransfer.files[0]); }});

window.applyQuickVenueWizard = () => {{
  const name = document.getElementById('wiz-name').value.trim() || '自訂演藝廳';
  const pw = Number(document.getElementById('wiz-w').value) || 12;
  const sd = Number(document.getElementById('wiz-d').value) || 10;
  const bars = Math.max(1, Math.min(8, Number(document.getElementById('wiz-bars').value) || 4));
  const h = Number(document.getElementById('wiz-h').value) || 6.5;
  const hasCw = document.getElementById('wiz-cw').checked;
  const positions = [];
  let circ = 1;
  if (hasCw) {{
    positions.push({{ id: 'CW1', name: '第一貓道', type: 'foh_catwalk', x: 0, z: 6.5, y: h + 1.0, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 97 + i) }});
    positions.push({{ id: 'CW2', name: '第二貓道', type: 'foh_catwalk', x: 0, z: 12.0, y: h + 1.5, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 109 + i) }});
  }}
  for (let i = 0; i < bars; i++) {{
    const z = Number((-1.2 - (i * (sd - 2.2) / Math.max(1, bars - 1))).toFixed(2));
    positions.push({{ id: `LX${{i + 1}}`, name: `第 ${{i + 1}} 道燈光桿`, type: 'electric_batten', x: 0, z, y: h, lengthM: pw + 2, maxLoadKg: 500, circuits: Array.from({{length: 15}}, () => circ++) }});
  }}
  const wizVenue = {{
    venueId: 'wizard_' + Date.now(), venueName: name,
    stage: {{ prosceniumWidthM: pw, prosceniumHeightM: 6.5, stageWidthM: pw + 8, stageDepthM: sd, gridHeightM: h + 4, cycZ: -(sd - 0.6), cycWidthM: pw, cycHeightM: 6.5 }},
    dimmers: {{ maxWattagePerDimmer: 2000, totalDimmers: 120 }},
    positions,
    inventory: JSON.parse(JSON.stringify(DATA.venue.inventory))
  }};
  DATA.venuesLib.push(wizVenue);
  rebuildStageForVenue(wizVenue);
  closeVenueModal();
  showToast(`✨ 已建立快速場館：${{name}} (${{pw}}m × ${{sd}}m, ${{bars}} 燈桿)`);
}};

updateStats();
}};

window.updateCueProp = (key, val) => {{
  const cue = DATA.cues.cues[activeCueIdx];
  cue[key] = val;
  if (key === 'cycColor') {{
    document.getElementById('cyc-hex-lbl').textContent = val;
    cycMat.color.set(val);
    cycMat.emissive.set(val).multiplyScalar(0.35);
  }} else if (key === 'ambientLevel') {{
    document.getElementById('amb-lbl').textContent = val.toFixed(2);
    if (!isBlackout) ambLight.intensity = val;
  }} else if (key === 'fadeInSec') {{
    document.getElementById('fade-lbl').textContent = `${{val.toFixed(1)}}s`;
  }} else if (key === 'followSpotTarget') {{
    applyCue(activeCueIdx);
  }}
}};

window.toggleMode = (mode) => {{
  interactionMode = (interactionMode === mode) ? 'browse' : mode;
  const pill = document.getElementById('mode-pill');
  pill.className = '';
  document.getElementById('btn-focus').classList.toggle('active', interactionMode === 'focus');
  document.getElementById('btn-add').classList.toggle('active', interactionMode === 'add');
  if (interactionMode === 'focus') {{
    if (!selectedCh) {{ showToast('請先點選一盞燈具，再開啟對焦模式'); interactionMode = 'browse'; return; }}
    pill.textContent = '🎯 點擊舞台對焦'; pill.classList.add('focus');
  }} else if (interactionMode === 'add') {{
    pill.textContent = '➕ 點擊舞台新增燈具'; pill.classList.add('add');
  }} else {{
    pill.textContent = '瀏覽模式';
    focusRing.visible = false;
  }}
}};

window.toggleBlackout = () => {{
  isBlackout = !isBlackout;
  document.getElementById('btn-blackout').classList.toggle('warn', isBlackout);
  const pill = document.getElementById('mode-pill');
  if (isBlackout) {{
    pill.textContent = '🌑 BLACKOUT'; pill.className = 'blackout';
    ambLight.intensity = 0.01;
    Object.values(fixtureRig).forEach(r => r.targetLvl = 0);
  }} else {{
    pill.textContent = '瀏覽模式'; pill.className = '';
    applyCue(activeCueIdx);
  }}
}};

window.toggleCones = () => {{ showCones = !showCones; conesGroup.visible = showCones; }};

const cueListEl = document.getElementById('cue-list');
DATA.cues.cues.forEach((c, i) => {{
  const btn = document.createElement('button');
  btn.className = 'cue-btn';
  btn.textContent = `${{c.cueId}} — ${{c.scene}}`;
  btn.onclick = () => applyCue(i);
  cueListEl.appendChild(btn);
}});

function applyCue(idx) {{
  activeCueIdx = Math.max(0, Math.min(DATA.cues.cues.length - 1, idx));
  const cue = DATA.cues.cues[activeCueIdx];
  const bcue = DATA.blocking.cues[activeCueIdx];
  document.querySelectorAll('.cue-btn').forEach((b, i) => b.classList.toggle('active', i === activeCueIdx));

  document.getElementById('cyc-color').value = cue.cycColor;
  document.getElementById('cyc-hex-lbl').textContent = cue.cycColor;
  document.getElementById('amb-slider').value = cue.ambientLevel;
  document.getElementById('amb-lbl').textContent = cue.ambientLevel.toFixed(2);
  document.getElementById('fade-slider').value = cue.fadeInSec;
  document.getElementById('fade-lbl').textContent = `${{cue.fadeInSec.toFixed(1)}}s`;
  document.getElementById('cue-fx').value = cue.fx || 'none';
  document.getElementById('fs-target').value = cue.followSpotTarget || '';

  if (!isBlackout) {{
    ambLight.intensity = cue.ambientLevel;
    cycMat.color.set(cue.cycColor);
    cycMat.emissive.set(cue.cycColor).multiplyScalar(0.35);
    Object.entries(fixtureRig).forEach(([ch, rig]) => {{
      rig.targetLvl = (cue.channels[ch] || 0) / 100.0;
      if (rig.spec.system === 'followspot' && cue.followSpotTarget) {{
        const a = bcue.actors.find(x => x.name === cue.followSpotTarget);
        if (a) {{
          rig.spec.targetPos = [a.x, 1.4, a.z];
          rebuildConeGeometry(rig);
        }}
      }}
    }});
  }}

  Object.values(actorMeshes).forEach(m => m.visible = false);
  bcue.actors.forEach(a => {{
    const m = actorMeshes[a.name];
    if (m) {{ m.visible = true; m.position.set(a.x, 0, a.z); m.rotation.y = a.facing || 0; }}
  }});
  propsGroup.clear();
  (bcue.props || []).forEach(p => {{
    const m = new THREE.Mesh(new THREE.BoxGeometry(p.w, p.h, p.d), new THREE.MeshStandardMaterial({{ color: p.color }}));
    m.position.set(p.x, p.h / 2, p.z);
    m.rotation.y = p.rotY || 0;
    m.castShadow = true; m.receiveShadow = true;
    propsGroup.add(m);
  }});

  document.getElementById('cue-banner').innerHTML = `
    <span class="tag">${{cue.cueId}}</span> <b>${{cue.scene}}</b> (Fade ${{cue.fadeInSec}}s | FX: ${{cue.fx || 'none'}})<br/>
    <span style="color:#94a3b8">${{cue.triggerLine}}</span>
  `;
  if (selectedCh) selectFixture(selectedCh);
}}

function addFixtureAt(posId, x, tx, tz, fxId, gelCode, gelHex, purpose) {{
  const maxCh = DATA.plot.fixtures.reduce((m, f) => Math.max(m, f.channel), 0);
  const newCh = maxCh + 1;
  const bar = posMap[posId] || posMap['LX1'];
  const preset = MODEL_PRESETS[fxId] || MODEL_PRESETS['s4_26'];
  const newFx = {{
    channel: newCh, unitNumber: 99, positionId: posId,
    x: Number(Math.max(-6.5, Math.min(6.5, x)).toFixed(2)), y: bar.y, z: bar.z,
    fixtureId: fxId, model: preset.model, wattage: preset.wattage, weightKg: preset.weightKg,
    beamAngleDeg: preset.beamAngleDeg, gelFrameSize: preset.gelFrameSize,
    purpose: purpose || `導演新增 Special (${{tx.toFixed(1)}}, ${{tz.toFixed(1)}})`,
    system: 'special', targetArea: 'CUSTOM',
    targetPos: [Number(tx.toFixed(2)), 1.4, Number(tz.toFixed(2))],
    throwDistanceM: 7.0, dimmer: 0, phase: 'R', dmxUniverse: 1, dmxAddress: 0,
    dmxFootprint: preset.dmxFootprint, gel: gelCode, gelHex: gelHex, gobo: '',
    isRental: fxId !== 's4_26'
  }};
  DATA.plot.fixtures.push(newFx);
  DATA.cues.cues[activeCueIdx].channels[String(newCh)] = 90;
  createFixtureRig(newFx);
  fixtureRig[String(newCh)].targetLvl = 0.90;
  selectFixture(newCh);
  // Venue Switcher, Excel Template Importer & Quick 30s Wizard
window.openVenueModal = () => {{
  const listEl = document.getElementById('vtab-0');
  listEl.innerHTML = '';
  (DATA.venuesLib || [DATA.venue]).forEach(v => {{
    const card = document.createElement('div');
    card.className = 'venue-card';
    const isCur = v.venueId === DATA.venue.venueId;
    card.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <b style="color:#fff;font-size:13px;">${{v.venueName}}</b>
        <span style="font-size:11px;color:${{isCur ? '#34d399' : '#38bdf8'}};">${{isCur ? '● 目前使用' : '點擊切換'}}</span>
      </div>
      <div style="font-size:11.5px;color:#94a3b8;margin-top:4px;">
        舞台 ${{v.stage.stageWidthM}}m × ${{v.stage.stageDepthM}}m | 燈位 ${{v.positions.length}} 處 | 迴路 ${{v.dimmers.totalDimmers}} 路 | 庫存 ${{v.inventory.length}} 種燈具
      </div>`;
    card.onclick = () => {{
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`🏛 已切換場館：${{v.venueName}}`);
    }};
    listEl.appendChild(card);
  }});
  document.getElementById('venue-modal-bg').style.display = 'flex';
}};

window.closeVenueModal = () => {{ document.getElementById('venue-modal-bg').style.display = 'none'; }};

window.switchVenueTab = (idx) => {{
  [0, 1, 2].forEach(i => {{
    document.getElementById(`vtab-${{i}}`).style.display = (i === idx) ? 'block' : 'none';
    document.querySelectorAll('#venue-modal .tab-btn')[i].classList.toggle('active', i === idx);
  }});
}};

window.downloadVenueTemplateXlsx = () => {{
  if (typeof XLSX === 'undefined') {{ showToast('⚠️ XLSX 套件尚未載入'); return; }}
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['欄位', '數值', '說明'],
    ['場館名稱', '範例演藝廳', '顯示於圖表標題'],
    ['鏡框寬(m)', 12.0, '舞台開口寬度'],
    ['鏡框高(m)', 6.5, '舞台開口高度'],
    ['舞台總寬(m)', 22.0, '含左右側台寬度'],
    ['舞台總深(m)', 10.0, '鏡框線 PL 至後牆深度'],
    ['單迴路上限(W)', 2000, '一般為 2000W 或 3300W']
  ]), '1_舞台基本尺寸');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈位ID', '名稱', '類型(foh_catwalk/electric_batten/side_boom)', '距PL距離Z(m,+觀眾/-舞台)', '高度Y(m)', '桿長(m)', '最大載重(kg)', '起始迴路', '結束迴路'],
    ['CW1', '第一貓道', 'foh_catwalk', 7.5, 7.6, 13.0, 500, 97, 108],
    ['LX1', '第一道燈桿', 'electric_batten', -1.5, 6.5, 14.0, 500, 1, 15],
    ['LX2', '第二道燈桿', 'electric_batten', -4.0, 6.5, 14.0, 500, 16, 30],
    ['LX3', '第三道燈桿', 'electric_batten', -6.8, 6.5, 14.0, 500, 31, 45]
  ]), '2_燈位與迴路');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈具ID', '型號', '類型(profile/fresnel/par/cyc)', '瓦數(W)', '光束角(度)', '重量(kg)', 'DMX頻道數', '色夾尺寸', '館內數量'],
    ['s4_26', 'ETC Source Four 26°', 'profile', 750, 26, 7.0, 1, '5吋', 16],
    ['fresnel_1k', 'Fresnel 1000W', 'fresnel', 1000, 35, 6.0, 1, '6吋', 20],
    ['par64_n', 'PAR 64 N 1000W', 'par', 1000, 18, 4.0, 1, '8吋', 24]
  ]), '3_燈具庫存');
  XLSX.writeFile(wb, 'StageLight_場館規格範本.xlsx');
  showToast('📥 已下載 StageLight_場館規格範本.xlsx');
}};

window.handleVenueFile = async (file) => {{
  if (!file) return;
  try {{
    if (file.name.endsWith('.json')) {{
      const v = JSON.parse(await file.text());
      if (!v.positions || !v.stage) throw new Error('JSON 缺少 stage 或 positions');
      DATA.venuesLib.push(v);
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`✅ 已匯入 JSON 場館：${{v.venueName}}`);
    }} else {{
      const buf = await file.arrayBuffer();
      const wb = XLSX.read(buf, {{ type: 'array' }});
      const s1 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], {{ header: 1 }});
      const s2 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[1]], {{ header: 1 }});
      const s3 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[2]], {{ header: 1 }});
      const cfg = Object.fromEntries(s1.slice(1).map(r => [r[0], r[1]]));
      const positions = s2.slice(1).filter(r => r[0]).map(r => {{
        const cStart = Number(r[7] || 1), cEnd = Number(r[8] || cStart);
        const circuits = [];
        for (let c = cStart; c <= cEnd; c++) circuits.push(c);
        return {{ id: String(r[0]), name: String(r[1] || r[0]), type: String(r[2] || 'electric_batten'), z: Number(r[3]), y: Number(r[4]), lengthM: Number(r[5] || 12), maxLoadKg: Number(r[6] || 500), circuits }};
      }});
      const inventory = s3.slice(1).filter(r => r[0]).map(r => ({{
        id: String(r[0]), model: String(r[1]), category: String(r[2] || 'profile'), wattage: Number(r[3] || 750),
        beamAngleDeg: Number(r[4] || 26), weightKg: Number(r[5] || 7), dmxChannels: Number(r[6] || 1),
        gelFrameSize: String(r[7] || ''), totalQty: Number(r[8] || 10)
      }}));
      const newVenue = {{
        venueId: 'custom_' + Date.now(), venueName: String(cfg['場館名稱'] || file.name),
        stage: {{ prosceniumWidthM: Number(cfg['鏡框寬(m)'] || 12), prosceniumHeightM: Number(cfg['鏡框高(m)'] || 6.5), stageWidthM: Number(cfg['舞台總寬(m)'] || 22), stageDepthM: Number(cfg['舞台總深(m)'] || 10), gridHeightM: 12.0 }},
        dimmers: {{ maxWattagePerDimmer: Number(cfg['單迴路上限(W)'] || 2000), totalDimmers: 120 }},
        positions, inventory
      }};
      DATA.venuesLib.push(newVenue);
      rebuildStageForVenue(newVenue);
      closeVenueModal();
      showToast(`✅ 已匯入 Excel 場館：${{newVenue.venueName}} (${{positions.length}} 燈位)`);
    }}
  }} catch (err) {{
    showToast('⚠️ 場館檔案解析失敗：' + err.message, 4500);
  }}
}};

const dz = document.getElementById('venue-dropzone');
dz.addEventListener('dragover', (e) => {{ e.preventDefault(); dz.style.borderColor = '#38bdf8'; }});
dz.addEventListener('dragleave', () => {{ dz.style.borderColor = '#475569'; }});
dz.addEventListener('drop', (e) => {{ e.preventDefault(); dz.style.borderColor = '#475569'; if (e.dataTransfer.files[0]) handleVenueFile(e.dataTransfer.files[0]); }});

window.applyQuickVenueWizard = () => {{
  const name = document.getElementById('wiz-name').value.trim() || '自訂演藝廳';
  const pw = Number(document.getElementById('wiz-w').value) || 12;
  const sd = Number(document.getElementById('wiz-d').value) || 10;
  const bars = Math.max(1, Math.min(8, Number(document.getElementById('wiz-bars').value) || 4));
  const h = Number(document.getElementById('wiz-h').value) || 6.5;
  const hasCw = document.getElementById('wiz-cw').checked;
  const positions = [];
  let circ = 1;
  if (hasCw) {{
    positions.push({{ id: 'CW1', name: '第一貓道', type: 'foh_catwalk', x: 0, z: 6.5, y: h + 1.0, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 97 + i) }});
    positions.push({{ id: 'CW2', name: '第二貓道', type: 'foh_catwalk', x: 0, z: 12.0, y: h + 1.5, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 109 + i) }});
  }}
  for (let i = 0; i < bars; i++) {{
    const z = Number((-1.2 - (i * (sd - 2.2) / Math.max(1, bars - 1))).toFixed(2));
    positions.push({{ id: `LX${{i + 1}}`, name: `第 ${{i + 1}} 道燈光桿`, type: 'electric_batten', x: 0, z, y: h, lengthM: pw + 2, maxLoadKg: 500, circuits: Array.from({{length: 15}}, () => circ++) }});
  }}
  const wizVenue = {{
    venueId: 'wizard_' + Date.now(), venueName: name,
    stage: {{ prosceniumWidthM: pw, prosceniumHeightM: 6.5, stageWidthM: pw + 8, stageDepthM: sd, gridHeightM: h + 4, cycZ: -(sd - 0.6), cycWidthM: pw, cycHeightM: 6.5 }},
    dimmers: {{ maxWattagePerDimmer: 2000, totalDimmers: 120 }},
    positions,
    inventory: JSON.parse(JSON.stringify(DATA.venue.inventory))
  }};
  DATA.venuesLib.push(wizVenue);
  rebuildStageForVenue(wizVenue);
  closeVenueModal();
  showToast(`✨ 已建立快速場館：${{name}} (${{pw}}m × ${{sd}}m, ${{bars}} 燈桿)`);
}};

updateStats();
  return newCh;
}}

// AI Director Copilot (Natural Language Parser + Undo)
window.undoLast = () => {{
  if (undoStack.length === 0) {{ showToast('沒有可復原的步驟'); return; }}
  const snap = JSON.parse(undoStack.pop());
  DATA.plot = snap.plot;
  DATA.cues = snap.cues;
  Object.values(fixtureRig).forEach(r => {{
    fixturesGroup.remove(r.housing); conesGroup.remove(r.cone); scene.remove(r.spot, r.spot.target);
  }});
  for (const k in fixtureRig) delete fixtureRig[k];
  pickables.length = 0;
  DATA.plot.fixtures.forEach(createFixtureRig);
  // Venue Switcher, Excel Template Importer & Quick 30s Wizard
window.openVenueModal = () => {{
  const listEl = document.getElementById('vtab-0');
  listEl.innerHTML = '';
  (DATA.venuesLib || [DATA.venue]).forEach(v => {{
    const card = document.createElement('div');
    card.className = 'venue-card';
    const isCur = v.venueId === DATA.venue.venueId;
    card.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <b style="color:#fff;font-size:13px;">${{v.venueName}}</b>
        <span style="font-size:11px;color:${{isCur ? '#34d399' : '#38bdf8'}};">${{isCur ? '● 目前使用' : '點擊切換'}}</span>
      </div>
      <div style="font-size:11.5px;color:#94a3b8;margin-top:4px;">
        舞台 ${{v.stage.stageWidthM}}m × ${{v.stage.stageDepthM}}m | 燈位 ${{v.positions.length}} 處 | 迴路 ${{v.dimmers.totalDimmers}} 路 | 庫存 ${{v.inventory.length}} 種燈具
      </div>`;
    card.onclick = () => {{
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`🏛 已切換場館：${{v.venueName}}`);
    }};
    listEl.appendChild(card);
  }});
  document.getElementById('venue-modal-bg').style.display = 'flex';
}};

window.closeVenueModal = () => {{ document.getElementById('venue-modal-bg').style.display = 'none'; }};

window.switchVenueTab = (idx) => {{
  [0, 1, 2].forEach(i => {{
    document.getElementById(`vtab-${{i}}`).style.display = (i === idx) ? 'block' : 'none';
    document.querySelectorAll('#venue-modal .tab-btn')[i].classList.toggle('active', i === idx);
  }});
}};

window.downloadVenueTemplateXlsx = () => {{
  if (typeof XLSX === 'undefined') {{ showToast('⚠️ XLSX 套件尚未載入'); return; }}
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['欄位', '數值', '說明'],
    ['場館名稱', '範例演藝廳', '顯示於圖表標題'],
    ['鏡框寬(m)', 12.0, '舞台開口寬度'],
    ['鏡框高(m)', 6.5, '舞台開口高度'],
    ['舞台總寬(m)', 22.0, '含左右側台寬度'],
    ['舞台總深(m)', 10.0, '鏡框線 PL 至後牆深度'],
    ['單迴路上限(W)', 2000, '一般為 2000W 或 3300W']
  ]), '1_舞台基本尺寸');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈位ID', '名稱', '類型(foh_catwalk/electric_batten/side_boom)', '距PL距離Z(m,+觀眾/-舞台)', '高度Y(m)', '桿長(m)', '最大載重(kg)', '起始迴路', '結束迴路'],
    ['CW1', '第一貓道', 'foh_catwalk', 7.5, 7.6, 13.0, 500, 97, 108],
    ['LX1', '第一道燈桿', 'electric_batten', -1.5, 6.5, 14.0, 500, 1, 15],
    ['LX2', '第二道燈桿', 'electric_batten', -4.0, 6.5, 14.0, 500, 16, 30],
    ['LX3', '第三道燈桿', 'electric_batten', -6.8, 6.5, 14.0, 500, 31, 45]
  ]), '2_燈位與迴路');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈具ID', '型號', '類型(profile/fresnel/par/cyc)', '瓦數(W)', '光束角(度)', '重量(kg)', 'DMX頻道數', '色夾尺寸', '館內數量'],
    ['s4_26', 'ETC Source Four 26°', 'profile', 750, 26, 7.0, 1, '5吋', 16],
    ['fresnel_1k', 'Fresnel 1000W', 'fresnel', 1000, 35, 6.0, 1, '6吋', 20],
    ['par64_n', 'PAR 64 N 1000W', 'par', 1000, 18, 4.0, 1, '8吋', 24]
  ]), '3_燈具庫存');
  XLSX.writeFile(wb, 'StageLight_場館規格範本.xlsx');
  showToast('📥 已下載 StageLight_場館規格範本.xlsx');
}};

window.handleVenueFile = async (file) => {{
  if (!file) return;
  try {{
    if (file.name.endsWith('.json')) {{
      const v = JSON.parse(await file.text());
      if (!v.positions || !v.stage) throw new Error('JSON 缺少 stage 或 positions');
      DATA.venuesLib.push(v);
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`✅ 已匯入 JSON 場館：${{v.venueName}}`);
    }} else {{
      const buf = await file.arrayBuffer();
      const wb = XLSX.read(buf, {{ type: 'array' }});
      const s1 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], {{ header: 1 }});
      const s2 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[1]], {{ header: 1 }});
      const s3 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[2]], {{ header: 1 }});
      const cfg = Object.fromEntries(s1.slice(1).map(r => [r[0], r[1]]));
      const positions = s2.slice(1).filter(r => r[0]).map(r => {{
        const cStart = Number(r[7] || 1), cEnd = Number(r[8] || cStart);
        const circuits = [];
        for (let c = cStart; c <= cEnd; c++) circuits.push(c);
        return {{ id: String(r[0]), name: String(r[1] || r[0]), type: String(r[2] || 'electric_batten'), z: Number(r[3]), y: Number(r[4]), lengthM: Number(r[5] || 12), maxLoadKg: Number(r[6] || 500), circuits }};
      }});
      const inventory = s3.slice(1).filter(r => r[0]).map(r => ({{
        id: String(r[0]), model: String(r[1]), category: String(r[2] || 'profile'), wattage: Number(r[3] || 750),
        beamAngleDeg: Number(r[4] || 26), weightKg: Number(r[5] || 7), dmxChannels: Number(r[6] || 1),
        gelFrameSize: String(r[7] || ''), totalQty: Number(r[8] || 10)
      }}));
      const newVenue = {{
        venueId: 'custom_' + Date.now(), venueName: String(cfg['場館名稱'] || file.name),
        stage: {{ prosceniumWidthM: Number(cfg['鏡框寬(m)'] || 12), prosceniumHeightM: Number(cfg['鏡框高(m)'] || 6.5), stageWidthM: Number(cfg['舞台總寬(m)'] || 22), stageDepthM: Number(cfg['舞台總深(m)'] || 10), gridHeightM: 12.0 }},
        dimmers: {{ maxWattagePerDimmer: Number(cfg['單迴路上限(W)'] || 2000), totalDimmers: 120 }},
        positions, inventory
      }};
      DATA.venuesLib.push(newVenue);
      rebuildStageForVenue(newVenue);
      closeVenueModal();
      showToast(`✅ 已匯入 Excel 場館：${{newVenue.venueName}} (${{positions.length}} 燈位)`);
    }}
  }} catch (err) {{
    showToast('⚠️ 場館檔案解析失敗：' + err.message, 4500);
  }}
}};

const dz = document.getElementById('venue-dropzone');
dz.addEventListener('dragover', (e) => {{ e.preventDefault(); dz.style.borderColor = '#38bdf8'; }});
dz.addEventListener('dragleave', () => {{ dz.style.borderColor = '#475569'; }});
dz.addEventListener('drop', (e) => {{ e.preventDefault(); dz.style.borderColor = '#475569'; if (e.dataTransfer.files[0]) handleVenueFile(e.dataTransfer.files[0]); }});

window.applyQuickVenueWizard = () => {{
  const name = document.getElementById('wiz-name').value.trim() || '自訂演藝廳';
  const pw = Number(document.getElementById('wiz-w').value) || 12;
  const sd = Number(document.getElementById('wiz-d').value) || 10;
  const bars = Math.max(1, Math.min(8, Number(document.getElementById('wiz-bars').value) || 4));
  const h = Number(document.getElementById('wiz-h').value) || 6.5;
  const hasCw = document.getElementById('wiz-cw').checked;
  const positions = [];
  let circ = 1;
  if (hasCw) {{
    positions.push({{ id: 'CW1', name: '第一貓道', type: 'foh_catwalk', x: 0, z: 6.5, y: h + 1.0, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 97 + i) }});
    positions.push({{ id: 'CW2', name: '第二貓道', type: 'foh_catwalk', x: 0, z: 12.0, y: h + 1.5, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 109 + i) }});
  }}
  for (let i = 0; i < bars; i++) {{
    const z = Number((-1.2 - (i * (sd - 2.2) / Math.max(1, bars - 1))).toFixed(2));
    positions.push({{ id: `LX${{i + 1}}`, name: `第 ${{i + 1}} 道燈光桿`, type: 'electric_batten', x: 0, z, y: h, lengthM: pw + 2, maxLoadKg: 500, circuits: Array.from({{length: 15}}, () => circ++) }});
  }}
  const wizVenue = {{
    venueId: 'wizard_' + Date.now(), venueName: name,
    stage: {{ prosceniumWidthM: pw, prosceniumHeightM: 6.5, stageWidthM: pw + 8, stageDepthM: sd, gridHeightM: h + 4, cycZ: -(sd - 0.6), cycWidthM: pw, cycHeightM: 6.5 }},
    dimmers: {{ maxWattagePerDimmer: 2000, totalDimmers: 120 }},
    positions,
    inventory: JSON.parse(JSON.stringify(DATA.venue.inventory))
  }};
  DATA.venuesLib.push(wizVenue);
  rebuildStageForVenue(wizVenue);
  closeVenueModal();
  showToast(`✨ 已建立快速場館：${{name}} (${{pw}}m × ${{sd}}m, ${{bars}} 燈桿)`);
}};

updateStats();
  applyCue(activeCueIdx);
  showToast('↩ 已復原上一步');
}};

window.runCopilot = () => {{
  const input = document.getElementById('copilot-input');
  const cmd = input.value.trim();
  if (!cmd) return;
  pushUndo();
  const cue = DATA.cues.cues[activeCueIdx];
  const bcue = DATA.blocking.cues[activeCueIdx];
  const logs = [];

  // 1. Global brightness adjustments
  const pctMatch = cmd.match(/(\d+)\s*%/);
  const pct = pctMatch ? parseInt(pctMatch[1]) : 25;
  if (cmd.includes('黑燈')) {{
    toggleBlackout();
    logs.push('切換黑燈');
  }} else if (cmd.includes('整體') || cmd.includes('全部')) {{
    const isDim = cmd.includes('壓暗') || cmd.includes('調暗') || cmd.includes('降');
    const isBright = cmd.includes('加亮') || cmd.includes('調亮') || cmd.includes('升');
    Object.keys(cue.channels).forEach(ch => {{
      const cur = cue.channels[ch] || 0;
      if (isDim) cue.channels[ch] = Math.max(0, Math.round(cur * (1 - pct / 100)));
      else if (isBright) cue.channels[ch] = Math.min(100, Math.round(cur * (1 + pct / 100)));
      else if (pctMatch) cue.channels[ch] = pct;
    }});
    logs.push(isDim ? `整體壓暗 ${{pct}}%` : (isBright ? `整體加亮 ${{pct}}%` : `整體設為 ${{pct}}%`));
  }}

  // 2. Specific channel intensity
  const chMatch = cmd.match(/ch\s*(\d+)/i);
  if (chMatch && pctMatch) {{
    const ch = chMatch[1];
    if (cue.channels[ch] !== undefined) {{
      cue.channels[ch] = Math.min(100, Math.max(0, parseInt(pctMatch[1])));
      logs.push(`Ch ${{ch}} 設為 ${{pctMatch[1]}}%`);
    }}
  }}

  // 3. CYC color
  if (cmd.includes('天幕')) {{
    const colorMap = [
      [['深海藍', '深藍', '夜藍'], '#1d4ed8'],
      [['藍', '海藍'], '#3b82f6'],
      [['夕陽', '橘', '黃昏'], '#ea580c'],
      [['金黃', '暖黃', '金'], '#f59e0b'],
      [['紫', '薰衣草'], '#9333ea'],
      [['紅'], '#dc2626'],
      [['綠'], '#16a34a'],
      [['暗', '黑'], '#090d16']
    ];
    for (const [kws, hex] of colorMap) {{
      if (kws.some(k => cmd.includes(k))) {{
        cue.cycColor = hex;
        logs.push(`天幕改為 ${{hex}}`);
        break;
      }}
    }}
  }}

  // 4. FX triggers
  if (cmd.includes('閃電')) {{ cue.fx = 'lightning'; logs.push('開啟閃電 FX'); }}
  else if (cmd.includes('海浪') || cmd.includes('呼吸')) {{ cue.fx = 'wave'; logs.push('開啟海浪呼吸 FX'); }}
  else if (cmd.includes('燭光') || cmd.includes('搖曳')) {{ cue.fx = 'flicker'; logs.push('開啟燭光搖曳 FX'); }}
  else if (cmd.includes('關閉效果') || cmd.includes('停止效果')) {{ cue.fx = 'none'; logs.push('關閉 FX'); }}

  // 5. Add light for character (e.g. 給阿海加一盞冷藍逆光)
  for (const c of DATA.blocking.characters) {{
    if (cmd.includes(c.name)) {{
      const actor = bcue.actors.find(a => a.name === c.name);
      if (cmd.includes('追蹤')) {{
        cue.followSpotTarget = c.name;
        logs.push(`追蹤燈鎖定 ${{c.name}}`);
      }} else if (actor) {{
        let gel = 'R02', hex = '#ffdfb0';
        if (cmd.includes('冷') || cmd.includes('藍')) {{ gel = 'R80'; hex = '#2563eb'; }}
        else if (cmd.includes('橘') || cmd.includes('夕陽')) {{ gel = 'R21'; hex = '#f97316'; }}
        else if (cmd.includes('紫')) {{ gel = 'R54'; hex = '#c084fc'; }}
        const posId = cmd.includes('逆光') ? 'LX4' : (cmd.includes('側光') ? 'BOX_L' : 'CW1');
        const newCh = addFixtureAt(posId, actor.x, actor.x, actor.z, 's4_26', gel, hex, `AI 為${{c.name}}加光`);
        logs.push(`為 ${{c.name}} 新增 Ch ${{newCh}} (${{posId}} / ${{gel}})`);
      }}
    }}
  }}

  if (logs.length === 0) {{
    showToast('沒完全聽懂，試試：「整體壓暗30%」、「給阿海加冷藍逆光」、「天幕改夕陽橘」');
  }} else {{
    applyCue(activeCueIdx);
    showToast('🤖 AI 已執行：' + logs.join('、'));
    input.value = '';
  }}
}};

document.getElementById('copilot-input').addEventListener('keydown', (e) => {{
  if (e.key === 'Enter') runCopilot();
}});

// Raycasting
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let downPos = {{ x: 0, y: 0 }};

renderer.domElement.addEventListener('pointerdown', (e) => {{ downPos = {{ x: e.clientX, y: e.clientY }}; }});
renderer.domElement.addEventListener('pointermove', (e) => {{
  if (interactionMode === 'browse') return;
  pointer.x = (e.clientX / innerWidth) * 2 - 1;
  pointer.y = -(e.clientY / innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObject(floor);
  if (hits.length > 0) {{
    focusRing.visible = true;
    focusRing.position.set(hits[0].point.x, 0.03, hits[0].point.z);
  }}
}});

renderer.domElement.addEventListener('pointerup', (e) => {{
  if (Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y) > 5) return;
  pointer.x = (e.clientX / innerWidth) * 2 - 1;
  pointer.y = -(e.clientY / innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);

  if (interactionMode === 'focus' && selectedCh && fixtureRig[selectedCh]) {{
    const hits = raycaster.intersectObject(floor);
    if (hits.length > 0) {{
      pushUndo();
      const p = hits[0].point;
      fixtureRig[selectedCh].spec.targetPos = [Number(p.x.toFixed(2)), 1.4, Number(p.z.toFixed(2))];
      rebuildConeGeometry(fixtureRig[selectedCh]);
      showToast(`Ch ${{selectedCh}} 已對焦至 (${{p.x.toFixed(1)}}, ${{p.z.toFixed(1)}})`);
      toggleMode('browse');
    }}
    return;
  }}

  if (interactionMode === 'add') {{
    const hits = raycaster.intersectObject(floor);
    if (hits.length > 0) {{
      pushUndo();
      const p = hits[0].point;
      const fxId = document.getElementById('add-fixture-type').value;
      const posId = p.z > -2.5 ? 'CW1' : (p.z > -4.5 ? 'LX1' : 'LX3');
      const newCh = addFixtureAt(posId, p.x, p.x, p.z, fxId, 'R02', '#ffdfb0', null);
      showToast(`已新增 Ch ${{newCh}} (${{fxId}}) 掛載於 ${{posId}}`);
      toggleMode('browse');
    }}
    return;
  }}

  const fxHits = raycaster.intersectObjects(pickables, false);
  if (fxHits.length > 0) {{
    selectFixture(fxHits[0].object.userData.channel);
  }}
}});

addEventListener('keydown', (e) => {{
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {{ e.preventDefault(); undoLast(); return; }}
  if (e.key === 'ArrowRight') applyCue(activeCueIdx + 1);
  else if (e.key === 'ArrowLeft') applyCue(activeCueIdx - 1);
  else if (e.key >= '1' && e.key <= '9') {{
    const idx = parseInt(e.key) - 1;
    if (idx < DATA.cues.cues.length) applyCue(idx);
  }}
  else if (e.key === 'ArrowUp' && selectedCh) {{
    e.preventDefault();
    const cur = DATA.cues.cues[activeCueIdx].channels[selectedCh] ?? 0;
    setSelectedIntensity(cur + (e.shiftKey ? 2 : 10));
  }}
  else if (e.key === 'ArrowDown' && selectedCh) {{
    e.preventDefault();
    const cur = DATA.cues.cues[activeCueIdx].channels[selectedCh] ?? 0;
    setSelectedIntensity(cur - (e.shiftKey ? 2 : 10));
  }}
  else if (e.key.toLowerCase() === 'f') toggleMode('focus');
  else if (e.key.toLowerCase() === 'n') toggleMode('add');
  else if (e.key.toLowerCase() === 'b') toggleBlackout();
  else if (e.key === 'Delete' || e.key === 'Backspace') deleteSelectedFixture();
}});

window.downloadDirectorJson = () => {{
  const payload = {{ projectTitle: DATA.blocking.projectTitle, blocking: DATA.blocking, plot: DATA.plot, cues: DATA.cues }};
  const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'director_design.json';
  a.click();
  showToast('已匯出 director_design.json');
}};

function compileClientSide() {{
  const invMap = Object.fromEntries(DATA.venue.inventory.map(x => [x.id, x]));
  const remaining = Object.fromEntries(DATA.venue.inventory.map(x => [x.id, x.totalQty]));
  const usedCircuits = Object.fromEntries(DATA.venue.positions.map(p => [p.id, []]));
  const unitCounters = {{}};
  let nextDmx = 21;
  let nextCh = 1;
  let cycCells = 0;
  const oldToNew = {{}};

  function allocCircuit(posId) {{
    const pos = posMap[posId];
    if (!pos) return null;
    for (const c of (pos.circuits || [])) {{
      if (!usedCircuits[posId].includes(c)) {{
        usedCircuits[posId].push(c);
        return c;
      }}
    }}
    return null;
  }}

  function allocDmx(fp) {{
    if (fp <= 0) return [0, 0];
    if (nextDmx < 21) nextDmx = 21;
    while ((nextDmx <= 160 && nextDmx + fp > 160) || nextDmx === 159 || nextDmx === 160) nextDmx = 161;
    const a = nextDmx;
    nextDmx += fp;
    return [1, a];
  }}

  const compiledFixtures = DATA.plot.fixtures.map(rf => {{
    const posId = posMap[rf.positionId] ? rf.positionId : 'LX1';
    const pos = posMap[posId];
    const fxId = invMap[rf.fixtureId] ? rf.fixtureId : 's4_26';
    const item = invMap[fxId];
    let isRental = false, watt = item.wattage, weight = item.weightKg, model = item.model;
    if (rf.system === 'cyc' && fxId === 'cyc_4cell') {{
      if (cycCells % 4 === 0) {{ isRental = (remaining[fxId] <= 0); if (!isRental) remaining[fxId]--; }}
      cycCells++;
      watt = 1000; weight = 4.5; model = 'CYC Light 1000W (單格)';
    }} else {{
      isRental = (remaining[fxId] <= 0);
      if (!isRental) remaining[fxId]--;
    }}

    let dimmer = allocCircuit(posId);
    if (dimmer === null) dimmer = allocCircuit((rf.x || 0) >= 0 ? 'BOOM_SL' : 'BOOM_SR') || 0;
    const fp = item.dmxChannels || 1;
    const [dmxU, dmxA] = allocDmx(fp);
    unitCounters[posId] = (unitCounters[posId] || 0) + 1;
    const newCh = nextCh++;
    oldToNew[String(rf.channel)] = String(newCh);

    const fxX = Number((rf.x || 0).toFixed(2));
    const tpos = (rf.targetPos || [0, 1.5, -2.5]).map(v => Number(Number(v).toFixed(2)));
    const throwD = Number(Math.hypot(fxX - tpos[0], pos.y - tpos[1], pos.z - tpos[2]).toFixed(2));
    const phase = dimmer > 0 ? ['R', 'S', 'T'][(dimmer - 1) % 3] : 'R';

    return {{
      channel: newCh, unitNumber: unitCounters[posId], positionId: posId,
      x: fxX, y: pos.y, z: pos.z, fixtureId: fxId, model, wattage: watt, weightKg: weight,
      beamAngleDeg: Number(rf.beamAngleDeg || item.beamAngleDeg),
      gelFrameSize: item.gelFrameSize || '', purpose: rf.purpose || '舞台燈光',
      system: rf.system || 'special', targetArea: rf.targetArea || 'CUSTOM',
      targetPos: tpos, throwDistanceM: throwD, dimmer, phase,
      dmxUniverse: dmxU, dmxAddress: dmxA, dmxFootprint: fp,
      gel: rf.gel || 'N/C', gelHex: rf.gelHex || '#fff7ed', gobo: rf.gobo || '', isRental
    }};
  }});

  const compiledCues = DATA.cues.cues.map(rc => {{
    const chMap = {{}};
    Object.entries(rc.channels || {{}}).forEach(([och, lvl]) => {{
      if (oldToNew[och]) chMap[oldToNew[och]] = Math.round(lvl);
    }});
    return {{ ...rc, channels: chMap }};
  }});

  // Safety Audit
  const maxDimW = DATA.venue.dimmers.maxWattagePerDimmer || 2000;
  const dmxMap = {{}}, dimLoads = {{}}, phaseLoads = {{ R: 0, S: 0, T: 0 }}, posWeights = {{}};
  compiledFixtures.forEach(f => {{
    if (f.dmxUniverse > 0) {{
      for (let o = 0; o < f.dmxFootprint; o++) {{
        const k = `${{f.dmxUniverse}}.${{f.dmxAddress + o}}`;
        (dmxMap[k] = dmxMap[k] || []).push(f.channel);
      }}
    }}
    if (f.dimmer > 0) {{
      dimLoads[f.dimmer] = (dimLoads[f.dimmer] || 0) + f.wattage;
      phaseLoads[f.phase] += f.wattage;
    }}
    posWeights[f.positionId] = (posWeights[f.positionId] || 0) + f.weightKg;
  }});
  const dmxCollisions = Object.entries(dmxMap).filter(([, v]) => v.length > 1).map(([k, v]) => ({{ addr: k, channels: v }}));
  const dimmerOverloads = Object.entries(dimLoads).filter(([, w]) => w > maxDimW).map(([d, w]) => ({{ dimmer: Number(d), wattage: w }}));
  const weightOverloads = Object.entries(posWeights).filter(([pid, w]) => w > (posMap[pid]?.maxLoadKg || 9999)).map(([pid, w]) => ({{ positionId: pid, weightKg: w }}));
  const totalKW = Number((compiledFixtures.reduce((s, f) => s + f.wattage, 0) / 1000).toFixed(2));
  const audit = {{
    totalFixtures: compiledFixtures.length, totalConnectedKW: totalKW,
    dmxCollisions, dimmerOverloads, weightOverloads, phaseLoadsW: phaseLoads,
    rentalCount: compiledFixtures.filter(f => f.isRental).length,
    passed: dmxCollisions.length === 0 && dimmerOverloads.length === 0 && weightOverloads.length === 0
  }};

  const plotOut = {{ venueId: DATA.venue.venueId, projectTitle: DATA.blocking.projectTitle, actingAreas: DATA.plot.actingAreas, fixtures: compiledFixtures, audit }};
  const cuesOut = {{ projectTitle: DATA.blocking.projectTitle, cues: compiledCues }};

  // 1. Patch CSV
  const csvRows = [['CHANNEL', 'ADDRESS', 'FIXTURE_TYPE', 'LABEL', 'GEL', 'POSITION']];
  compiledFixtures.forEach(f => csvRows.push([f.channel, f.dmxUniverse > 0 ? `${{f.dmxUniverse}}/${{f.dmxAddress}}` : '', f.model, f.purpose, f.gel, f.positionId]));
  const csvText = '\uFEFF' + csvRows.map(r => r.map(v => `"${{String(v).replace(/"/g, '""')}}"`).join(',')).join('\\n');

  // 2. USITT ASCII (.asc)
  const asc = ['IDENT 3:0', 'MANUFACTURER ETC', 'CONSOLE Eos', `! StageLight - ${{plotOut.projectTitle}}`, 'CLEAR ALL', ''];
  compiledFixtures.forEach(f => {{
    if (f.dmxUniverse > 0 && f.dmxAddress > 0) {{
      asc.push(`PATCH 1 ${{f.channel}} ${{(f.dmxUniverse - 1) * 512 + f.dmxAddress}} 100`);
      asc.push(`! Ch ${{f.channel}}: ${{f.positionId}} ${{f.model}} [${{f.gel}}]`);
    }}
  }});
  asc.push('');
  compiledCues.forEach((c, idx) => {{
    const m = String(c.cueId).match(/(\d+(?:\.\d+)?)/);
    asc.push(`CUE ${{m ? m[1] : idx + 1}}`, `UP ${{Number(c.fadeInSec || 3).toFixed(1)}}`, `DOWN ${{Number(c.fadeOutSec || 3).toFixed(1)}}`, `TEXT ${{c.scene}}`);
    const pairs = Object.entries(c.channels).sort((a, b) => Number(a[0]) - Number(b[0])).map(([ch, lvl]) => `${{ch}} ${{lvl}}`);
    for (let i = 0; i < pairs.length; i += 6) asc.push('CHAN ' + pairs.slice(i, i + 6).join(' '));
    asc.push('');
  }});
  asc.push('ENDDATA');

  // 3. MVR XML
  const mvrFxXml = compiledFixtures.map(f => {{
    const mx = (f.x * 1000).toFixed(1), my = (-f.z * 1000).toFixed(1), mz = (f.y * 1000).toFixed(1);
    const addrXml = f.dmxUniverse > 0 ? `<Addresses><Address break="0">${{(f.dmxUniverse - 1) * 512 + f.dmxAddress}}</Address></Addresses>` : '';
    return `<Fixture name="Ch${{f.channel}} ${{f.model}}" uuid="00000000-0000-4000-8000-${{String(f.channel).padStart(12, '0')}}"><Matrix>{{1,0,0}}{{0,1,0}}{{0,0,1}}{{${{mx}},${{my}},${{mz}}}}</Matrix><GDTFSpec>Generic@${{f.fixtureId}}.gdtf</GDTFSpec><GDTFMode>Standard</GDTFMode><FixtureID>${{f.channel}}</FixtureID>${{addrXml}}</Fixture>`;
  }}).join('');
  const mvrXml = `<?xml version="1.0" encoding="utf-8"?><GeneralSceneDescription verMajor="1" verMinor="6"><UserData/><Scene><Layers><Layer name="StageLight Rig" uuid="00000000-0000-4000-9000-000000000001"><ChildList>${{mvrFxXml}}</ChildList></Layer></Layers></Scene></GeneralSceneDescription>`;

  // 4. 2D SVG Plot
  const S = 32, OX = 520, OY = 380;
  const pt = (x, z) => [OX + x * S, OY + z * S];
  const svgParts = [
    `<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="920" viewBox="0 0 1040 920" style="background:#0f172a;font-family:Microsoft JhengHei,sans-serif;">`,
    `<text x="24" y="34" fill="#f8fafc" font-size="20" font-weight="bold">${{DATA.venue.venueName}} — 2D 舞台燈位圖 (${{plotOut.projectTitle}})</text>`,
    `<rect x="${{OX - 14.78 * S}}" y="${{OY - 9.6 * S}}" width="${{29.56 * S}}" height="${{9.6 * S}}" fill="#1e293b" stroke="#475569" stroke-width="2"/>`,
    `<line x1="${{OX - 5.95 * S}}" y1="${{OY}}" x2="${{OX + 5.95 * S}}" y2="${{OY}}" stroke="#ef4444" stroke-width="2" stroke-dasharray="6,4"/>`
  ];
  DATA.venue.positions.forEach(p => {{
    if (p.type === 'electric_batten' || p.type === 'foh_catwalk') {{
      const [x1, y1] = pt(-p.lengthM / 2, p.z), [x2, y2] = pt(p.lengthM / 2, p.z);
      svgParts.push(`<line x1="${{x1}}" y1="${{y1}}" x2="${{x2}}" y2="${{y2}}" stroke="#f59e0b" stroke-width="3" opacity="0.65"/>`);
      svgParts.push(`<text x="${{x1 - 6}}" y="${{y1 + 4}}" fill="#fbbf24" font-size="11" text-anchor="end">${{p.id}}</text>`);
    }}
  }});
  compiledFixtures.forEach(f => {{
    const [fx, fy] = pt(f.x, f.z), [tx, ty] = pt(f.targetPos[0], f.targetPos[2]);
    svgParts.push(`<line x1="${{fx}}" y1="${{fy}}" x2="${{tx}}" y2="${{ty}}" stroke="${{f.gelHex}}" stroke-width="0.9" opacity="0.35"/>`);
    svgParts.push(`<circle cx="${{fx}}" cy="${{fy}}" r="8" fill="${{f.gelHex}}" stroke="#0f172a" stroke-width="1.5"/>`);
    svgParts.push(`<text x="${{fx}}" y="${{fy + 3}}" fill="#0f172a" font-size="8" font-weight="bold" text-anchor="middle">${{f.channel}}</text>`);
  }});
  svgParts.push('</svg>');

  // 5. Focus Chart HTML
  const cards = compiledFixtures.map(f => {{
    const diam = (2 * Math.max(1, f.throwDistanceM) * Math.tan((f.beamAngleDeg * Math.PI / 180) / 2)).toFixed(2);
    const [tx, , tz] = f.targetPos;
    const mx = 70 + tx * 9, my = 90 + tz * 9, fxmx = Math.max(6, Math.min(134, 70 + f.x * 9)), fxmy = Math.max(6, Math.min(90, 90 + f.z * 9));
    const mr = Math.max(6, Math.min(28, Number(diam) * 4.5));
    return `<div style="background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:10px;break-inside:avoid;"><div style="display:flex;gap:8px;border-bottom:1px solid #e2e8f0;padding-bottom:6px;margin-bottom:8px;"><span style="background:#0f172a;color:#fff;padding:2px 8px;border-radius:4px;font-weight:700;font-size:12px;">Ch ${{f.channel}}</span><b style="flex:1;font-size:13px;">${{f.positionId}} #${{f.unitNumber}}</b><span style="background:${{f.gelHex}};padding:2px 7px;border-radius:4px;font-size:11px;font-weight:700;">${{f.gel}}</span></div><div style="display:flex;gap:10px;align-items:center;"><svg width="140" height="96" viewBox="0 0 140 96" style="background:#0f172a;border-radius:6px;flex-shrink:0;"><rect x="8" y="4" width="124" height="86" fill="#1e293b" stroke="#475569"/><line x1="8" y1="90" x2="132" y2="90" stroke="#ef4444" stroke-width="1.5"/><line x1="${{fxmx}}" y1="${{fxmy}}" x2="${{mx}}" y2="${{my}}" stroke="${{f.gelHex}}" stroke-dasharray="3,2"/><circle cx="${{mx}}" cy="${{my}}" r="${{mr}}" fill="${{f.gelHex}}" fill-opacity="0.28" stroke="${{f.gelHex}}"/><circle cx="${{fxmx}}" cy="${{fxmy}}" r="3.5" fill="#fbbf24"/></svg><div style="font-size:11.5px;line-height:1.55;"><div><b>型號：</b>${{f.model}}</div><div><b>用途：</b>${{f.purpose}}</div><div><b>對焦：</b>X=${{tx}}m, Z=${{tz}}m</div><div><b>距離/光斑：</b>${{f.throwDistanceM}}m / Ø ${{diam}}m</div><div><b>Gobo：</b>${{f.gobo || '無'}} | <b>Dim：</b>${{f.dimmer}}</div></div></div></div>`;
  }}).join('');
  const focusHtml = `<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="UTF-8"><title>對焦參考圖</title></head><body style="font-family:Microsoft JhengHei,sans-serif;background:#f8fafc;margin:20px;"><h1>${{DATA.venue.venueName}} — 裝台對焦參考圖</h1><p style="color:#475569;margin-bottom:14px;">劇目：${{plotOut.projectTitle}} | 共 ${{compiledFixtures.length}} 盞</p><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:12px;">${{cards}}</div></body></html>`;

  return {{ plotOut, cuesOut, csvText, ascText: asc.join('\\n'), mvrXml, svgText: svgParts.join('\\n'), focusHtml }};
}}

window.openFocusChart = () => {{
  const res = compileClientSide();
  const blob = new Blob([res.focusHtml], {{ type: 'text/html;charset=utf-8' }});
  window.open(URL.createObjectURL(blob), '_blank');
}};

window.compileAndDownloadZip = async () => {{
  if (typeof JSZip === 'undefined' || typeof XLSX === 'undefined') {{
    showToast('⚠️ 離線套件尚未載入（需網路首次載入 JSZip/XLSX），改為匯出 JSON', 4500);
    downloadDirectorJson();
    return;
  }}
  const res = compileClientSide();
  const wb = XLSX.utils.book_new();
  const s1 = [['Position','Unit#','Channel','Dimmer','DMX','Model','Watt','Gel','Gobo','Frame','Purpose','Throw(m)','Rental?']];
  res.plotOut.fixtures.forEach(f => s1.push([f.positionId, f.unitNumber, f.channel, f.dimmer, f.dmxUniverse > 0 ? `${{f.dmxUniverse}}.${{f.dmxAddress}}` : 'Manual', f.model, f.wattage, f.gel, f.gobo || '-', f.gelFrameSize, f.purpose, f.throwDistanceM, f.isRental ? 'YES' : 'NO']));
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(s1), 'Instrument Schedule');

  const s2 = [['Channel','Dimmer','Phase','DMX Univ','DMX Addr','Position','Model','Purpose','Gel','Gobo']];
  res.plotOut.fixtures.forEach(f => s2.push([f.channel, f.dimmer, f.phase, f.dmxUniverse, f.dmxAddress, f.positionId, f.model, f.purpose, f.gel, f.gobo || '-']));
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(s2), 'Channel Hookup');

  const s3 = [['Type','Code','Frame / Holder','Qty']];
  const gelMap = {{}}, goboMap = {{}};
  res.plotOut.fixtures.forEach(f => {{
    if (f.gel !== 'N/C') gelMap[`${{f.gel}}|${{f.gelFrameSize}}`] = (gelMap[`${{f.gel}}|${{f.gelFrameSize}}`] || 0) + 1;
    if (f.gobo) goboMap[f.gobo] = (goboMap[f.gobo] || 0) + 1;
  }});
  Object.entries(gelMap).forEach(([k, q]) => {{ const [c, fr] = k.split('|'); s3.push(['Gel', c, fr, q]); }});
  Object.entries(goboMap).forEach(([g, q]) => s3.push(['Gobo', g, 'A-size Holder', q]));
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(s3), 'Color & Gobo Call');

  const a = res.plotOut.audit;
  const s4 = [
    ['Check Item', 'Status', 'Details'],
    ['Overall Safety', a.passed ? 'PASS' : 'FAIL', `${{a.totalFixtures}} fixtures, ${{a.totalConnectedKW}} kW`],
    ['DMX Collisions', a.dmxCollisions.length, JSON.stringify(a.dmxCollisions)],
    ['Dimmer Overloads', a.dimmerOverloads.length, JSON.stringify(a.dimmerOverloads)],
    ['Weight Overloads', a.weightOverloads.length, JSON.stringify(a.weightOverloads)],
    ['3-Phase (W)', JSON.stringify(a.phaseLoadsW), 'R / S / T'],
    ['Rental Count', a.rentalCount, '']
  ];
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(s4), 'Power & Safety Audit');

  const s5 = [['Cue','Scene','Mood','FX','Fade In(s)','Fade Out(s)','CYC Color','FollowSpot']];
  res.cuesOut.cues.forEach(c => s5.push([c.cueId, c.scene, c.mood, c.fx || 'none', c.fadeInSec, c.fadeOutSec, c.cycColor, c.followSpotTarget || '-']));
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(s5), 'Cue Sheet');

  const xlsxBuf = XLSX.write(wb, {{ type: 'array', bookType: 'xlsx' }});
  const mvrZip = new JSZip();
  mvrZip.file('GeneralSceneDescription.xml', res.mvrXml);
  const mvrBlob = await mvrZip.generateAsync({{ type: 'blob' }});

  const bundle = new JSZip();
  bundle.file('lighting_paperwork.xlsx', xlsxBuf);
  bundle.file('lighting_plot_2d.svg', res.svgText);
  bundle.file('focus_chart.html', res.focusHtml);
  bundle.file('show_eos.asc', res.ascText);
  bundle.file('show_rig.mvr', mvrBlob);
  bundle.file('patch_eos.csv', res.csvText);
  bundle.file('lighting_plot.json', JSON.stringify(res.plotOut, null, 2));
  bundle.file('lighting_cues.json', JSON.stringify(res.cuesOut, null, 2));

  const zipBlob = await bundle.generateAsync({{ type: 'blob' }});
  const link = document.createElement('a');
  link.href = URL.createObjectURL(zipBlob);
  link.download = 'StageLight_技術交付包.zip';
  link.click();
  showToast(`✅ 已打包下載 StageLight_技術交付包.zip（${{a.totalFixtures}} 盞 / ${{a.totalConnectedKW}} kW / 稽核${{a.passed ? '通過' : '警示'}}）`, 5500);
}};

// Venue Switcher, Excel Template Importer & Quick 30s Wizard
window.openVenueModal = () => {{
  const listEl = document.getElementById('vtab-0');
  listEl.innerHTML = '';
  (DATA.venuesLib || [DATA.venue]).forEach(v => {{
    const card = document.createElement('div');
    card.className = 'venue-card';
    const isCur = v.venueId === DATA.venue.venueId;
    card.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <b style="color:#fff;font-size:13px;">${{v.venueName}}</b>
        <span style="font-size:11px;color:${{isCur ? '#34d399' : '#38bdf8'}};">${{isCur ? '● 目前使用' : '點擊切換'}}</span>
      </div>
      <div style="font-size:11.5px;color:#94a3b8;margin-top:4px;">
        舞台 ${{v.stage.stageWidthM}}m × ${{v.stage.stageDepthM}}m | 燈位 ${{v.positions.length}} 處 | 迴路 ${{v.dimmers.totalDimmers}} 路 | 庫存 ${{v.inventory.length}} 種燈具
      </div>`;
    card.onclick = () => {{
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`🏛 已切換場館：${{v.venueName}}`);
    }};
    listEl.appendChild(card);
  }});
  document.getElementById('venue-modal-bg').style.display = 'flex';
}};

window.closeVenueModal = () => {{ document.getElementById('venue-modal-bg').style.display = 'none'; }};

window.switchVenueTab = (idx) => {{
  [0, 1, 2].forEach(i => {{
    document.getElementById(`vtab-${{i}}`).style.display = (i === idx) ? 'block' : 'none';
    document.querySelectorAll('#venue-modal .tab-btn')[i].classList.toggle('active', i === idx);
  }});
}};

window.downloadVenueTemplateXlsx = () => {{
  if (typeof XLSX === 'undefined') {{ showToast('⚠️ XLSX 套件尚未載入'); return; }}
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['欄位', '數值', '說明'],
    ['場館名稱', '範例演藝廳', '顯示於圖表標題'],
    ['鏡框寬(m)', 12.0, '舞台開口寬度'],
    ['鏡框高(m)', 6.5, '舞台開口高度'],
    ['舞台總寬(m)', 22.0, '含左右側台寬度'],
    ['舞台總深(m)', 10.0, '鏡框線 PL 至後牆深度'],
    ['單迴路上限(W)', 2000, '一般為 2000W 或 3300W']
  ]), '1_舞台基本尺寸');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈位ID', '名稱', '類型(foh_catwalk/electric_batten/side_boom)', '距PL距離Z(m,+觀眾/-舞台)', '高度Y(m)', '桿長(m)', '最大載重(kg)', '起始迴路', '結束迴路'],
    ['CW1', '第一貓道', 'foh_catwalk', 7.5, 7.6, 13.0, 500, 97, 108],
    ['LX1', '第一道燈桿', 'electric_batten', -1.5, 6.5, 14.0, 500, 1, 15],
    ['LX2', '第二道燈桿', 'electric_batten', -4.0, 6.5, 14.0, 500, 16, 30],
    ['LX3', '第三道燈桿', 'electric_batten', -6.8, 6.5, 14.0, 500, 31, 45]
  ]), '2_燈位與迴路');
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([
    ['燈具ID', '型號', '類型(profile/fresnel/par/cyc)', '瓦數(W)', '光束角(度)', '重量(kg)', 'DMX頻道數', '色夾尺寸', '館內數量'],
    ['s4_26', 'ETC Source Four 26°', 'profile', 750, 26, 7.0, 1, '5吋', 16],
    ['fresnel_1k', 'Fresnel 1000W', 'fresnel', 1000, 35, 6.0, 1, '6吋', 20],
    ['par64_n', 'PAR 64 N 1000W', 'par', 1000, 18, 4.0, 1, '8吋', 24]
  ]), '3_燈具庫存');
  XLSX.writeFile(wb, 'StageLight_場館規格範本.xlsx');
  showToast('📥 已下載 StageLight_場館規格範本.xlsx');
}};

window.handleVenueFile = async (file) => {{
  if (!file) return;
  try {{
    if (file.name.endsWith('.json')) {{
      const v = JSON.parse(await file.text());
      if (!v.positions || !v.stage) throw new Error('JSON 缺少 stage 或 positions');
      DATA.venuesLib.push(v);
      rebuildStageForVenue(v);
      closeVenueModal();
      showToast(`✅ 已匯入 JSON 場館：${{v.venueName}}`);
    }} else {{
      const buf = await file.arrayBuffer();
      const wb = XLSX.read(buf, {{ type: 'array' }});
      const s1 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], {{ header: 1 }});
      const s2 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[1]], {{ header: 1 }});
      const s3 = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[2]], {{ header: 1 }});
      const cfg = Object.fromEntries(s1.slice(1).map(r => [r[0], r[1]]));
      const positions = s2.slice(1).filter(r => r[0]).map(r => {{
        const cStart = Number(r[7] || 1), cEnd = Number(r[8] || cStart);
        const circuits = [];
        for (let c = cStart; c <= cEnd; c++) circuits.push(c);
        return {{ id: String(r[0]), name: String(r[1] || r[0]), type: String(r[2] || 'electric_batten'), z: Number(r[3]), y: Number(r[4]), lengthM: Number(r[5] || 12), maxLoadKg: Number(r[6] || 500), circuits }};
      }});
      const inventory = s3.slice(1).filter(r => r[0]).map(r => ({{
        id: String(r[0]), model: String(r[1]), category: String(r[2] || 'profile'), wattage: Number(r[3] || 750),
        beamAngleDeg: Number(r[4] || 26), weightKg: Number(r[5] || 7), dmxChannels: Number(r[6] || 1),
        gelFrameSize: String(r[7] || ''), totalQty: Number(r[8] || 10)
      }}));
      const newVenue = {{
        venueId: 'custom_' + Date.now(), venueName: String(cfg['場館名稱'] || file.name),
        stage: {{ prosceniumWidthM: Number(cfg['鏡框寬(m)'] || 12), prosceniumHeightM: Number(cfg['鏡框高(m)'] || 6.5), stageWidthM: Number(cfg['舞台總寬(m)'] || 22), stageDepthM: Number(cfg['舞台總深(m)'] || 10), gridHeightM: 12.0 }},
        dimmers: {{ maxWattagePerDimmer: Number(cfg['單迴路上限(W)'] || 2000), totalDimmers: 120 }},
        positions, inventory
      }};
      DATA.venuesLib.push(newVenue);
      rebuildStageForVenue(newVenue);
      closeVenueModal();
      showToast(`✅ 已匯入 Excel 場館：${{newVenue.venueName}} (${{positions.length}} 燈位)`);
    }}
  }} catch (err) {{
    showToast('⚠️ 場館檔案解析失敗：' + err.message, 4500);
  }}
}};

const dz = document.getElementById('venue-dropzone');
dz.addEventListener('dragover', (e) => {{ e.preventDefault(); dz.style.borderColor = '#38bdf8'; }});
dz.addEventListener('dragleave', () => {{ dz.style.borderColor = '#475569'; }});
dz.addEventListener('drop', (e) => {{ e.preventDefault(); dz.style.borderColor = '#475569'; if (e.dataTransfer.files[0]) handleVenueFile(e.dataTransfer.files[0]); }});

window.applyQuickVenueWizard = () => {{
  const name = document.getElementById('wiz-name').value.trim() || '自訂演藝廳';
  const pw = Number(document.getElementById('wiz-w').value) || 12;
  const sd = Number(document.getElementById('wiz-d').value) || 10;
  const bars = Math.max(1, Math.min(8, Number(document.getElementById('wiz-bars').value) || 4));
  const h = Number(document.getElementById('wiz-h').value) || 6.5;
  const hasCw = document.getElementById('wiz-cw').checked;
  const positions = [];
  let circ = 1;
  if (hasCw) {{
    positions.push({{ id: 'CW1', name: '第一貓道', type: 'foh_catwalk', x: 0, z: 6.5, y: h + 1.0, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 97 + i) }});
    positions.push({{ id: 'CW2', name: '第二貓道', type: 'foh_catwalk', x: 0, z: 12.0, y: h + 1.5, lengthM: pw, maxLoadKg: 500, circuits: Array.from({{length: 12}}, (_, i) => 109 + i) }});
  }}
  for (let i = 0; i < bars; i++) {{
    const z = Number((-1.2 - (i * (sd - 2.2) / Math.max(1, bars - 1))).toFixed(2));
    positions.push({{ id: `LX${{i + 1}}`, name: `第 ${{i + 1}} 道燈光桿`, type: 'electric_batten', x: 0, z, y: h, lengthM: pw + 2, maxLoadKg: 500, circuits: Array.from({{length: 15}}, () => circ++) }});
  }}
  const wizVenue = {{
    venueId: 'wizard_' + Date.now(), venueName: name,
    stage: {{ prosceniumWidthM: pw, prosceniumHeightM: 6.5, stageWidthM: pw + 8, stageDepthM: sd, gridHeightM: h + 4, cycZ: -(sd - 0.6), cycWidthM: pw, cycHeightM: 6.5 }},
    dimmers: {{ maxWattagePerDimmer: 2000, totalDimmers: 120 }},
    positions,
    inventory: JSON.parse(JSON.stringify(DATA.venue.inventory))
  }};
  DATA.venuesLib.push(wizVenue);
  rebuildStageForVenue(wizVenue);
  closeVenueModal();
  showToast(`✨ 已建立快速場館：${{name}} (${{pw}}m × ${{sd}}m, ${{bars}} 燈桿)`);
}};

// Script-to-Cue Wizard (Pure Client-Side Parser)
let pendingParsedScript = null;

window.openScriptModal = () => {{ document.getElementById('script-modal-bg').style.display = 'flex'; }};
window.closeScriptModal = () => {{ document.getElementById('script-modal-bg').style.display = 'none'; }};

window.fillSampleScript = () => {{
  document.getElementById('scr-title').value = '《月光車站》試排本';
  document.getElementById('scr-text').value = [
    '第一場：清晨月台',
    '（天微亮，薄霧散開）',
    '小安：早班車還有十分鐘進站。',
    '阿哲：你昨晚沒睡嗎？',
    '',
    '第二場：正午市集廣場',
    '（陽光普照，人聲鼎沸，大家熱鬧交談）',
    '小安：今天的客人好多！',
    '老闆：快把貨搬出來！',
    '',
    '第三場：黃昏告別',
    '（夕陽西下，天色轉為橘紅，離別時刻）',
    '阿哲：這班車開走後，我明年才會回來。',
    '小安：我會在這裡等你。',
    '',
    '第四場：暴風夜獨白',
    '（深夜雷聲大作，閃電交加，小安獨自站在雨中追光下）',
    '小安：不管風雨多大，我都不會放棄！',
    '',
    '第五場：劇終黑燈',
    '（音樂收尾，全場暗燈）'
  ].join('\\n');
  previewParsedScript();
}};

window.handleScriptFile = async (file) => {{
  if (!file) return;
  const txt = await file.text();
  document.getElementById('scr-title').value = file.name.replace(/\.[^.]+$/, '');
  document.getElementById('scr-text').value = txt;
  previewParsedScript();
}};

function analyzeMoodFromText(text) {{
  let mood = 'bright_cheerful', timeOfDay = 'noon', cycColor = '#7dd3fc', fadeInSec = 2.5, fx = 'none';
  let specials = [];
  if (/黑燈|暗燈|劇終|結束|blackout/i.test(text)) {{
    return {{ mood: 'blackout', timeOfDay: 'blackout', cycColor: '#05070b', fadeInSec: 0.5, fx: 'none', specials: ['blackout'] }};
  }}
  if (/清晨|黎明|早上|微亮|dawn|morning/i.test(text)) {{
    mood = 'hopeful_cool_warm'; timeOfDay = 'dawn'; cycColor = '#3b6998'; fadeInSec = 4.0;
  }} else if (/黃昏|夕陽|傍晚|告別|落日|sunset/i.test(text)) {{
    mood = 'romantic_warm'; timeOfDay = 'sunset'; cycColor = '#ea580c'; fadeInSec = 5.0; specials.push('center_front_special');
  }} else if (/夜|深夜|暴風|雷|雨|恐懼|緊張|暗|night|storm/i.test(text)) {{
    mood = 'dramatic_tense'; timeOfDay = 'night'; cycColor = '#1e293b'; fadeInSec = 1.5;
  }} else if (/謝幕|大團圓|重逢|歡慶|finale/i.test(text)) {{
    mood = 'warm_finale'; timeOfDay = 'morning'; cycColor = '#f59e0b'; fadeInSec = 3.0;
  }}
  if (/雷|閃電|lightning/i.test(text)) fx = 'lightning';
  else if (/燭光|火光|蠟燭|flicker/i.test(text)) fx = 'flicker';
  else if (/海浪|潮汐|呼吸|wave/i.test(text)) fx = 'wave';
  if (/獨白|追光|聚光|solo|spotlight/i.test(text)) specials.push('followspot');
  return {{ mood, timeOfDay, cycColor, fadeInSec, fx, specials }};
}}

function buildCuesFromBlocking(blockingObj) {{
  const areas = DATA.plot.actingAreas || [
    {{ id: 'DSR', x: -3.6, z: -1.5 }}, {{ id: 'DSC', x: 0, z: -1.5 }}, {{ id: 'DSL', x: 3.6, z: -1.5 }},
    {{ id: 'CSR', x: -3.6, z: -3.8 }}, {{ id: 'CS', x: 0, z: -3.8 }}, {{ id: 'CSL', x: 3.6, z: -3.8 }},
    {{ id: 'USR', x: -3.6, z: -6.0 }}, {{ id: 'USC', x: 0, z: -6.0 }}, {{ id: 'USL', x: 3.6, z: -6.0 }}
  ];
  return {{
    projectTitle: blockingObj.projectTitle,
    cues: blockingObj.cues.map(bc => {{
      const mood = bc.mood || 'bright_cheerful';
      const specials = bc.specials || [];
      const channels = {{}};
      if (specials.includes('blackout') || mood === 'blackout') {{
        DATA.plot.fixtures.forEach(f => channels[String(f.channel)] = 0);
        return {{
          cueId: bc.id, blockingCueId: bc.id, scene: bc.scene, triggerLine: bc.triggerLine || '',
          mood, timeOfDay: bc.timeOfDay || 'blackout', fadeInSec: bc.fadeInSec ?? 0.5, fadeOutSec: bc.fadeOutSec ?? 0.5,
          cycColor: bc.cycColor || '#05070b', ambientLevel: 0.02, followSpotTarget: null, fx: 'none', channels
        }};
      }}
      const activeAreas = new Set();
      (bc.actors || []).forEach(act => {{
        let best = areas[0], bestD = 1e9;
        areas.forEach(a => {{
          const d = (a.x - act.x) ** 2 + (a.z - act.z) ** 2;
          if (d < bestD) {{ bestD = d; best = a; }}
        }});
        activeAreas.add(best.id);
      }});
      let warm = 80, cool = 65, back = 60, side = 45, amb = 0.25;
      if (mood === 'hopeful_cool_warm') {{ warm = 65; cool = 80; back = 55; side = 40; amb = 0.20; }}
      else if (mood === 'bright_cheerful') {{ warm = 90; cool = 85; back = 70; side = 55; amb = 0.35; }}
      else if (mood === 'romantic_warm') {{ warm = 85; cool = 35; back = 80; side = 75; amb = 0.18; }}
      else if (mood === 'dramatic_tense') {{ warm = 20; cool = 45; back = 75; side = 85; amb = 0.10; }}
      else if (mood === 'warm_finale') {{ warm = 95; cool = 80; back = 85; side = 70; amb = 0.38; }}

      const hex = (bc.cycColor || '#3b6998').replace('#', '');
      const cr = parseInt(hex.slice(0, 2), 16) / 255, cg = parseInt(hex.slice(2, 4), 16) / 255, cb = parseInt(hex.slice(4, 6), 16) / 255;

      DATA.plot.fixtures.forEach(f => {{
        const ch = String(f.channel);
        const inA = activeAreas.has(f.targetArea);
        if (f.system === 'front_warm') channels[ch] = inA ? warm : (mood === 'bright_cheerful' ? 25 : 0);
        else if (f.system === 'front_cool') channels[ch] = inA ? cool : (mood === 'bright_cheerful' ? 25 : 0);
        else if (f.system === 'backlight') channels[ch] = inA ? back : 15;
        else if (f.system === 'sidelight') channels[ch] = side;
        else if (f.system === 'cyc') {{
          if (f.gel === 'R26') channels[ch] = Math.round(cr * 100);
          else if (f.gel === 'R124') channels[ch] = Math.round(cg * 100);
          else if (f.gel === 'R80') channels[ch] = Math.round(cb * 100);
          else channels[ch] = Math.round(Math.max(0, (cr + cg - cb) * 0.5) * 100);
        }} else if (f.system === 'special') channels[ch] = specials.includes('center_front_special') ? 95 : 0;
        else if (f.system === 'followspot') channels[ch] = specials.includes('followspot') ? 100 : 0;
      }});
      return {{
        cueId: bc.id, blockingCueId: bc.id, scene: bc.scene, triggerLine: bc.triggerLine || '',
        mood, timeOfDay: bc.timeOfDay || '', fadeInSec: bc.fadeInSec ?? 3.0, fadeOutSec: bc.fadeOutSec ?? 3.0,
        cycColor: bc.cycColor || '#3b6998', ambientLevel: amb, followSpotTarget: bc.followSpotTarget || null,
        fx: bc.fx || 'none', channels
      }};
    }})
  }};
}}

window.previewParsedScript = () => {{
  const raw = document.getElementById('scr-text').value.trim();
  const title = document.getElementById('scr-title').value.trim() || '未命名劇目';
  if (!raw) {{ showToast('請先輸入或上傳劇本內容'); return; }}

  let blockingObj = null;
  if (raw.startsWith('{{')) {{
    try {{
      const j = JSON.parse(raw);
      if (j.cues && Array.isArray(j.cues)) {{
        blockingObj = {{
          projectTitle: j.projectTitle || title,
          venueId: DATA.venue.venueId,
          characters: j.characters || [{{ name: '主角', color: '#38bdf8', height: 1.72 }}],
          cues: j.cues.map((c, idx) => {{
            const a = analyzeMoodFromText(`${{c.scene || ''}} ${{c.note || ''}} ${{c.triggerLine || ''}}`);
            return {{
              ...c, id: c.id || `Q${{idx + 1}}`, scene: c.scene || `場次 ${{idx + 1}}`,
              mood: c.mood || a.mood, timeOfDay: c.timeOfDay || a.timeOfDay,
              cycColor: c.cycColor || a.cycColor, fadeInSec: c.fadeInSec ?? a.fadeInSec,
              fx: c.fx || a.fx, specials: c.specials || a.specials,
              followSpotTarget: c.followSpotTarget || (a.specials.includes('followspot') && c.actors?.[0]?.name) || null
            }};
          }})
        }};
      }}
    }} catch (_) {{}}
  }}

  if (!blockingObj) {{
    const lines = raw.split(/\\r?\\n/);
    const chunks = [];
    let cur = null;
    const headerRe = /^(第[一二三四五六七八九十百0-9]+[場幕節]|Scene\\s*\\d+|ACT\\s*\\d+|【.+】|===.+===)/i;
    lines.forEach(line => {{
      const t = line.trim();
      if (!t) return;
      if (headerRe.test(t)) {{
        if (cur) chunks.push(cur);
        cur = {{ scene: t.replace(/^===|===$/g, '').trim(), lines: [] }};
      }} else {{
        if (!cur) cur = {{ scene: '第一場', lines: [] }};
        cur.lines.push(t);
      }}
    }});
    if (cur) chunks.push(cur);
    if (chunks.length === 0) chunks.push({{ scene: '第一場', lines: [raw] }});

    const charPalette = ['#38bdf8', '#f472b6', '#f59e0b', '#34d399', '#c084fc', '#fb7185'];
    const charSet = new Map();
    const parsedCues = chunks.map((ch, idx) => {{
      const fullTxt = ch.scene + ' ' + ch.lines.join(' ');
      const info = analyzeMoodFromText(fullTxt);
      const sceneChars = [];
      ch.lines.forEach(l => {{
        const m = l.match(/^([^：:（）()]{1,8})[：:]/);
        if (m) {{
          const cname = m[1].trim();
          if (!charSet.has(cname)) charSet.set(cname, {{ name: cname, color: charPalette[charSet.size % charPalette.length], height: 1.70 }});
          if (!sceneChars.includes(cname)) sceneChars.push(cname);
        }}
      }});
      const actors = info.mood === 'blackout' ? [] : sceneChars.map((nm, ai) => {{
        const xOff = (ai - (sceneChars.length - 1) / 2) * 2.2;
        return {{ name: nm, x: Number(xOff.toFixed(2)), z: -2.2 - (ai % 2) * 1.2, facing: 0, pose: 'stand' }};
      }});
      return {{
        id: `Q${{idx + 1}}`, scene: ch.scene, triggerLine: ch.lines[0] || ch.scene,
        mood: info.mood, timeOfDay: info.timeOfDay, fadeInSec: info.fadeInSec, fadeOutSec: info.fadeInSec,
        cycColor: info.cycColor, fx: info.fx, specials: info.specials,
        followSpotTarget: (info.specials.includes('followspot') && actors[0]) ? actors[0].name : null,
        props: [], actors
      }};
    }});
    if (charSet.size === 0) charSet.set('演員A', {{ name: '演員A', color: '#38bdf8', height: 1.72 }});
    blockingObj = {{ projectTitle: title, venueId: DATA.venue.venueId, characters: Array.from(charSet.values()), cues: parsedCues }};
  }}

  pendingParsedScript = {{ blocking: blockingObj, cues: buildCuesFromBlocking(blockingObj) }};
  document.getElementById('scr-preview-summary').textContent = `偵測到 ${{blockingObj.cues.length}} 個場次 Cue、${{blockingObj.characters.length}} 位角色：`;
  const rows = blockingObj.cues.map(c => `
    <tr style="border-top:1px solid #1e293b;">
      <td style="padding:5px 8px;font-weight:700;color:#60a5fa;">${{c.id}}</td>
      <td style="padding:5px 8px;">${{c.scene}}</td>
      <td style="padding:5px 8px;">${{c.mood}}</td>
      <td style="padding:5px 8px;"><span style="display:inline-block;width:12px;height:12px;background:${{c.cycColor}};border-radius:3px;vertical-align:middle;"></span> ${{c.cycColor}}</td>
      <td style="padding:5px 8px;">${{c.fx || 'none'}}</td>
      <td style="padding:5px 8px;">${{(c.actors || []).map(a => a.name).join(', ') || '-'}}</td>
    </tr>`).join('');
  document.getElementById('scr-preview-table').innerHTML = `<thead style="background:#1e293b;color:#94a3b8;"><tr><th style="padding:5px 8px;">Cue</th><th style="padding:5px 8px;">場次</th><th style="padding:5px 8px;">氛圍</th><th style="padding:5px 8px;">天幕</th><th style="padding:5px 8px;">FX</th><th style="padding:5px 8px;">角色</th></tr></thead><tbody>${{rows}}</tbody>`;
  document.getElementById('scr-preview').style.display = 'block';
}};

window.applyParsedScript = () => {{
  if (!pendingParsedScript) return;
  pushUndo();
  DATA.blocking = pendingParsedScript.blocking;
  DATA.cues = pendingParsedScript.cues;
  document.getElementById('proj-title-lbl').textContent = DATA.blocking.projectTitle;

  // Rebuild actor meshes
  Object.values(actorMeshes).forEach(m => scene.remove(m));
  for (const k in actorMeshes) delete actorMeshes[k];
  DATA.blocking.characters.forEach(c => {{
    const grp = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.25, c.height - 0.3, 12), new THREE.MeshStandardMaterial({{ color: c.color }}));
    body.position.y = (c.height - 0.3) / 2; body.castShadow = true;
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.15, 12, 12), new THREE.MeshStandardMaterial({{ color: 0xfde68a }}));
    head.position.y = c.height - 0.15;
    grp.add(body, head); grp.visible = false; scene.add(grp);
    actorMeshes[c.name] = grp;
  }});

  // Rebuild FollowSpot selector & Cue List UI
  fsSelect.innerHTML = '<option value="">(不鎖定)</option>' +
    DATA.blocking.characters.map(c => `<option value="${{c.name}}">${{c.name}}</option>`).join('');
  cueListEl.innerHTML = '';
  DATA.cues.cues.forEach((c, i) => {{
    const btn = document.createElement('button');
    btn.className = 'cue-btn';
    btn.textContent = `${{c.cueId}} — ${{c.scene}}`;
    btn.onclick = () => applyCue(i);
    cueListEl.appendChild(btn);
  }});

  closeScriptModal();
  applyCue(0);
  showToast(`✨ 已套用《${{DATA.blocking.projectTitle}}》，自動編排 ${{DATA.cues.cues.length}} 個燈光 Cue！`, 5000);
}};

updateStats();
applyCue(0);

const clock = new THREE.Clock();
function animate() {{
  requestAnimationFrame(animate);
  const t = clock.getElapsedTime();
  const cue = DATA.cues.cues[activeCueIdx];
  const fx = cue ? (cue.fx || 'none') : 'none';
  let fxMult = 1.0;
  if (!isBlackout) {{
    if (fx === 'flicker') fxMult = 0.85 + 0.15 * Math.sin(t * 17) + 0.1 * Math.cos(t * 29);
    else if (fx === 'wave') fxMult = 0.65 + 0.35 * Math.sin(t * 1.8);
    else if (fx === 'pulse') fxMult = 0.5 + 0.5 * Math.sin(t * 5.0);
    else if (fx === 'lightning') fxMult = (Math.sin(t * 19) > 0.94 && Math.cos(t * 7) > 0.5) ? 2.4 : 0.75;
  }}

  Object.values(fixtureRig).forEach(rig => {{
    rig.currentLvl += (rig.targetLvl - rig.currentLvl) * 0.12;
    const eff = rig.currentLvl * fxMult;
    rig.spot.intensity = eff * 45;
    rig.cone.material.opacity = Math.min(0.25, eff * 0.09);
  }});
  renderer.render(scene, camera);
}}
animate();

addEventListener('resize', () => {{
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
}});
</script>
</body>
</html>
"""
