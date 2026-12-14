# 01 · 原始需求與可行性判定(需求基準)

> 本文件是**需求基準(baseline)**。第 1 節為使用者原文(2026-12-14,逐字保留);第 2 節為可行性評估結論;
> 第 3 節為兩條硬限制及其標準替代做法。任何需求變更必須先修訂本文件並經使用者核准。

## 1. 原始需求(逐字記錄)

### 目標

創建一個 homeassistant integration 和一個附帶的 lovelace dashboard(card) 用來監控 ha 裡面所選定設備的健康狀態

### 需求

1. 有一個共用的 dashboard, 上面可以顯示以 device 為單位的子卡片
2. User 可以自由選擇(新增/刪除/編輯)所要監視的 device, 由系統自動創建該 device 的子卡片
3. User 可以選擇某一個該 device 的 entity 代表該子卡片本身, 另外還可以自由選擇該 device 的那些其他不定數量的 entity（or attribute) 要標注在子卡片上作為子標籤
4. User 可以為每一種類的 entity 設定共用的嚴重等級顏色標示規則(全域規則), 不同 severity level 需要顯示為什麼顏色(嚴重等級), 這些嚴重等級顏色的規則套用在每一張子卡和子卡內的子標籤上
5. 每一個顯示的 entity（子卡和子標籤）, user 可以自由決定是只要顯示 entity 名稱就好, 還是顯示任何使用者決定要顯示的該 entity value or entity attribute
6. User 可以指定全域的告警規則(option), 這些告警規則附加在上面第 4 點中的每一種嚴重等級裡面, 每一個告警規則實際上是綁定某一種 ha 內建的 service or automation 呼叫
7. Dashboard 裡面的子卡片排列必須做到畫面寬度自適應
8. 每一張子卡片 user 可以自由移動位置和排列順序
9. User 可以新增群組標籤, 並指定哪一些子卡屬於該群組, 同群組的子卡片會顯示在 dashboard 同一個區塊內
10. 對每一個 device 的變化狀態產生適當的稽核記錄
11. Dashboard 有分頁標籤用來歸類不同的設定功能
12. Dashboard 的設定功能需盡量使用 ha 原廠的 UI 元件;整個 integration 和 lovelace 卡片必須符合 ha 原廠設計規範

### 結論(使用者要求)

研議以上需求是否可行,提出不可行的部分和不可行的原因。若是皆可行,提出 3 種 dashboard 的設計方案預覽,顯示給我看
→ 已完成:可行性判定如下;3 方案預覽見 `docs/design/proposals-abc-history.html`;其後演進為方案 D、方案 E(定案,見 [02-design-proposal-e.md](02-design-proposal-e.md))。

## 2. 可行性判定

| # | 需求 | 判定 | 說明 |
|---|------|------|------|
| 1 | 共用 dashboard + device 子卡 | ✅ 可行 | 單一 master card 動態渲染子卡 |
| 2 | 新增/刪除/編輯監視裝置,自動創建子卡 | ✅⚠️ 可行(有架構替代) | 每 device 一個 config subentry(stable ID、可同名、數量不限);「自動創建**獨立 Lovelace 卡片**」不可行,見硬限制 A |
| 3 | 代表 entity + 不定數 entities/attributes 子標籤 | ✅ 可行 | EntitySelector + 屬性選擇;實作須處理 unknown / unavailable / missing attribute / 數值 0 / 布尔 false |
| 4 | 全域嚴重等級顏色規則(依 entity 種類) | ✅ 可行 | Options 全域規則,依 domain / device_class 匹配,由上而下取先命中;子卡、子標籤、磚塊、KPI、抽屜共用同一套顏色 |
| 5 | 每 entity 自選顯示:名稱 / state / attribute | ✅ 可行 | 代表 entity 與每條子標籤個別設定顯示模式 |
| 6 | 全域告警規則綁定 service/automation | ⚠️ 部分限制 | 見硬限制 B:後端評估、service picker + 驗證、automation 不可帶參數 |
| 7 | 畫面寬度自適應 | ✅ 可行 | auto-fill grid(卡片自身維度響應,非 viewport) |
| 8 | 子卡自由移動排序 | ✅⚠️ 可行(有架構替代) | dashboard 上拖曳不可行(硬限制 A);卡片內「排列模式」拖曳、順序存 integration storage |
| 9 | 群組標籤、同群組同區塊 | ✅ 可行 | 群組定義存 integration;方案 E 以群組篩選 chip + 排序群呈現(區塊式列為方案 B 歷史設計) |
| 10 | 狀態變化稽核記錄 | ✅ 可行 | integration 自有 Store(JSONL ring buffer、保留天數、CSV 匯出);不依賴 recorder |
| 11 | 分頁設定 + 原厂 UI 元件 | ✅ 可行 | 原生 Options Flow(五分頁),全部原生 selector |
| 12 | 符合 HA 原廠設計規範 | ✅ 可行 | ha-card、主題 vars(含 light/dark)、原生表單模式、原生 dialog/drawer 對齊 |

