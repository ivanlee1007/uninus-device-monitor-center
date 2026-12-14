# 03 · 實作計畫(技術架構與里程碑)

> 設計基準:[02-design-proposal-e.md](02-design-proposal-e.md);需求基準:[01-requirements.md](01-requirements.md);
> 可重用資產與移植對照:[00-project-lineage.md](00-project-lineage.md)。
> 開發紀律:每個里程碑完成後向使用者報備驗收結果;外部副作用(建立 release、tag、重啟 HA、Marketplace 安裝)逐項報備後執行。

## 1. Repo 結構

> M1 已落地者為實際檔案;標註里程碑者為規劃中模組(該里程碑落地時以本樹為準同步)。

```
uninus-device-monitor-center/
├── custom_components/uninus_device_monitor_center/
│   ├── manifest.json            # 鍵序:domain → name → 字母序(hassfest)
│   ├── __init__.py              # entry 生命週期 + update listener(runtime 原地重建,不 reload)
│   ├── const.py                 # 常數:domain、subentry 型別、payload 鍵、版本契約
│   ├── records.py               # 純裝置記錄模型與驗證(無 HA 依賴,可單元測試)
│   ├── runtime.py               # CenterRuntime:per-entry 投影 + subscribe/rebuild
│   ├── config_flow.py           # CenterConfigFlow(多實例)+ DeviceSubentryFlow(核心欄位+子標籤選單)
│   ├── sensor.py                # summary sensor(裝置數/子標籤數/隔離計數)
│   ├── www/                     # (M2) companion card JS + .gz
│   ├── services.yaml            # (M5) evaluate_health / test_alert_rule / export_audit / set_display_order
│   ├── health.py                # (M3) 純函數等級判定器(參考舊 repo health.py 移植)
│   ├── severity_rules.py        # (M3) 全域規則模型:domain/device_class 匹配、先命中優先
│   ├── alert_rules.py           # (M5) 告警規則模型:等級綁定、service/target/data 驗證、cooldown/靜音
│   ├── alert_dispatch.py        # (M5) state-change listener → 判定 → dispatch(後端 24/7)
│   ├── audit_store.py           # (M6) JSONL ring buffer Store(保留天數、CSV 匯出)
│   ├── groups.py                # (M6) 群組定義與成員歸屬
│   ├── snapshot_ws.py           # (M2) WebSocket snapshot feed(參考舊 inventory_ha 投影 + entity read permission)
│   ├── strings.json
│   ├── translations/en.json
│   ├── translations/zh-Hant.json
│   └── brand/icon.png           # (M7 發行準備)
├── hacs.json
├── LICENSE                      # Apache-2.0
├── pyproject.toml               # 版本契約(== manifest version)+ ruff 設定
├── .github/workflows/ci.yml     # unittest + compileall + json.tool + ruff(HA 2025.12 pinned)
├── docs/                        # 需求/設計/計畫/血緣/mockup
├── scripts/                     # (M7) release zip 組建等(參考舊 repo)
└── tests/                       # unittest:純驗證 + 真實 Core harness(native_base.py)
```

## 2. Config 模型

### 2.1 Config entry = 一個監控中心實例

- 一個 entry 代表一個監控中心(農場/場域範圍);多實例時卡片以 friendly name 選擇。
- **config subentry = 一台監視裝置**(與 OpenCWB 多作物、uninus-nutrient-tank 相同模式):
  - `device_id`(DeviceSelector)、代表 entity + 代表顯示方式(state/attribute/name + 屬性)、
    子標籤清單 `labels[]`{entity_id, mode, attribute, severity_override}、`group_id`、
  - 身分 = stable `subentry_id`(不依名稱/索引;entity 刪除重建不誤綁)。
- **entry options(全域)**:
  - `severity_rules[]`:有序{type 條件(domain/device_class/條件式), severity, color}
  - `alert_rules[]`:{severity, service, target, data, cooldown_seconds, enabled}
  - `groups{}`:id → {name, 成員由 subentry.group_id 決定}
  - `display_order[]`:subentry id 有序清單(卡片排列模式寫入,經 service)
  - `audit_retention_days`(預設 90)
- Options 部分存在時,以「options 含該鍵」語意讀取,再 fallback 預設;不得以非空 options 假設所有鍵存在。
- 表單數值以 `vol.All(vol.Coerce(int), vol.Range(...))` 限幅;可清除的 EntitySelector 來源用
  `vol.Optional(..., description={"suggested_value": existing or None})`,空字串與未填兩條路徑都要測。

