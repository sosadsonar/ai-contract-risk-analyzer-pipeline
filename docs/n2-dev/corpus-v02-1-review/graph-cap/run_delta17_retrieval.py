#!/usr/bin/env python3
"""Portable Graph Cap 12-fixture + 70-case Delta17 V3 regression & budget runner (NO LLM calls)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


V3_BASE_DATA_GRAPH_SHA256 = "9fabf67eb7c9f0250a4bba3de295e6cd95f36fb8a821f00182c97f663d308613"

PRE_PATCH_SNAPSHOT_LOG = "PRE_PATCH_EXIT=1\n[FAIL] FIX_01_STEM_OVER_CHILD_CAP (stem nhiều con vượt cap): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=1.26 failures=['missing_audit_telemetry_in_expand']\n[FAIL] FIX_02_MULTI_SEED_SAME_STEM (nhiều seed cùng stem): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=1.06 failures=['missing_audit_telemetry_in_expand']\n[PASS] FIX_03_CYCLE_AND_SELF_REF (cycle / self-reference): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=0.75 failures=[]\n[PASS] FIX_04_REVERSE_EDGES (cạnh reverse): len=8 fallback=False added_by_stem={'SYN:art2:cl1': 2} audit=UNSUPPORTED elapsed_ms=0.75 failures=[]\n[PASS] FIX_05_EFFECTIVE_DATES (điểm con hết hiệu lực/tương lai): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=0.66 failures=[]\n[FAIL] FIX_06_DUPLICATE_IDS (ID trùng): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=0.27 failures=[\"duplicate_ids_in_result: ['SYN:art1:cl2', 'SYN:art1:cl2', 'SYN:art1:cl1', 'SYN:art1:cl1', 'SYN:art2:cl1', 'SYN:art2:cl1:pta', 'SYN:art2:cl1:ptb', 'SYN:art90:cl1']\"]\n[PASS] FIX_07_ALREADY_IN_SEED_OR_POOL (ứng viên đã có trong seed/pool): len=8 fallback=False added_by_stem={'SYN:art2:cl1': 1} audit=UNSUPPORTED elapsed_ms=0.83 failures=[]\n[PASS] FIX_08_TITLE_STEM_VS_NORMATIVE_PARENT (cha chỉ tiêu đề và cha có quy phạm): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=1.07 failures=[]\n[PASS] FIX_09_EMPTY_QUERY (truy vấn rỗng): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=0.29 failures=[]\n[PASS] FIX_10_TIE_BREAK_DETERMINISM (điểm đồng hạng): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=0.56 failures=[]\n[PASS] FIX_11_LEGACY_CALLER_NO_QUERY_TEXT (caller không truyền query_text): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=0.45 failures=[]\n[FAIL] FIX_12_FALLBACK_AND_MULTI_STEM_CAP (fallback & ngân sách tổng nhiều stem): len=8 fallback=False added_by_stem={} audit=UNSUPPORTED elapsed_ms=1.00 failures=['missing_audit_telemetry_in_expand']"

V3_PRE_70_SNAPSHOT = {
  "D17_01_POS_OT98_1_2411__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art98:cl3|BLLD2019:art98:cl2|NQ28_2026:art2:cl1|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl1:ptb|BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl1:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_01_POS_OT98_1_2411__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art98:cl3|BLLD2019:art98:cl2|NQ28_2026:art2:cl1|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl1:ptb|BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl1:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_01_CTRL_OT98_1__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl3|BLLD2019:art98:cl1:ptb|NQ28_2026:art2:cl1|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl2|BLLD2019:art98:cl1:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_01_CTRL_OT98_1__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl3|BLLD2019:art98:cl1:ptb|NQ28_2026:art2:cl1|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl2|BLLD2019:art98:cl1:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_02_POS_OT_NIGHT__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art98:cl3|BLLD2019:art98:cl2|BLLD2019:art95:cl3|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl1:pta|BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl1:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_02_POS_OT_NIGHT__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art98:cl3|BLLD2019:art98:cl2|BLLD2019:art95:cl3|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl1:pta|BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl1:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_02_CTRL_OT_NIGHT__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art98:cl3|BLLD2019:art98:cl2|BLLD2019:art95:cl3|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl1:pta|BLLD2019:art98:cl1:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_02_CTRL_OT_NIGHT__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art98:cl3|BLLD2019:art98:cl2|BLLD2019:art95:cl3|BLLD2019:art106|BLLD2019:art98:cl1|BLLD2019:art98:cl1:ptc|BLLD2019:art98:cl1:pta|BLLD2019:art98:cl1:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_03_POS_DEDUCT_GOAL__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art102:cl1|BLLD2019:art94:cl2|BLLD2019:art101:cl2|BLLD2019:art102:cl3|BLLD2019:art94:cl1|BLLD2019:art97:cl4|BLLD2019:art102:cl2|BLLD2019:art95:cl3",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_03_POS_DEDUCT_GOAL__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art102:cl1|BLLD2019:art94:cl2|BLLD2019:art101:cl2|BLLD2019:art102:cl3|BLLD2019:art94:cl1|BLLD2019:art97:cl4|BLLD2019:art102:cl2|BLLD2019:art95:cl3",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_03_CTRL_PAY_METHOD__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art96:cl2|BLLD2019:art97:cl4|BLLD2019:art21:cl1:ptđ|BLLD2019:art35:cl2:ptb|BLLD2019:art24:cl2|BLLD2019:art26|BLLD2019:art94:cl1|BLLD2019:art98:cl3",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_03_CTRL_PAY_METHOD__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art96:cl2|BLLD2019:art97:cl4|BLLD2019:art21:cl1:ptđ|BLLD2019:art35:cl2:ptb|BLLD2019:art24:cl2|BLLD2019:art26|BLLD2019:art94:cl1|BLLD2019:art98:cl3",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_04_POS_DEDUCT_REASON__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art102:cl1|BLLD2019:art95:cl3|BLLD2019:art94:cl1|BLLD2019:art102:cl3|BLLD2019:art102:cl2|BLLD2019:art26|BLLD2019:art21:cl1:ptđ|BLLD2019:art94:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_04_POS_DEDUCT_REASON__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art102:cl1|BLLD2019:art95:cl3|BLLD2019:art94:cl1|BLLD2019:art102:cl3|BLLD2019:art102:cl2|BLLD2019:art26|BLLD2019:art21:cl1:ptđ|BLLD2019:art94:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_04_CTRL_DEDUCT_REASON__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art102:cl1|BLLD2019:art95:cl3|BLLD2019:art102:cl3|BLLD2019:art102:cl2|BLLD2019:art129:cl1|BLLD2019:art26|BLLD2019:art94:cl1|BLLD2019:art21:cl1:ptđ",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_04_CTRL_DEDUCT_REASON__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art102:cl1|BLLD2019:art95:cl3|BLLD2019:art102:cl3|BLLD2019:art102:cl2|BLLD2019:art129:cl1|BLLD2019:art26|BLLD2019:art94:cl1|BLLD2019:art21:cl1:ptđ",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_05_POS_PROB_CANCEL__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art27:cl2|BLLD2019:art25|BLLD2019:art27:cl1|BLLD2019:art24:cl1|BLLD2019:art26|BLLD2019:art24:cl3|BLLD2019:art24:cl2|BLLD2019:art25:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_05_POS_PROB_CANCEL__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art27:cl2|BLLD2019:art25|BLLD2019:art27:cl1|BLLD2019:art24:cl1|BLLD2019:art26|BLLD2019:art24:cl3|BLLD2019:art24:cl2|BLLD2019:art25:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_05_CTRL_AFTER_PROB__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art27:cl1|BLLD2019:art27:cl2|BLLD2019:art24:cl3|BLLD2019:art24:cl1|BLLD2019:art25|BLLD2019:art26|BLLD2019:art25:cl1|BLLD2019:art25:cl4",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "OUT_OF_CONTEXT_LEXICAL_NOISE"
  },
  "D17_05_CTRL_AFTER_PROB__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art27:cl1|BLLD2019:art27:cl2|BLLD2019:art24:cl3|BLLD2019:art24:cl1|BLLD2019:art25|BLLD2019:art26|BLLD2019:art25:cl1|BLLD2019:art25:cl4",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "OUT_OF_CONTEXT_LEXICAL_NOISE"
  },
  "D17_06_POS_DISC_FINE__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art127:cl2|BLLD2019:art129:cl1|BLLD2019:art130:cl1|BLLD2019:art102:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1|BLLD2019:art17:cl3|BLLD2019:art127",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_06_POS_DISC_FINE__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art127:cl2|BLLD2019:art129:cl1|BLLD2019:art130:cl1|BLLD2019:art102:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1|BLLD2019:art17:cl3|BLLD2019:art127",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_06_CTRL_REMINDER__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art127:cl2|BLLD2019:art129:cl1|BLLD2019:art17:cl3|BLLD2019:art102:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1|BLLD2019:art127|BLLD2019:art102:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_06_CTRL_REMINDER__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art127:cl2|BLLD2019:art129:cl1|BLLD2019:art17:cl3|BLLD2019:art102:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1|BLLD2019:art127|BLLD2019:art102:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_07_POS_UNLISTED_DISC__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art127:cl3|BLLD2019:art129:cl1|BLLD2019:art127:cl2|BLLD2019:art118:cl1|BLLD2019:art102:cl3|BLLD2019:art17:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_07_POS_UNLISTED_DISC__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art127:cl3|BLLD2019:art129:cl1|BLLD2019:art127:cl2|BLLD2019:art118:cl1|BLLD2019:art102:cl3|BLLD2019:art17:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_07_CTRL_OTHER_VIOLATIONS_HOLD__EMPLOYEE": {
    "v3_pre_status": "HOLD_MISSING_FACTS",
    "v3_pre_top8": "BLLD2019:art127:cl2|BLLD2019:art127:cl3|BLLD2019:art129:cl1|BLLD2019:art118:cl1|BLLD2019:art102:cl3|BLLD2019:art17:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "HOLD_CASE_MISSING_FACTS"
  },
  "D17_07_CTRL_OTHER_VIOLATIONS_HOLD__EMPLOYER": {
    "v3_pre_status": "HOLD_MISSING_FACTS",
    "v3_pre_top8": "BLLD2019:art127:cl2|BLLD2019:art127:cl3|BLLD2019:art129:cl1|BLLD2019:art118:cl1|BLLD2019:art102:cl3|BLLD2019:art17:cl3|BLLD2019:art129:cl2|BLLD2019:art102:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "HOLD_CASE_MISSING_FACTS"
  },
  "D17_08_POS_REFUSE_TRANSFER_60D__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art29:cl1|BLLD2019:art29:cl4|BHXH2024:art2:cl1:pta|BLLD2019:art99:cl1|BLLD2019:art99:cl3|BLLD2019:art99:cl3:ptb|BLLD2019:art99:cl3:pta|ATVSLD2015:art43:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_08_POS_REFUSE_TRANSFER_60D__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art29:cl1|BLLD2019:art29:cl4|BHXH2024:art2:cl1:pta|BLLD2019:art99:cl1|BLLD2019:art99:cl3|BLLD2019:art99:cl3:ptb|BLLD2019:art99:cl3:pta|ATVSLD2015:art43:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_08_CTRL_TRANSFER_STOP_PAID__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art29:cl4|BLLD2019:art29:cl1|BHXH2024:art2:cl1:pta|BLLD2019:art99:cl1|BLLD2019:art99:cl3|BLLD2019:art99:cl3:pta|BLLD2019:art99:cl3:ptb|ATVSLD2015:art43:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_08_CTRL_TRANSFER_STOP_PAID__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art29:cl4|BLLD2019:art29:cl1|BHXH2024:art2:cl1:pta|BLLD2019:art99:cl1|BLLD2019:art99:cl3|BLLD2019:art99:cl3:pta|BLLD2019:art99:cl3:ptb|ATVSLD2015:art43:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_09_POS_COMP_LEAVE_3004__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art111:cl3|BLLD2019:art112:cl1:ptđ|NQ28_2026:art2:cl1|BLLD2019:art112:cl1|BLLD2019:art112:cl1:ptc|BLLD2019:art112:cl1:ptd|BLLD2019:art112:cl1:pta|BLLD2019:art112:cl1:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_09_POS_COMP_LEAVE_3004__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art111:cl3|BLLD2019:art112:cl1:ptđ|NQ28_2026:art2:cl1|BLLD2019:art112:cl1|BLLD2019:art112:cl1:ptc|BLLD2019:art112:cl1:ptd|BLLD2019:art112:cl1:pta|BLLD2019:art112:cl1:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_09_CTRL_COMP_LEAVE_OK__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art111:cl3|BLLD2019:art112:cl1:pte|BLLD2019:art112:cl1:ptđ|BLLD2019:art112:cl1|BLLD2019:art112:cl1:pta|BLLD2019:art112:cl1:ptd|BLLD2019:art112:cl1:ptb|BLLD2019:art112:cl1:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_09_CTRL_COMP_LEAVE_OK__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art111:cl3|BLLD2019:art112:cl1:pte|BLLD2019:art112:cl1:ptđ|BLLD2019:art112:cl1|BLLD2019:art112:cl1:pta|BLLD2019:art112:cl1:ptd|BLLD2019:art112:cl1:ptb|BLLD2019:art112:cl1:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_09_HOLD_2411_2026__EMPLOYEE": {
    "v3_pre_status": "HOLD_MISSING_FACTS",
    "v3_pre_top8": "BLLD2019:art111:cl3|NQ28_2026:art2:cl1|BLLD2019:art112:cl1:pte|BLLD2019:art112:cl1|BLLD2019:art112:cl1:pta|BLLD2019:art112:cl1:ptd|BLLD2019:art112:cl1:ptđ|BLLD2019:art112:cl1:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "HOLD_CASE_MISSING_FACTS"
  },
  "D17_09_HOLD_2411_2026__EMPLOYER": {
    "v3_pre_status": "HOLD_MISSING_FACTS",
    "v3_pre_top8": "BLLD2019:art111:cl3|NQ28_2026:art2:cl1|BLLD2019:art112:cl1:pte|BLLD2019:art112:cl1|BLLD2019:art112:cl1:pta|BLLD2019:art112:cl1:ptd|BLLD2019:art112:cl1:ptđ|BLLD2019:art112:cl1:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "HOLD_CASE_MISSING_FACTS"
  },
  "D17_10_POS_EMP_NOTICE_35_1__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art48:cl1|BLLD2019:art35:cl1:pta|BLLD2019:art36:cl3|BLLD2019:art35:cl1:ptc|BLLD2019:art35:cl1:ptb|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art41:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_10_POS_EMP_NOTICE_35_1__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art48:cl1|BLLD2019:art35:cl1:pta|BLLD2019:art36:cl3|BLLD2019:art35:cl1:ptc|BLLD2019:art35:cl1:ptb|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art41:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_10_CTRL_EMP_NOTICE_35_1__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art36:cl3|BLLD2019:art40:cl2|BLLD2019:art41:cl1|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art35:cl1:ptb|BLLD2019:art36:cl2|BLLD2019:art39",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_10_CTRL_EMP_NOTICE_35_1__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art36:cl3|BLLD2019:art40:cl2|BLLD2019:art41:cl1|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art35:cl1:ptb|BLLD2019:art36:cl2|BLLD2019:art39",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_11_POS_EMP_NO_NOTICE_35_2__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art35:cl2:ptc|BLLD2019:art41:cl1|BLLD2019:art35:cl2:ptb|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc|BLLD2019:art97:cl4",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_11_POS_EMP_NO_NOTICE_35_2__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art35:cl2:ptc|BLLD2019:art41:cl1|BLLD2019:art35:cl2:ptb|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc|BLLD2019:art97:cl4",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_11_CTRL_EMP_NO_NOTICE_35_2__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art35:cl2:ptb|BLLD2019:art41:cl1|BLLD2019:art39|BLLD2019:art97:cl4|BLLD2019:art36:cl2|BLLD2019:art37:cl1|BLLD2019:art37:cl3|BLLD2019:art36:cl2:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_11_CTRL_EMP_NO_NOTICE_35_2__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art35:cl2:ptb|BLLD2019:art41:cl1|BLLD2019:art39|BLLD2019:art97:cl4|BLLD2019:art36:cl2|BLLD2019:art37:cl1|BLLD2019:art37:cl3|BLLD2019:art36:cl2:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_12_POS_EMR_GROUNDS_36_1__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art37:cl3|BLLD2019:art36:cl1:ptb|BLLD2019:art35:cl1:ptc|BLLD2019:art39|BLLD2019:art36:cl2|BLLD2019:art37:cl1|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_12_POS_EMR_GROUNDS_36_1__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art37:cl3|BLLD2019:art36:cl1:ptb|BLLD2019:art35:cl1:ptc|BLLD2019:art39|BLLD2019:art36:cl2|BLLD2019:art37:cl1|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_12_CTRL_EMR_GROUNDS_36_1__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art36:cl1:pte|BLLD2019:art39|BLLD2019:art36:cl3|BLLD2019:art37:cl1|BLLD2019:art37:cl3|BLLD2019:art36:cl1:ptd|BLLD2019:art41:cl1|BLLD2019:art48:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_12_CTRL_EMR_GROUNDS_36_1__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art36:cl1:pte|BLLD2019:art39|BLLD2019:art36:cl3|BLLD2019:art37:cl1|BLLD2019:art37:cl3|BLLD2019:art36:cl1:ptd|BLLD2019:art41:cl1|BLLD2019:art48:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_13_POS_EMR_NOTICE_36_2__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art36:cl1:pta|BLLD2019:art36:cl3|BLLD2019:art41:cl1|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_13_POS_EMR_NOTICE_36_2__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art36:cl1:pta|BLLD2019:art36:cl3|BLLD2019:art41:cl1|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_13_CTRL_EMR_NOTICE_36_2__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art36:cl3|BLLD2019:art36:cl2:ptb|BLLD2019:art35:cl1:ptb|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art36:cl2:ptc|BLLD2019:art41:cl1|BLLD2019:art46:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_13_CTRL_EMR_NOTICE_36_2__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art36:cl3|BLLD2019:art36:cl2:ptb|BLLD2019:art35:cl1:ptb|BLLD2019:art36:cl1:ptd|BLLD2019:art36:cl1:pte|BLLD2019:art36:cl2:ptc|BLLD2019:art41:cl1|BLLD2019:art46:cl1",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_14_POS_ILLEGAL_TERM_41_1__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art41:cl1|BLLD2019:art40:cl2|BLLD2019:art39|BLLD2019:art36:cl2|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc|BLLD2019:art41:cl3",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_14_POS_ILLEGAL_TERM_41_1__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art41:cl1|BLLD2019:art40:cl2|BLLD2019:art39|BLLD2019:art36:cl2|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc|BLLD2019:art41:cl3",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_14_CTRL_ILLEGAL_TERM_41_1__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art41:cl1|BLLD2019:art41:cl3|BLLD2019:art40:cl2|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_14_CTRL_ILLEGAL_TERM_41_1__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art41:cl1|BLLD2019:art41:cl3|BLLD2019:art40:cl2|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_15_POS_NO_REINSTATE_41_3__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art41:cl3|BLLD2019:art41:cl2|BLLD2019:art41:cl1|BLLD2019:art46:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_15_POS_NO_REINSTATE_41_3__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art41:cl3|BLLD2019:art41:cl2|BLLD2019:art41:cl1|BLLD2019:art46:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_15_CTRL_NO_REINSTATE_41_3__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art41:cl3|BLLD2019:art41:cl1|BLLD2019:art41:cl2|BLLD2019:art46:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:ptc|BLLD2019:art36:cl2:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_15_CTRL_NO_REINSTATE_41_3__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art41:cl3|BLLD2019:art41:cl1|BLLD2019:art41:cl2|BLLD2019:art46:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:ptc|BLLD2019:art36:cl2:pta",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "RELEVANT_COMPLIANCE_ANCHOR"
  },
  "D17_16_POS_PRIORITY_BANKRUPT_48_2__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art48:cl2|BLLD2019:art48:cl1|BLLD2019:art41:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:ptc|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_16_POS_PRIORITY_BANKRUPT_48_2__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art48:cl2|BLLD2019:art48:cl1|BLLD2019:art41:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:ptc|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_16_CTRL_NORMAL_RESIGN_48_2__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art48:cl1|BLLD2019:art48:cl2|BLLD2019:art46:cl1|BLLD2019:art41:cl1|BLLD2019:art41:cl2|BLLD2019:art41:cl3|BLLD2019:art46:cl3|BLLD2019:art40:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "OUT_OF_CONTEXT_LEXICAL_NOISE"
  },
  "D17_16_CTRL_NORMAL_RESIGN_48_2__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art48:cl1|BLLD2019:art48:cl2|BLLD2019:art46:cl1|BLLD2019:art41:cl1|BLLD2019:art41:cl2|BLLD2019:art41:cl3|BLLD2019:art46:cl3|BLLD2019:art40:cl2",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "OUT_OF_CONTEXT_LEXICAL_NOISE"
  },
  "D17_17_POS_POST_TERM_DOCS_48_3__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art48:cl3:ptb|BLLD2019:art48:cl3:pta|BLLD2019:art41:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc|BLLD2019:art36:cl2:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_17_POS_POST_TERM_DOCS_48_3__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_PASS",
    "v3_pre_top8": "BLLD2019:art48:cl3:ptb|BLLD2019:art48:cl3:pta|BLLD2019:art41:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptc|BLLD2019:art36:cl2:ptb",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "POSITIVE_CASE"
  },
  "D17_17_CTRL_POST_TERM_DOCS_48_3__EMPLOYEE": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art48:cl3:pta|BLLD2019:art48:cl3:ptb|BLLD2019:art41:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  },
  "D17_17_CTRL_POST_TERM_DOCS_48_3__EMPLOYER": {
    "v3_pre_status": "RETRIEVAL_CONTROL_OBSERVED",
    "v3_pre_top8": "BLLD2019:art48:cl3:pta|BLLD2019:art48:cl3:ptb|BLLD2019:art41:cl1|BLLD2019:art36:cl2|BLLD2019:art39|BLLD2019:art36:cl2:pta|BLLD2019:art36:cl2:ptb|BLLD2019:art36:cl2:ptc",
    "v3_pre_missing": "",
    "v3_pre_control_rel": "TARGET_NOT_IN_TOP8"
  }
}


def classify_control_relevance(case_row: dict, top8: list[str]) -> tuple[str, str]:
    """Assess content relevance on NO_RISK controls without calling target_in_top8 a false warning."""
    target = case_row["citation_id"]
    base_id = case_row["case_id"].rsplit("__", 1)[0]
    in_top8 = target in top8
    if not in_top8:
        return "TARGET_NOT_IN_TOP8", "Nút mục tiêu không chiếm slot top-8 ở ca đối chứng này."
    if base_id in {"D17_05_CTRL_AFTER_PROB", "D17_16_CTRL_NORMAL_RESIGN_48_2"}:
        return (
            "OUT_OF_CONTEXT_LEXICAL_NOISE",
            f"Cần kiểm soát nhiễu: văn bản ca nêu bối cảnh ngoài điều kiện áp dụng của {target} (sau thử việc / doanh nghiệp đang hoạt động bình thường) nhưng {target} vẫn vào top-8 nhờ trọng số label_map cao; cần HOLD_RUNTIME để chặn kích hoạt sai bối cảnh.",
        )
    return (
        "RELEVANT_COMPLIANCE_ANCHOR",
        f"Phù hợp nội dung: ca đối chứng mô tả đúng chủ đề pháp lý của {target} theo hướng tuân thủ đầy đủ, nên việc {target} nằm trong top-8 là căn cứ đối chiếu hợp lệ (không phải cảnh báo sai; giữ HOLD_RUNTIME hoặc KEEP_CONDITIONAL ở tầng Risk).",
    )


def run_harness(root: Path, as_of_str: str) -> None:
    sys.path.insert(0, str(root / "backend"))
    from app.ai.risk_adapter import RiskItemOut
    from app.legal.baseline_retriever import BaselineRetriever
    from app.legal.corpus_loader import load_corpus
    from app.legal.data_graph import DataGraph, get_candidates
    from app.privacy.masker import mask
    from app.risk.citation_validator import effective_provisions, validate_citations
    from app.risk.closed_clause_controls import contradicts_warning
    from test_graph_caps import run_fixtures

    as_of = date.fromisoformat(as_of_str)
    cfg = SimpleNamespace(
        RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4,
        GRAPH_MAX_CHILDREN_PER_SEED=2,
        DATA_GRAPH_ENABLED=True,
    )

    prop_dir = root / "dev_corpus_proposed"
    cases_path = root / "CASES_17_V3.jsonl"
    cases_v2_path = root / "CASES_17_V2.jsonl"
    oracle_pin_path = root / "ORACLE_PIN.json"

    oracle_pin = json.loads(oracle_pin_path.read_text(encoding="utf-8"))
    assert oracle_pin.get("cases_file") == "CASES_17_V3.jsonl"
    assert sha_file(cases_path) == oracle_pin["cases_sha256"], "CASES_17_V3.jsonl differs from ORACLE_PIN!"
    assert sha_file(cases_v2_path) == oracle_pin["cases_v2_sha256"], "CASES_17_V2.jsonl differs from ORACLE_PIN!"
    assert sha_file(prop_dir / "manifest.yaml") == oracle_pin["corpus_manifest_sha256"], "Corpus manifest differs from ORACLE_PIN!"

    # Assert forbidden edges 102.1 -> 129.1 / 129.2 remain OUT of edges.jsonl
    edge_pairs = {
        (e["from_citation_id"], e["to_citation_id"])
        for e in (json.loads(line) for line in (prop_dir / "edges.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())
    }
    assert ("BLLD2019:art102:cl1", "BLLD2019:art129:cl1") not in edge_pairs
    assert ("BLLD2019:art102:cl1", "BLLD2019:art129:cl2") not in edge_pairs

    # 1. Run all 12 new synthetic Graph cap fixtures first
    fix_ok, fix_lines, audit_rows = run_fixtures(root, emit_audit_csv=False)
    assert fix_ok, "One or more of the 12 Graph cap fixtures FAILED!"

    # 2. Run all 70 real V3 cases without changing oracle V3 or corpus
    cases = [json.loads(line) for line in open(cases_path, encoding="utf-8") if line.strip()]
    corpus = load_corpus(prop_dir, allow_draft=True)
    ret = BaselineRetriever(corpus, final_k=8, seed_k=3, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True)
    effective = effective_provisions(corpus, as_of)

    future_2026 = [cid for cid in effective if cid.startswith("LUAT52_2026:")]
    assert not future_2026, f"Future law leaked into active at {as_of}: {future_2026}"
    eff_2027 = effective_provisions(corpus, date(2027, 3, 1))
    assert "LUAT52_2026:art1:cl8" in eff_2027 and "NQ28_2026:art2:cl1" in effective

    results = []
    before_after_rows = []

    for c in cases:
        masked = mask(c["text"]).masked_text
        entries, fallback = get_candidates(ret, graph, masked, [c["label"]], as_of, cfg)

        # Capture exact budget telemetry for this turn and assert identical candidate list
        base_res = ret.retrieve(masked, [c["label"]], as_of=as_of)
        audit_dict: dict = {}
        audited_entries = graph.expand(
            base_res.seeds,
            base_res.baseline_pool,
            cfg,
            as_of=as_of,
            query_text=masked,
            audit=audit_dict,
        )
        assert [e.citation_id for e in audited_entries] == [e.citation_id for e in entries]
        assert len(entries) <= cfg.RETRIEVAL_FINAL_K
        assert len({e.citation_id for e in entries}) == len(entries)
        assert audit_dict["depth_reached"] <= 2
        for st_id, cnt in audit_dict["per_stem_added"].items():
            assert cnt <= cfg.GRAPH_MAX_CHILDREN_PER_SEED, f"Cap exceeded on {c['case_id']} stem {st_id}: {cnt}"
        assert audit_dict["stem_children_added"] <= max(0, cfg.RETRIEVAL_FINAL_K - len(base_res.seeds))

        top8 = [e.citation_id for e in entries]
        g_ranks = {e.citation_id: f"#{e.rank} ({e.origin})" for e in entries}
        future_leaked = [cid for cid in top8 if cid.startswith("LUAT52_2026:")]
        required = list(c["direct_citations"])
        missing = [cid for cid in required if cid not in top8]
        stem_in_top8 = c["citation_id"] in top8

        control_relevance = ""
        scope_note = ""
        if c["expected_verdict"] == "HOLD":
            status = "HOLD_MISSING_FACTS"
            control_relevance = "HOLD_CASE_MISSING_FACTS"
            scope_note = "HOLD case per oracle (missing facts / 24-11 boundary at 2026-12-06)."
        elif c["expected_verdict"] == "NO_RISK":
            probe_lbls = ["PENALTY_DEDUCTION_DAMAGES"] if c["citation_id"] == "BLLD2019:art127:cl2" else ["REST_AND_LEAVE"]
            suppressed = contradicts_warning(masked, probe_lbls)
            control_relevance, ctrl_detail = classify_control_relevance(c, top8)
            status = "RETRIEVAL_CONTROL_OBSERVED"
            scope_note = f"target_rank={g_ranks.get(c['citation_id'], 'OUT')}; closed_control_suppressed={suppressed}; {ctrl_detail}"
        else:
            probe_out = RiskItemOut(
                clause_id=c["case_id"],
                basis_type="LEGAL_VIOLATION",
                risk_labels=list(c["expected_labels"]),
                citation_ids=required,
                evidence_status="SUPPORTED",
                explanation=c["text"],
            )
            validated, stats = validate_citations([probe_out], {c["case_id"]: top8}, effective, clause_texts={c["case_id"]: masked})
            val_ids = validated[0].citation_ids if validated else []
            val_miss = [cid for cid in required if cid not in val_ids]
            control_relevance = "POSITIVE_CASE"
            scope_note = f"validator_kept={val_ids}; validator_dropped={val_miss}; stats={stats}"
            status = "RETRIEVAL_MISSING" if (missing or fallback or future_leaked or val_miss) else "RETRIEVAL_PASS"

        row_dict = {
            "case_id": c["case_id"],
            "label": c["label"],
            "citation_id": c["citation_id"],
            "role": c["role"],
            "expected_verdict": c["expected_verdict"],
            "status": status,
            "top8_ids": "|".join(top8),
            "direct_citations_required": "|".join(required),
            "missing_in_top8": "|".join(missing),
            "stem_in_top8": str(stem_in_top8),
            "future_law_leaked": "|".join(future_leaked),
            "graph_fallback": str(fallback),
            "control_relevance_assessment": control_relevance,
            "scope_check_note": scope_note,
        }
        results.append(row_dict)

        pre = V3_PRE_70_SNAPSHOT[c["case_id"]]
        top8_changed = pre["v3_pre_top8"] != row_dict["top8_ids"]
        reg_type = "OK_NO_REGRESSION"
        if pre["v3_pre_status"] == "RETRIEVAL_PASS" and status != "RETRIEVAL_PASS":
            reg_type = "CAP_FIX_REGRESSION"
        elif c["expected_verdict"] == "NO_RISK" and pre["v3_pre_control_rel"] != control_relevance:
            reg_type = "CONTROL_RELEVANCE_CHANGED"

        before_after_rows.append({
            "case_id": c["case_id"],
            "label": c["label"],
            "citation_id": c["citation_id"],
            "role": c["role"],
            "expected_verdict": c["expected_verdict"],
            "oracle_changed_in_cap_round": "False",
            "v3_pre_status": pre["v3_pre_status"],
            "v3_post_status": status,
            "v3_pre_missing": pre["v3_pre_missing"],
            "v3_post_missing": row_dict["missing_in_top8"],
            "v3_pre_top8_ids": pre["v3_pre_top8"],
            "v3_post_top8_ids": row_dict["top8_ids"],
            "top8_changed": str(top8_changed),
            "regression_attribution": reg_type,
            "depth_reached": audit_dict["depth_reached"],
            "stem_children_added": audit_dict["stem_children_added"],
            "per_stem_added": json.dumps(audit_dict["per_stem_added"], ensure_ascii=False),
            "ops_count": audit_dict["ops_count"],
            "elapsed_ms": f"{audit_dict['elapsed_ms']:.3f}",
        })

        audit_rows.append({
            "suite": "CASES_70_V3",
            "case_or_fixture_id": c["case_id"],
            "role": c["role"],
            "seeds_count": len(base_res.seeds),
            "depth_reached": audit_dict["depth_reached"],
            "neighbors_examined": audit_dict["neighbors_examined"],
            "neighbors_accepted": audit_dict["neighbors_accepted"],
            "direct_children_accepted": audit_dict["direct_children_accepted"],
            "stems_discovered": audit_dict["stems_discovered"],
            "stems_unfolded": audit_dict["stems_unfolded"],
            "stem_children_examined": audit_dict["stem_children_examined"],
            "stem_children_added": audit_dict["stem_children_added"],
            "per_stem_added": json.dumps(audit_dict["per_stem_added"], ensure_ascii=False),
            "dedupe_skipped": audit_dict["dedupe_skipped"],
            "ops_count": audit_dict["ops_count"],
            "elapsed_ms": f"{audit_dict['elapsed_ms']:.3f}",
            "final_len": len(entries),
            "status": status,
        })

    assert not any(r["regression_attribution"] == "CAP_FIX_REGRESSION" for r in before_after_rows), "Cap fix caused regression!"

    with open(root / "RESULTS_V3.csv", "w", encoding="utf-8", newline="\n") as f:
        cols = [
            "case_id", "label", "citation_id", "role", "expected_verdict", "status",
            "top8_ids", "direct_citations_required", "missing_in_top8",
            "stem_in_top8", "future_law_leaked", "graph_fallback",
            "control_relevance_assessment", "scope_check_note",
        ]
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(results)

    with open(root / "BEFORE_AFTER_70.csv", "w", encoding="utf-8", newline="\n") as f:
        cols = [
            "case_id", "label", "citation_id", "role", "expected_verdict", "oracle_changed_in_cap_round",
            "v3_pre_status", "v3_post_status", "v3_pre_missing", "v3_post_missing",
            "v3_pre_top8_ids", "v3_post_top8_ids", "top8_changed", "regression_attribution",
            "depth_reached", "stem_children_added", "per_stem_added", "ops_count", "elapsed_ms",
        ]
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(before_after_rows)

    with open(root / "GRAPH_BUDGET_AUDIT.csv", "w", encoding="utf-8", newline="\n") as f:
        cols = list(audit_rows[0].keys())
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(audit_rows)

    counts_70 = dict(Counter(r["status"] for r in results))
    reg_counts = dict(Counter(r["regression_attribution"] for r in before_after_rows))
    top8_changed_cases = [r["case_id"] for r in before_after_rows if r["top8_changed"] == "True"]
    ctrl_counts = dict(Counter(r["control_relevance_assessment"] for r in results if r["expected_verdict"] == "NO_RISK"))
    max_ops = max(int(r["ops_count"]) for r in audit_rows)
    max_ms = max(float(r["elapsed_ms"]) for r in audit_rows)
    max_depth_seen = max(int(r["depth_reached"]) for r in audit_rows)

    log_sections = [
        "=== 1. PRE-PATCH V3 FAILURE LOG (BEFORE PATCH_GRAPH.diff) ===",
        PRE_PATCH_SNAPSHOT_LOG,
        "",
        "=== 2. POST-PATCH 12 SYNTHETIC GRAPH FIXTURES (PASS) ===",
        *fix_lines,
        "",
        "=== 3. POST-PATCH 70-CASE V3 REGRESSION & BUDGET CHECK ===",
        f"70-case status counts: {counts_70}",
        f"Regression attribution: {reg_counts}",
        f"Control relevance counts: {ctrl_counts}",
        f"top8_changed_count: {len(top8_changed_cases)}, cases={top8_changed_cases}",
        f"Budget maxima across 82 audited runs (12 fixtures + 70 cases): max_depth={max_depth_seen}, max_ops={max_ops}, max_elapsed_ms={max_ms:.3f}",
        "Oracle V3 changed in cap round: False (0/70)",
        "Corpus provisions/edges/label_map changed: False (169/45, 102.1->129.1/cl2 excluded)",
        "C5: NOT_MEASURED | Release status: PENDING | Model called: False",
    ]
    (root / "TEST_LOG.txt").write_text("\n".join(log_sections) + "\n", encoding="utf-8", newline="\n")

    tz_vn = timezone(timedelta(hours=7))
    run_pin = {
        "round": "N2_GRAPH_CAP_CANDIDATE",
        "run_type": "PORTABLE_12_FIXTURES_PLUS_70_REGRESSION_NO_MODEL",
        "model_called": False,
        "executed_at": datetime.now(tz_vn).isoformat(timespec="seconds"),
        "as_of": str(as_of),
        "graph": "ON",
        "top_k": 8,
        "seed_k": 3,
        "graph_max_neighbors_per_seed": 4,
        "graph_max_children_per_seed": 2,
        "stem_child_cap_default": 2,
        "query_stem_cap_default": 5,
        "max_depth": 2,
        "v3_base_data_graph_sha256": V3_BASE_DATA_GRAPH_SHA256,
        "patch_graph_sha256": sha_file(root / "PATCH_GRAPH.diff"),
        "cap_contract_sha256": sha_file(root / "CAP_CONTRACT.md"),
        "fixtures_new_12_sha256": sha_file(root / "FIXTURES_NEW_12.json"),
        "test_graph_caps_sha256": sha_file(root / "test_graph_caps.py"),
        "oracle_pin_sha256": sha_file(oracle_pin_path),
        "cases_v3_sha256": sha_file(cases_path),
        "cases_v2_sha256": sha_file(cases_v2_path),
        "corpus_manifest_sha256": sha_file(prop_dir / "manifest.yaml"),
        "results_v3_sha256": sha_file(root / "RESULTS_V3.csv"),
        "before_after_70_sha256": sha_file(root / "BEFORE_AFTER_70.csv"),
        "graph_budget_audit_sha256": sha_file(root / "GRAPH_BUDGET_AUDIT.csv"),
        "test_log_sha256": sha_file(root / "TEST_LOG.txt"),
        "runtime_module_hashes": {
            k: sha_file(root / "backend" / "app" / k)
            for k in (
                "core/config.py",
                "legal/corpus_loader.py",
                "legal/corpus_validator.py",
                "legal/baseline_retriever.py",
                "legal/data_graph.py",
                "risk/citation_validator.py",
                "risk/closed_clause_controls.py",
            )
        },
        "effectivity_check_2026_12_06": {
            "effective_total": len(effective),
            "luat52_2026_active_at_2026_12_06": len(future_2026),
            "luat52_2026_active_at_2027_03_01": sum(1 for k in eff_2027 if k.startswith("LUAT52_2026:")),
            "forbidden_102_1_to_129_edges_present": False,
        },
        "synthetic_12_fixtures_passed": 12 if fix_ok else 0,
        "synthetic_12_fixtures_total": 12,
        "counts_70": counts_70,
        "regression_attribution_counts": reg_counts,
        "top8_changed_cases_count": len(top8_changed_cases),
        "top8_changed_cases": top8_changed_cases,
        "control_relevance_counts": ctrl_counts,
        "budget_maxima_82_runs": {"max_depth": max_depth_seen, "max_ops": max_ops, "max_elapsed_ms": round(max_ms, 3)},
        "C5": "NOT_MEASURED",
        "release_status": "PENDING",
    }
    (root / "RUN_PIN.json").write_bytes((json.dumps(run_pin, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print("DONE 12/12 fixtures PASS & 70-case regression:", counts_70, "| top8_changed:", len(top8_changed_cases), top8_changed_cases)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Graph Cap 12-fixture suite and 70-case V3 regression.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--as-of", default="2026-12-06")
    args = parser.parse_args()
    run_harness(args.root.resolve(), args.as_of)


if __name__ == "__main__":
    main()
