# 02 · 方案 E 定案設計(設計基準)

> 使用者於 2026-12-14 確認:**以方案 E 進行實作**;熱力磚牆**不使用暗色背景**,維持與方案 A 同色系、跟隨 HA light/dark 主題。
> 互動式 mockup:`docs/design/proposal-e-confirmed.html`(靜態設計參考,非 production UI)。
> 設計演進:方案 A/B/C(比較)→ 方案 D(A 主體 + 緊湊密度 + 抽屜 + KPI)→ **方案 E(定案:緊湊密度改為顯示模式切換)**。

## 1. 資訊架構(單一 master card)

```
┌ ha-card「UNiNUS 設備監控中心」──────────────────────────────┐
│ 標題 + 顯示計數(目前/總數 + 当前模式)   [顯示模式] [排列模式] [⚙️] │
│ KPI 統計表頭:總裝置│正常│資訊│警告│嚴重│離線│🔔進行中告警        │
│ 篩選列:群組 chips(全部/…) + 搜尋 + (✕ 清除篩選)               │
│ 顯示區(二選一):                                              │
│   A. 卡片網格(auto-fill 子卡)  ⇄  B. 熱力磚牆(auto-fill 磚塊)    │
└──────────────────────────────────────────────────────┘
 clicking 子卡/磚塊 → 右側抽屜(明細 + 稽核 + 告警規則)
```

- 標題列工具:顯示模式切換(🔲 熱力磚牆 ⇄ 🃏 卡片網格)、排列模式(✥)、設定 ⚙️(進入 Options Flow)。
- 卡片寬度自適應:網格以**卡片自身維度** auto-fill(非 viewport);mockup 以 380–1280px 寬度滑桿驗證。

## 2. KPI 統計表頭

| 元素 | 內容 | 互動 |
|------|------|------|
| 總裝置 | 目前篩選後裝置數 | 不可點 |
| 五色計數 | 正常/資訊/警告/嚴重/離線 各 device 數(以其**代表 entity 的判定等級**計) | 點擊 = 篩選該等級(toggle,再點取消) |
| 進行中告警 | 🔔 有 active 告警的裝置告警數合計 | 點擊 = 只顯示有告警裝置 |

- 計數基準:群組 + 搜尋篩選後的清單(**不受**等級/告警篩選影響),避免篩選後計數坍縮。
- 篩選生效時篩選列出現「✕ 清除篩選」。
- 實作注意:等級判定來自後端 snapshot(見 03),卡片不自行推導規則。

## 3. 顯示模式 A:卡片網格(方案 A 主體)

- 版面:`grid-template-columns: repeat(auto-fill, minmax(255px, 1fr))`,gap 12px。
- 子卡解剖(由上而下):
  1. **頂邊 3px 等級色條** + 圖示 + 裝置名稱 + 群組標籤 + 代表 entity 標籤 + 右上等級 chip。
  2. **代表值大字級**(26px,等級色)+ 單位;下列代表 label、顯示模式、備注(如「土壤濕度低於警告門檻」)。
  3. **子標籤清單**:圆點(等級色)+ 名稱 + 數值/單位 + 顯示模式徽章(狀態/屬性:x/僅名稱)。
  4. 頁腳:更新時間 + 🔔 N 告警中(等級色)+ 子標籤數。
- 點擊子卡 → 開抽屜(排列模式下停用,改為拖曳)。

## 4. 顯示模式 B:熱力磚牆(方案 C 風貌、同色系落地)

- 版面:`repeat(auto-fill, minmax(160px, 1fr))`,gap 10px;外層面板底色 `var(--field)`、磚塊 `var(--card)`、
  文字 `var(--text)`/`var(--muted)`、邊框 `var(--border)` — **全部主題變數,無固定深色**(使用者決議)。
- 磚塊解剖:左邊 4px 等級色條 + 圖示 + 名稱 + 状態圆點;代表值 22px(等級色)+ 單位;
  meta 列:代表 entity + N 子標籤 + 🔔N。
