# UNiNUS Device Monitoring Center

> **狀態:M2 完成(snapshot WS + 卡片 grid 模式 + KPI/篩選/抽屜);M1(v0.1.0)已部署 `.223`(Marketplace)。**
> 本 repo 為 `ivanlee1007/uninus-device-monitor`(v0.9.6)之**後繼專案**;舊 repo 維持現狀、其 M6 HACS 發行照常進行,是否封存由使用者之後決定。血緣與可重用資產見 [docs/00-project-lineage.md](docs/00-project-lineage.md)。

Home Assistant 裝置健康監控中心:custom integration(`uninus_device_monitor_center`)+ 附帶 Lovelace card。
在使用者選定的裝置上,以**共用 dashboard** 監控健康狀態:device 為單位的子卡、全域嚴重等級顏色規則、
全域告警規則(綁定 HA 已註冊 service)、群組標籤、狀態變化稽核記錄、雙顯示模式(**卡片網格 ⇄ 熱力磚牆**)、
右側明細抽屜、KPI 統計表頭、卡片內拖曳排列。

> ⚠️ **整合網域為 `uninus_device_monitor_center`,不可與舊專案 `uninus_device_monitor` 相同**(同一 HA 實例須可並存/逐步汰換)。

## 文件地圖(開發前必讀,防止偏離目標)

| 文件 | 內容 |
|------|------|
| [docs/01-requirements.md](docs/01-requirements.md) | **原始 12 項需求(逐字)+ 可行性判定 + 兩條硬限制**(需求基準,任何變更須經使用者核准) |
| [docs/02-design-proposal-e.md](docs/02-design-proposal-e.md) | **方案 E 定案設計細節**(唯一設計基準:版面、雙模式、抽屜、KPI、設定分頁) |
| [docs/03-implementation-plan.md](docs/03-implementation-plan.md) | 技術架構、config 模型、後端引擎、卡片實作、測試與里程碑 |
| [docs/00-project-lineage.md](docs/00-project-lineage.md) | 與舊專案的關係、取代決議、可重用資產清單 |
| [docs/design/proposal-e-confirmed.html](docs/design/proposal-e-confirmed.html) | 方案 E 互動式 mockup(**靜態設計參考,非 production UI**) |
| [docs/design/proposals-abc-history.html](docs/design/proposals-abc-history.html) | 方案 A/B/C + 設定預覽歷史比較(設計演進記錄) |

## 核心架構決策(摘要;理由見各文件)

1. **單一 master card + 每 device 一個 config subentry 動態渲染子卡。** HA 無官方 API 讓第三方自動在
   Lovelace dashboard 插入/刪除/拖曳獨立卡片(硬限制 A);子卡增減只改 integration 設定,卡片即時自動更新。
2. **排列順序存 integration storage**,透過卡片內「排列模式」拖曳;顯示模式(網格/磚牆)存卡片 config
   (`config-changed`),重開 dashboard 會記住。
3. **告警規則由 integration 後端評估**(state-change listener),24/7 生效、不依賴 dashboard 開否(硬限制 B);
   service 名稱經 picker 選擇、target/data 後端驗證;automation 無法帶參數,需參數化時綁 script(selector 欄位)。
4. **稽核記錄存 integration 自有 Store**(JSONL ring buffer、可設保留天數、CSV 匯出);HA recorder 預設不記錄
   自訂事件,不依賴 recorder。
5. **熱力磚牆與卡片網格同色系、跟隨 HA light/dark 主題**(使用者 2026-12-14 決議:不使用方案 C 的固定深色背景);
   offline 以斜紋標記,淺色/深色主題皆清晰。
6. **設定surface 使用 HA 原生 Options Flow**(config subentry + 原生 selector),五分頁:裝置與子卡 /
   全域嚴重等級規則 / 告警規則 / 群組標籤 / 稽核記錄。

## 開發驗證

```bash
# 單元測試 + 真實 Core config-flow 測試
# (需安裝 homeassistant 的 venv;本機使用 uninus-water-control 的 .venv,HA 2025.12)
python -m unittest discover -s tests -v

# Lint / 語法 / JSON
ruff check .
python -m compileall -q custom_components tests
python -m json.tool custom_components/uninus_device_monitor_center/manifest.json

# 卡片(M2 起):語法 + contract(fake DOM)+ geometry(真實 Chrome,fail closed)
node --check custom_components/uninus_device_monitor_center/www/uninus-device-monitor-center-card.js
node --test tests/card.test.cjs
node --test tests/card.geometry.test.cjs   # 本機需 Chrome;無瀏覽器時用 REQUIRE_BROWSER=1 強制 fail closed
```

- CI(GitHub Actions)三腿:`verify`(HA 2025.12.0 下限,Python 3.13,需 pin `aiodns==3.5.0`+`pycares==4.11.0`)+ `ha-target-2026`(HA 2026.12.0、Python ≥3.14.2、`.223` 對齊,probatio 序列化守衛在該腿實際執行)+ `card`(node 20:contract + Chrome geometry,fail closed)。
  目標主機 `.223` 為 HA 2026.12.2。跨版 API 差異已對照原始碼確認並由雙腿測試覆蓋
  (subentry flow 簽名一致;2026.12 需 `device_registry.async_setup`、表單序列化經 `cv.custom_serializer`,見 tests/native_base.py 註解)。
- 所有 zh-Hant 交付物(含 commit message)提交前過 `zh_hant_scan.py`。

## 授權

Apache-2.0(與舊專案一致)。