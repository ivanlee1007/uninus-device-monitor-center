# 00 · 專案血緣與取代決議(Project Lineage)

> 記錄新舊專案關係,避免後續開發搞混兩個 repo 的界線。本文件由 2026-12-14 使用者決議產生。

## 舊專案:`ivanlee1007/uninus-device-monitor`

- **現況(2026-12-14)**:PUBLIC,`uninus_device_monitor` 整合 + `uninus-device-monitor-card` 單卡,v0.9.6。
- 功能:管理者保存監控清單(不預設監控任何 entity)、確定性健康判定(`health.py`)、inventory WebSocket 投影、
  A 色彩矩陣 / B 區域泳道 / C 告警指揮台三種顯示、設備詳情 dialog(同一 stable `device_id`)、
  M4 數值規則 + 持久 active/resolved 記錄 + 5 秒 tick、M5C 指定監控清單 + **已註冊 service 告警(靜態參數與 target)** +
  orphan 健康投影、count-only summary sensor。
- 驗收:`.223:8123` 實機驗收 2026-12-12 完成(證據在舊 repo `docs/evidence/m5-live-acceptance-20261212/`);
  M6 HACS 發行準備進行中(版本契約 0.7.0、release zip 腳本與 CI 就緒;tag/release 屬外部副作用、逐項報備後執行)。
- 本地 clone:`D:\UNiNUS Projects\uninus-device-monitor`(feature/m4-durable-alerting,有未提交變更)、
  `D:\UNiNUS Projects\uninus-device-monitor-m5`(chore/release-v0.9.6)。

## 新專案(本 repo):`uninus-device-monitor-center`

- **網域:`uninus_device_monitor_center`**(與舊網域不同;兩套整合可在同一 HA 實例並存,便于漸進汰換)。
- 需求基準:使用者 2026-12-14 提出之 12 項需求(見 [01-requirements.md](01-requirements.md))。
- 設計基準:方案 E(見 [02-design-proposal-e.md](02-design-proposal-e.md))。

## 使用者決議(2026-12-14)

1. **建新 repo** 進行方案 E 實作;原專案要求與方案 E 實做細節全部記錄於本 repo 文件,防止後續開發偏離目標。
2. **舊 repo 標記為被新專案取代**(以文件記錄方式,即本文件與 README banner);**舊 repo 本身不改動**,
   其 M6 HACS 發行照常進行;**是否封存舊 repo 由使用者之後決定**。
3. 在決定封存前,舊 repo 的 bug fix / 發行作業仍可在舊 repo 進行;但**新功能一律開發於本 repo**。

## 可自舊專案重用的資產(移植時保留出處與授權 Apache-2.0)

| 資產 | 舊位置 | 用途 |
|------|--------|------|
| 確定性健康判定器 | `health.py`(無 HA 依賴) | 嚴重等級規則引擎的判定核心參考 |
| 持久告警 Store 模式 | durable alert store / `operation_policy_store_ha.py` | 稽核記錄 Store、告警規則持久化(含 STOP 中斷驗證教訓) |
| inventory WebSocket 投影 | `inventory_ha.py` | 監控清單投影 + entity read permission 過濾 |
| 規則通知/冷卻靜音 | `alerting_ha.py`、`rule_notifications_ha.py` | 告警規則 dispatch、cooldown/mute 綁定 rule/target 身分 |
| 卡片測試 harness | `tests/card.test.cjs`、card.geometry.test.cjs、真實 Chrome gate | 卡片 contract/geometry 測試骨幹 |
| CI / HACS gate | `.github/workflows/`(ci、hacs、hacs-gate、hassfest)、release zip 腳本 | 直接移植 |
| 版本契約流程 | version-contract 測試,const/manifest/CARD_VERSION 三處同步 | 發行紀律 |
| 原生 picker 橋接教訓 | PR#75–#78(native picker bridge attach retry 等) | 卡片內原生 picker 整合 |

## 界線規則(防止偏離)

- 新陳代謝僅發生在本 repo;舊 repo 除使用者明示外不修改。
- 本 repo 的任何需求變更(含 12 項需求、方案 E 設計)必須先更新 [01](01-requirements.md) /
  [02](02-design-proposal-e.md) 文件並經使用者核准,再動程式碼。
- 舊 repo 已實作且與本需求重疊的功能(監控清單、service 告警、健康判定),移植時**對照本 repo 需求重新驗證**,
  不假設舊行為即新需求。