## 3. 硬限制與替代做法(不可行的部分與原因)

### 硬限制 A:Lovelace dashboard 內容無法由第三方自動組裝

**不可行部分**:「由系統自動創建該 device 的子卡片」若解讀為自動在 dashboard 插入**獨立的 Lovelace 卡片**,
以及「子卡片在 dashboard 上自由拖曳排位」— 兩者皆不可行。

**原因**:HA 的 dashboard 內容由使用者自管的 storage(YAML 或 storage mode)擁有;Core 沒有提供官方 API
允許自訂 integration/card 程式化地新增、刪除、重排 dashboard 項目。直接寫 lovelace storage 屬未支援行為,
會隨 Core 版本與 storage 模式變更而損壞。

**替代做法(已定案)**:
- 單一 master card 依 integration 設定(每 device 一個 config subentry)**動態渲染子卡**;
  新增/刪除監視裝置只改 integration 設定(Options Flow),子卡即時自動增生/移除 — 對使用者的「自動創建」體驗等價。
- 排列順序於卡片內「排列模式」拖曳,順序存 integration storage;卡片重渲染即生效。
- 顯示模式(卡片網格 ⇄ 熱力磚牆)存卡片 config(`config-changed`),由 Lovelace 原生 Save 管理。

### 硬限制 B:告警規則的評估位置與 service 綁定邊界

**限制 1 — 評估位置**:告警若只在卡片側評估,僅在 dashboard 開啟時生效。
→ **做法:integration 後端 state-change listener 評估嚴重等級並 dispatch 告警,24/7 生效、不依賴卡片開啟**;
卡片只顯示結果。需實作 cooldown/靜音(綁定 rule+target 身分)與去重,避免告警風暴。

**限制 2 — service 綁定不是自由文字**:「綁定任意 service」若開放自由輸入 service 名稱 + 任意 data,
等同讓 dashboard 設定者致動任何已註冊服務(安全風險)。
→ **做法:service 名稱經原生 SelectSelector(列出已註冊 service)選擇;target 用原生 target 驗證;
data 欄位後端 schema 驗證;保守 allowlist 為預設政策,明確授權的註冊 service 設計保留可撤銷的管理者委派空間**。

**限制 3 — automation 無法帶參數**:「automation 呼叫」只能被觸發開/關(`homeassistant.turn_on automation.*`),
automation 本身不接收任意 data。
→ **做法:需要帶參數的告警動作綁定 script(selector 欄位可帶資料)或以事件觸發;純觸發型automation 仍可直接綁定**。

### 其他實作注意(非硬限制)

- 稽核持久化:HA recorder 預設不記錄自訂事件;稽核記錄由 integration 自有 Store 保存(需求 10 的「適當」定義:
  時間、entity、舊→新值、觸發等級、連動動作;ring buffer 上限 + 保留天數 + CSV 匯出)。
- 「entity 種類」的定義:需求 4 的種類 = domain / device_class 組合;允許 per-entity 覆寫(自訂等級)但增加設定複雜度,
  方案 E 以「沿用型別規則 / 自訂等級」兩級处理。
- 顯示值形別:unknown、unavailable、missing attribute、數值 0、false 須正確區分;所有渲染值跳脫(XSS)。