- **offline 磚塊:斜紋底標記**(`repeating-linear-gradient`,以 `color-mix(in srgb, var(--sev-offline) 14%, transparent)`
  混色,淺色/深色主題皆清晰)。
- 等級色與方案 A 同一組 var(--sev-*),兩種模式開關切換時色彩語意一致。
- 點擊磚塊 → 同一抽屜;排列模式下磚塊可拖曳。
- 取捨(已接受):磚牆模式不直接顯示子標籤,需點擊抽屜;同寬度可容納裝置數多於網格模式。

## 5. 右側抽屜(明細)

- 觸發:點擊子卡或磚塊;✕ / 點遮罩 / Esc 關閉;排列模式下不觸發。
- 內容 sections(固定順序):
  1. 標題:圖示 + 裝置名 + 等級 chip;副列:群組、代表 entity、更新時間、備注。
  2. **代表 Entity**:大字級數值(等級色)+ 顯示模式。
  3. **子標籤全列**:圆點 + 名稱 + entity id + 數值/單位 + 顯示模式。
  4. **綁定告警規則(此等級)**:🔔 啟用 / 🔕 停用 + service + target;全停用時顯示「此等級目前無生效中的告警動作」。
  5. **最近稽核**:時間、entity、舊→新值、等級 chip、連動動作;「查看完整稽核歷史 →」(連到設定分頁稽核記錄)。
  6. 動作:編輯此裝置(Options Flow)/ 調整子標籤 / 測試告警呼叫。
- 實作:對齊 HA 原生 dialog/drawer 設計規範(mockup 以自有 drawer 呈現)。

## 6. 嚴重等級模型(全域)

| 等級 | zh-Hant | 預設顏色(light) | 用途 |
|------|---------|-----------------|------|
| normal | 正常 | #2e7d32 | 無告警 |
| info | 資訊 | #0288d1 | 注意但不需動作 |
| warning | 警告 | #ef6c00 | 需關注 |
| critical | 嚴重 | #c62828 | 需即時處理 |
| offline | 離線 | #78909c | unavailable/失聯 |

- 顏色可自選(設定分頁「全域嚴重等級規則」);light/dark 主題下均可讀(必要時以主題變體微調,維持同語意)。
- **規則匹配**:以 entity 種類(domain / device_class)為單位,規則由上而下、取先命中;
  子標籤可選「沿用型別規則」或「自訂等級」;`unavailable` 一律為 offline。
- **套用地點(需求 4)**:子卡頂邊與等級 chip、代表值、子標籤圆點、磚塊、KPI 計數、抽屜、稽核列 — 全部同一套顏色。

## 7. 顯示方式(需求 5)

- 三種模式,代表 entity 與每條子標籤各自可選:
  - **僅名稱**:只顯示 entity 名稱(状態以圆點/chip 呈現)。
  - **狀態(state)**:顯示 entity state(+單位,若 entity 有 unit_of_measurement)。
  - **屬性(attribute)**:顯示指定屬性值(屬性選擇器隨模式出現)。
- 值渲染注意事項:正確區分 unknown / unavailable / missing attribute / 數值 0 / false;所有渲染值跳脫(XSS)。

## 8. 排列與排序(需求 8、硬限制 A 替代)

- 「排列模式」toggle:子卡/磚塊出現拖曳把手與虛線外框;拖曳即重排,「完成排列」結束。
- 順序存 **integration storage**(config entry options:`display_order` = subentry id 有序清單),經 integration service 寫入;
  卡片不直接寫後端狀態。
- 群組篩選下拖曳 = 全域順序調整(跨群組一致);兩種顯示模式共用同一順序。
- 顯示模式(grid/wall)存**卡片 config**(`config-changed`,Lovelace 原生 Save 管理),重開 dashboard 記住。

## 9. 設定surface(需求 11、12:HA 原生 Options Flow,五分頁)

