#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sync_coze_engine.py — ct-datacheck 引擎闭包 → 统一 Coze 镜像（幂等生成）。

背景：统一 Coze 镜像按信封 `skill` 字段路由 sdtm / adam / datacheck。按
`scripts/dc_engine_api.py` 模块说明的既定设计，datacheck 引擎以 vendored 闭包
形式进镜像，经 `run_envelope(envelope) -> result` 单入口分发；本脚本负责生成
该闭包，避免手工维护第二份引擎代码。

单一真源：本技能 `scripts/*.py` + `references/*`（零外部依赖，纯标准库）。
生成物目标：`<skills>/ct-sdtm/adapters/coze/datacheck_pkg/{scripts,references}/`

为什么是独立子目录：镜像 `scripts/` 顶层已有 SDTM 引擎模块，平铺会撞名；
同时必须保持 `scripts/` 与 `references/` 同级，因为 `datacheck_build.py` 用
`HERE/../references` 解析 `core_rules_cache.json` / `p21_rule_map.json` /
`rule_schema.json` / `clinical_ranges.json`。

纪律：只新增/更新同名生成物，**不删除目标目录内任何既有文件**；逐文件 MD5
复核，并输出 `MANIFEST.json` 供部署方校验包完整性。

用法：
  python scripts/sync_coze_engine.py --check   # 只读；列出漂移，退出码 1=需同步
  python scripts/sync_coze_engine.py           # 生成/更新 + MD5 复核
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
SKILLS_ROOT = SKILL.parent
COZE_ROOT = SKILLS_ROOT / "ct-sdtm" / "adapters" / "coze"
PKG = COZE_ROOT / "datacheck_pkg"

SELF = Path(__file__).name
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".git"}
SKIP_SUFFIX = {".pyc", ".pyo"}

README_TEXT = """# datacheck_pkg · 生成物，请勿手改

本目录由 `ct-datacheck/scripts/sync_coze_engine.py` 从
`ct-datacheck/{scripts,references}` 生成，随统一 Coze 镜像一起部署。

- **单一真源**：`~/.workbuddy/skills/ct-datacheck/scripts/` 与 `references/`
- **同步**：`python ct-datacheck/scripts/sync_coze_engine.py [--check]`
- **消费方**：`src/datacheck_engine.py` 把本目录 `scripts/` 加入 sys.path 后，
  调用 `dc_engine_api.run_envelope`；`handler.py` 按 `skill=datacheck` 路由。
- **完整性**：`MANIFEST.json` 记录每个相对路径的 MD5，可用于部署后自检。
- 目录布局（`scripts/` 与 `references/` 同级）不可改：`datacheck_build.py`
  以 `HERE/../references` 读取规则数据。
"""

MANIFEST_NAME = "MANIFEST.json"
README_NAME = "README.md"


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def collect() -> dict[str, Path]:
    """返回 {相对路径: 源绝对路径}，相对路径以 scripts/ 或 references/ 开头。"""
    out: dict[str, Path] = {}
    for sub, suffix in (("scripts", ".py"), ("references", None)):
        root = SKILL / sub
        if not root.is_dir():
            raise SystemExit("[sync] 源目录不存在：%s" % root)
        for p in sorted(root.rglob("*")):
            if not p.is_file() or any(d in SKIP_DIRS for d in p.relative_to(root).parts):
                continue
            if p.suffix in SKIP_SUFFIX:
                continue
            if suffix is not None and p.suffix != suffix:
                continue
            if sub == "scripts" and p.name == SELF:
                continue
            out["%s/%s" % (sub, p.relative_to(root).as_posix())] = p
    return out


def aux_files(files: dict[str, Path]) -> dict[str, str]:
    manifest = {
        "source_skill": "ct-datacheck",
        "generated_by": "ct-datacheck/scripts/sync_coze_engine.py",
        "layout": "scripts/ + references/ 同级（datacheck_build.load_cfg 路径契约）",
        "files": {rel: md5(src) for rel, src in sorted(files.items())},
    }
    return {
        MANIFEST_NAME: json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        README_NAME: README_TEXT,
    }


def text_md5(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def check(files: dict[str, Path], aux: dict[str, str]) -> list[str]:
    diffs = []
    for rel, src in sorted(files.items()):
        dst = PKG / rel
        if not dst.is_file():
            diffs.append("MISSING  %s" % rel)
        elif md5(dst) != md5(src):
            diffs.append("CHANGED  %s" % rel)
    for name, text in sorted(aux.items()):
        dst = PKG / name
        if not dst.is_file():
            diffs.append("MISSING  %s" % name)
        elif dst.read_text(encoding="utf-8") != text:
            diffs.append("CHANGED  %s" % name)
    return diffs


def apply(files: dict[str, Path], aux: dict[str, str]) -> int:
    PKG.mkdir(parents=True, exist_ok=True)
    written = 0
    for rel, src in sorted(files.items()):
        dst = PKG / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.is_file() or md5(dst) != md5(src):
            shutil.copy2(str(src), str(dst))
            written += 1
    for name, text in sorted(aux.items()):
        dst = PKG / name
        if not dst.is_file() or dst.read_text(encoding="utf-8") != text:
            dst.write_text(text, encoding="utf-8")
            written += 1
    return written


def verify(files: dict[str, Path], aux: dict[str, str]) -> None:
    bad = []
    for rel, src in sorted(files.items()):
        dst = PKG / rel
        if not dst.is_file() or md5(dst) != md5(src):
            bad.append(rel)
    for name, text in sorted(aux.items()):
        dst = PKG / name
        if not dst.is_file() or text_md5(dst.read_text(encoding="utf-8")) != text_md5(text):
            bad.append(name)
    if bad:
        raise SystemExit("[sync] MD5 复核失败：%s" % ", ".join(bad))


def main() -> int:
    ap = argparse.ArgumentParser(description="同步 ct-datacheck 引擎闭包到统一 Coze 镜像")
    ap.add_argument("--check", action="store_true", help="只读校验，不写任何文件")
    args = ap.parse_args()

    files = collect()
    aux = aux_files(files)
    target_ok = COZE_ROOT.is_dir()
    print("[sync] 真源  : %s" % SKILL)
    print("[sync] 目标  : %s" % PKG)
    print("[sync] 文件  : %d 个（scripts/*.py + references/*）+ 2 个生成物" % len(files))
    if not target_ok:
        print("[sync] ABORT: Coze 镜像目录不存在：%s" % COZE_ROOT)
        return 2

    diffs = check(files, aux) if PKG.is_dir() else \
        ["MISSING  %s" % r for r in sorted(list(files) + list(aux))]

    if args.check:
        if not diffs:
            print("[sync] CHECK OK: 闭包与真源逐文件一致（%d 文件）" % len(files))
            return 0
        print("[sync] CHECK DRIFT: %d 处" % len(diffs))
        for d in diffs[:30]:
            print("        " + d)
        if len(diffs) > 30:
            print("        ... 另有 %d 处" % (len(diffs) - 30))
        return 1

    n = apply(files, aux)
    verify(files, aux)
    print("[sync] APPLIED: 写入/更新 %d 个文件" % n)
    print("[sync] VERIFY OK: %d 个源文件 + 2 个生成物逐字节一致（未删除任何既有文件）" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