## 3. 後端引擎

### 3.1 等級判定(health/severity_rules)

- 純函數判定器(無 HA 依賴,可單元測試):輸入 entity state/attributes + 規則表 → 輸出等級 + 理由碼。
- 匹配:規則由上而下,先命中即用;`unavailable`/missing entity → offline;unknown 不當作 off。
- 判定結果隨 snapshot 下發;卡片不自行推導規則(避免前後端規則漂移)。

### 3.2 告警 dispatch(alert_rules/alert_dispatch)

- integration 持有 state-change listener(5 秒 tick + state events 雙軌,參考舊 repo M4 模式)。
- 觸發條件:等級進入/維持規則綁定的等級;dispatch 前檢查 cooldown/靜音(**綁定 rule+target 身分**,
  同内容重複 save/新建同 ID 内容須重新明示靜音,參考舊 repo 教訓)。
- service 呼叫:`hass.services.async_call(...)`;service 名稱限已註冊清單(picker 來源);
  target 以 Core `config_validation.TARGET_SERVICE_FIELDS` 驗證;data 以規則 schema 驗證;
  handler 端再驗證一次(UI selector 不可信)。
- automation 綁定 = `homeassistant.turn_on automation.*`(僅觸發);參數化需求引導綁 script(selector 欄位)。
- 測試:以真實 ServiceRegistry 驗證註冊/拒絕/caller context/回應,不只在 captured handler 上呼叫;
  測試環境隔離實體裝置(參考舊 repo fake-handler  hijack 教訓:domain generic services 會排擠 fake)。

### 3.3 稽核記錄(audit_store)

- 每個監視 entity 的狀態變化 → append-only JSONL(時間、entity、舊→新值、等級、連動動作、觸發來源)。
- Store 持久化(ring buffer 上限 + `audit_retention_days` 清理);**不依賴 recorder**。
-  durability:參考舊 repo Store STOP/atomic write 驗證經驗(預寫 journal、讀回驗證、失敗回滾界線)。
- `export_audit` service → CSV;卡片抽屜「最近稽核」為同一資料來源子集。

### 3.4 WebSocket snapshot feed(snapshot_ws)

- 參考舊 repo inventory WS:只投影後端已保存的監控清單(不列全部 entity);
  `device_ids/area_ids/label_ids` 只能縮限範圍;非管理員受 entity read permission 限制;
- payload:bounded JSON 標量(整數限幅、拒絕 non-finite、不內嵌任意巢狀 attributes)、時間戳正規化
  (tzinfo+utc 皆有效才輸出);健康判定與 snapshot builder 共用同一公開 helper(防理由碼漂移)。

## 4. 卡片實作(www/uninus-device-monitor-center-card.js)

- 原生 custom element(`HTMLElement` + shadow DOM、無 bundler;與舊 repo 卡片同構,沿用其
  contract/geometry 測試基礎設施。M1 文件原列「Lit」為名義框架,M2 落地時同步於此)的
  `uninus-device-monitor-center-card`;顯示模式由內部 shell 的 `data-mode` 屬性驅動
  (不用 `:host[...]` 屬性選擇器);`setConfig` 每 class 一次、每次 call 重渲染、未知值 fallback 預設。
- 資料來源:後端 snapshot WS(非直接掃 hass.states 全部);狀態更新即時重渲染。
- 版面:兩模式共用 KPI 表頭 + 篩選列;grid/tiles 皆 `repeat(auto-fill, minmax(...))` 以**卡片自身維度**響應
  (ResizeObserver);抽屜 `min(430px, 94vw)`,對齊 ha-dialog 設計規範;所有算繪值跳脱。
- 排列模式:拖曳把手 + 虛線外框;放開 → 呼叫 `set_display_order` service(後端持久化);排列模式抑制抽屜點擊。
- 設定 ⚙️:跳至 integration Options Flow(卡片不內建第二套設定寫入路徑;顯示模式存卡片 config 屬例外,
  經 `config-changed` + Lovelace Save)。
- 空態/錯誤態:無 entry、未載入、WS 錯誤分别顯示引導;0 裝置時設定入口仍可用。
- 原生 picker 橋接:沿用舊 repo PR#75–#78 教訓(bridge attach retry、late render、catalog reconciliation)。

