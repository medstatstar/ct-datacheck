#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 Pinnacle 21 公开规则全集生成 DC/CORE → P21 精选映射表（G12，开发期一次性工具）。

依据：
- ct-base/references/pinnacle21_validation_rules/SDTM.json（566 条 SDTM 规则，
  2026-10-14 抓取自 Certara Pinnacle 21 Community 公开规则库）；
- ct-base/BASE.md §17.9 / docs/08：DC 输出须带 CG-ID/CORE-ID 风格权威编号，
  P21 rule ID 是核查口径的对外通行编号。

纪律：
- **只做精选语义映射**（人工判定 confidence：exact=语义同构 / related=相关不等同）；
  P21 无对应规则的 DC 条目如实留空，绝不编造编号。
- 产物 references/p21_rule_map.json 只存被引用规则的快照（code/message/三机构严重度），
  不复制 566 条全集——发布包保持精简且自包含。
- 本脚本仅为开发期构建工具；引擎运行期只读 references/p21_rule_map.json（离线）。

运行：C:/Tools/anaconda3/python.exe scripts/build_p21_map.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
P21_SDTPATH = os.path.abspath(os.path.join(
    HERE, '..', '..', 'ct-base', 'references', 'pinnacle21_validation_rules', 'SDTM.json'))
OUT_PATH = os.path.join(HERE, '..', 'references', 'p21_rule_map.json')

# 人工精选映射：DC/CORE → P21 SDTM 规则编号。
# exact  = 语义同构（同一检查的不同实现口径）
# related = 相关但不等同（部分重叠 / 范围不同）
SELECTED = {
    'DC.001': [('SD0056', 'exact'), ('SD0002', 'exact')],      # Required 变量缺失 / null
    'DC.002': [('SD0083', 'exact'), ('SD0005', 'related')],    # DM.USUBJID 重复 / --SEQ 重复
    'DC.003': [('SD1504', 'related')],                          # 值越界（VALTRG vs VALMIN/MAX）
    'DC.004': [('SD0003', 'related')],                          # ISO 8601（日期逻辑的格式基础）
    'DC.005': [('SD0003', 'exact'), ('SD1011', 'exact')],      # Invalid ISO 8601 value
    'DC.006': [('SD0064', 'exact')],                           # Subject not present in DM
    'DC.007': [('CT2001', 'related'), ('CT2002', 'related')],  # 非可扩展 / 可扩展 codelist
    'DC.103': [('SD0080', 'related')],                          # AE start after latest Disposition
    'DC.105': [('SD0014', 'related'), ('SD0035', 'related')],  # --DOSE 负值 / --DOSU 缺失
    'DC.101': [('SD1256', 'exact'), ('SD1253', 'related')],    # DTHFL vs DSDECOD=DEATH / DD
    'DC.110': [('SD0090', 'related'), ('SD0091', 'related'), ('SD0009', 'related')],
    'CORE':   [('SD0064', 'related'), ('CT2001', 'related')],
}


def main():
    if not os.path.exists(P21_SDTPATH):
        print('[失败] P21 规则库不存在：%s' % P21_SDTPATH, file=sys.stderr)
        return 1
    with open(P21_SDTPATH, encoding='utf-8') as f:
        all_rules = {r['code']: r for r in json.load(f)['data']}

    out_map = {}
    snapshot = {}
    missing = []
    for dc_id, entries in SELECTED.items():
        resolved = []
        for code, confidence in entries:
            r = all_rules.get(code)
            if r is None:
                missing.append(code)
                continue
            resolved.append({'code': code, 'confidence': confidence})
            if code not in snapshot:
                snapshot[code] = {
                    'code': code,
                    'message': r.get('message', ''),
                    'severity_fda': r.get('severity-fda', ''),
                    'severity_pmda': r.get('severity-pmda', ''),
                    'severity_nmpa': r.get('severity-nmpa', ''),
                    'standard': 'SDTM',
                }
        out_map[dc_id] = resolved

    if missing:
        print('[警告] P21 中未找到编号：%s（已跳过）' % ', '.join(missing))

    doc = {
        'metadata': {
            'version': '1.0',
            'generated': '2026-10-19',
            'source': 'ct-base/references/pinnacle21_validation_rules/SDTM.json '
                      '(Certara Pinnacle 21 Community 公开规则库, 2026-10-14 抓取)',
            'note': 'DC/CORE → P21 精选语义映射；confidence=exact 语义同构 / related 相关不等同；'
                    'P21 无对应规则的 DC 条目如实留空，不编造编号。',
        },
        'map': out_map,
        'snapshot': snapshot,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    n_pairs = sum(len(v) for v in out_map.values())
    print('[完成] %d 条 DC/CORE → %d 个 P21 规则映射已写出：%s'
          % (len(out_map), n_pairs, OUT_PATH))
    return 0


if __name__ == '__main__':
    sys.exit(main())
