## ct-datacheck · ctqa 测试结论：红灯 · 禁止交付

| 通过 | 失败 | 告警 | 跳过 | 用例异常 | 耗时 |
|---|---|---|---|---|---|
| 416 | 1 | 1 | 1 | 0 | 79.6s |

### 阻断项

| 级别 | 层 | 用例 | 定位 | 详情 |
|---|---|---|---|---|
| P1 | W0 | JS 字符串无中文残留 | C:\Users\Wintone\.workbuddy\skills\ct-datacheck\workbench\index.html | 44 处静态 JS 字符串含中文（另有 4 处动态模板待复核）：L367 {"id":"CORE","name":"CORE 规则引擎 CDISC 合规校验","sev":" \| L368 {"id":"DC.001","name":"缺 |

### 分层结果

| 层 | 套件 | PASS | FAIL | WARN | SKIP | ERR |
|---|---|---|---|---|---|---|
| W0 | 静态结构与契约 | 13 | 1 | 1 | 0 | 0 |
| W1 | 静态代码分析 | 6 | 0 | 0 | 0 | 0 |
| W1 | 规则引擎 / Monitor / Checklist / 引擎 API / 出处分辨 / Coze 后端（pytest 逐条） | 397 | 0 | 0 | 0 | 0 |
| W1_CLI | CLI 契约（零后端行为判据） | 0 | 0 | 0 | 1 | 0 |