## 5. 設定 UI(原生 Options Flow)

- `OptionsFlowManager` 主選單五個入口(與 02 §9 五分頁一致),各分頁 subflow 實作;
  裝置增修走 `ConfigSubentryFlow`;刪除裝置需二次確認(原生 confirm)。
- 全部欄位用原生 selector;分頁間導航不寫入;取消不寫入;錯誤時保留已提交值。
- 測試:原生 OptionsFlowManager submit → reopen → cancel/abort、刪除確認、持久化失敗、migration reload。

## 6. 測試策略

| 層 | 工具 | 涵蓋 |
|----|------|------|
| 規則引擎/判定 | pytest(純函數) | 匹配順序、先命中、unavailable/unknown、邊界值 |
| Store/持久化 | pytest(Owned TMPDIR) | 中斷恢復、ring buffer、保留清理、STOP 視窗 |
| Config flow | pytest(原生 flow harness,獨立程序、真實 homeassistant/voluptuous) | 五分頁、subentry CRUD、可清除 selector 雙路徑 |
| Services | pytest(真實 ServiceRegistry) | 註冊、schema 拒絕、caller context、read-back |
| 卡片 contract | node --test + fake DOM(參考舊 repo) | click/input/change/keydown、WS payload、debounce/stale、XSS、dialog lifecycle、50-device render |
| 卡片 geometry | 真實 Chrome gate(REQUIRE_BROWSER=1) | 1920/3840/430px 三尺寸、無水平 overflow、兩主題、排列模式 |
| 實機驗收 | 192.168.1.223(HA 2026.12) | 完整使用者旅程:建 entry → 加 subentry → 卡片顯示 → 告警觸發 → 稽核;注意 dev venv 為 2025.12,跨版 API 先對照 2026.12 原始碼 |
| 文件語言 | zh_hant_scan.py | 所有 zh-Hant 交付物(含 commit message) |

- CI:移植舊 repo `.github/workflows`(ci、hacs、hacs-gate、hassfest);缺瀏覽器時 geometry gate fail closed。
- 版本契約:const.py `CARD_VERSION`、manifest.json `version`、卡片 `CARD_VERSION` 三處同步;
  contract 測試先 RED 再一次 GREEN;release zip 組建後驗證 sha256。

## 7. 里程碑(每個完成後報備驗收,再進下一個)

| 里程碑 | 內容 | 驗收criteria |
|--------|------|--------------|
| M0 | Repo 文件基準(本 commit) | 文件齊、zh-Hant CLEAN、GitHub repo 建立並推送 |
| M1 | Integration 骨架:manifest/const/config entry + subentry CRUD + summary sensor | pytest 綠;原生 subentry UI(項目頁新增/編輯/刪除)可增修刪裝置;sensor 計數正確 |
| M2 | Snapshot WS + 卡片 grid 模式(子卡 + KPI + 篩選 + 抽屜) | 卡片顯示真實 subentry 裝置;抽屜内容與後端一致;contract/geometry 測試綠 |
| M3 | 嚴重等級規則引擎 + 全域規則設定分頁 + 顏色落地 | 規則改動即時反映在卡片;先命中/涵蓋/unavailable 行為正確 |
| M4 | 熱力磚牆模式 + 排列模式(set_display_order service) | 模式切換持久化;拖曳順序重開卡片後保留 |
| M5 | 告警引擎(listener + dispatch + cooldown/靜音)+ 告警規則設定分頁 | 後端 24/7 觸發(不依賴卡片開啟);測試呼叫走真實 ServiceRegistry;實機驗證 |
| M6 | 稽核 Store + 稽核記錄分頁 + CSV 匯出 + 抽屜最近稽核 | 狀態變化產生記錄;重啟後保留;匯出内容正確 |
| M7 | i18n 完整、HACS/Marketplace 發行準備 | zh-Hant/en 無漏字;hacs-gate/hassfest 綠;release 逐項報備後執行 |

## 8. 與舊專案的並存與移轉

- 兩套 integration 網域不同,可同裝於同一 HA;移轉期間舊卡可繼續使用。
- 移植資產時保留 Apache-2.0 授權與出處註記;移植後以本 repo 需求重新驗證,不假設舊行為即新需求。
- 舊 repo 是否封存:由使用者決定;決定前其 bug fix/發行照常(見 00-project-lineage.md)。