1. **📱 裝置與子卡**:已監視裝置表(等級圓點、名稱、群組、代表 entity、子標籤數、狀態、編輯/刪除);
   「＋ 新增裝置(config subentry)」表單:DeviceSelector → 代表 Entity(EntitySelector)→ 代表顯示方式 + 屬性 →
   子標籤列(entity picker + 顯示方式 + 屬性 + 等級規則沿用/自訂 + ✕)→ ＋新增子標籤 → 排序說明 → 取消/儲存。
   > M7 實作註:HA 原生 Options Flow 表單無法建立/刪除 subentry,故 Options 內的裝置頁為**唯讀總覽+管理指引**;
   > 新增/編輯/刪除原生位於整合頁面(`/config/integrations/integration/uninus_device_monitor_center`)的 subentry UI —
   > 設計意圖(原生 selector、subentry 模式)不變,表面位置依原生慣例調整。卡片 ⚙ 直通整合頁面。
2. **🎨 全域嚴重等級規則**:有序表(# / entity 種類 / 條件 / 等級 / 顏色色塊 / 編輯)+ ＋新增規則;
   說明:規則由上而下匹配、顏色全域一致、unavailable 一律 offline。
3. **🔔 告警規則**:表(觸發等級 / service / target / data / 啟用 switch / 測試呼叫)+ ＋新增規則;
   明細表單:觸發等級、Service(SelectSelector 列已註冊 service)、Target(原生 target 驗證)、Data(JSON,後端驗證)、
   冷卻/靜音(預設 30 分鐘)、啟用;說明:後端評估 24/7、allowlist + 驗證邊界、automation 僅可觸發、參數化綁 script。
4. **🏷️ 群組標籤**:群組卡片(名稱、成員數、刪除群組)+ 成員歸屬 switch + ＋新增群組;
   兩種顯示模式共用同一份群組定義。
5. **📋 稽核記錄**:篩選(裝置/等級/保留天數)+ 匯出 CSV + 表(時間、裝置、entity、舊→新、等級、連動動作)。

## 10. 卡片 config 與多實例

```yaml
type: custom:uninus-device-monitor-center-card
display_mode: grid   # grid | wall
# 多個 monitoring center entry 時:instance 選擇(以 friendly name 清單)
```

- `getStubConfig()` 回傳預設 `display_mode: grid`;未知值 falls back 預設。
- 無 entry / 未載入 / 查詢失敗:顯示非互動引導(連到 Settings → Devices & services),不顯示空白卡片。

## 11. i18n 與主題

- 語言:zh-Hant(主)+ en;所有 UI 字串走卡片 i18n map 與 integration translations。
- 主題:全部顏色以 CSS 變數取自主題(含 `body.dark`);mockup 已實測 light/dark 兩主題、磚墙同色系。

## 12. 非目標(本期不做)

- 自動組裝獨立 Lovelace 卡片、dashboard 層拖曳(硬限制 A)。
- 區塊式群組列版面(方案 B 歷史設計)— 群組以篩選 chip + 排序群呈現;若後續需要可再評估。
- 磚牆模式內嵌 KPI(KPI 表頭為兩模式共用,置於卡片頂部)。

## 13. 設計驗證記錄(2026-12-14)

- 真實瀏覽器 smoke test:grid 7 卡、模式切換(wall 顯示/grid 隱藏)、offline 斜紋生效、磚塊點擊開抽屜(5 sections)、
  離線 KPI 篩選、排列模式下磚塊 draggable 且不開抽屜、設定五分頁渲染(p1=7 列/p2=6/p3=4/p4=4 群組/p5=8 筆)、⚙️ 跳設定分頁。
- 視覺檢查:light 與 dark 主題下磚牆皆為主題色系(無固定深色)、severity 色彩可讀、斜紋可見。
- JS `node --check` 通過;zh-Hant 掃描 CLEAN(見 commit)。