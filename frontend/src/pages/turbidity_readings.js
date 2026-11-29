        import {turbidityPage} from './turbidity.js';

        const page = {
  "title": "桶样读数换算与挂起重试",
  "module": "浊度计轮借",
  "detail": "迟到记录按表号、工位和取样时刻回溯借单；找不到借单先挂起，换算后才进入判漏。工作台按桶样查原读数、换算值和借单。",
  "layout": "split",
  "ledgers": [
    {"path": "/turbidity_readings", "caption": "桶样浊度读数", "columns": [
      {"name": "code", "label": "记录号"}, {"name": "bucket_sample", "label": "桶样号"},
      {"name": "station", "label": "工位"}, {"name": "meter", "label": "表号"},
      {"name": "sampled_at", "label": "取样时刻"}, {"name": "raw_ntu", "label": "原读数 NTU"},
      {"name": "converted_ntu", "label": "换算值 NTU"}, {"name": "state", "label": "状态"},
      {"name": "ticket", "label": "借单"}, {"name": "calibration", "label": "换算凭证"}]}
  ],
  "actions": [
    {"name": "submit_reading", "label": "提交桶样读数", "path": "/turbidity_readings/submit",
     "fields": [
       {"name": "code", "label": "记录号", "kind": "text", "initial": "RD-24"},
       {"name": "station", "label": "工位号", "kind": "text", "initial": "ST-A"},
       {"name": "bucket_sample", "label": "桶样号", "kind": "text", "initial": "BKT-7"},
       {"name": "meter", "label": "表号", "kind": "text", "initial": "NTU-L1"},
       {"name": "sampled_at", "label": "取样时刻", "kind": "text", "initial": "2026-11-29T10:00:00"},
       {"name": "raw_ntu", "label": "原读数 NTU", "kind": "float", "initial": 18.4}],
     "help": "能回溯到借单即按其凭证换算；找不到借单则挂起，不进判漏。",
     "roles": ["operator", "reviewer"], "success": "已写入"},
    {"name": "retry_suspended", "label": "重试挂起记录", "path": "/turbidity_readings/retry-suspended",
     "fields": [
       {"name": "code", "label": "挂起记录号", "kind": "text", "initial": "RD-002"}],
     "help": "借单补齐后重试，仍无覆盖借单则继续挂起。",
     "roles": ["operator", "reviewer"], "success": "已重试"}
  ],
  "workbench": {
    "label": "工作台按桶样查询",
    "help": "汇总该桶样的原读数、换算值与对应借单。",
    "path": "/turbidity_readings/workbench",
    "columns": [
      {"name": "code", "label": "记录号"}, {"name": "station", "label": "工位"},
      {"name": "meter", "label": "表号"}, {"name": "sampled_at", "label": "取样时刻"},
      {"name": "raw_ntu", "label": "原读数"}, {"name": "converted_ntu", "label": "换算值"},
      {"name": "state", "label": "状态"}, {"name": "loan_ticket", "label": "借单"}]
  }
};

        export const {title} = page;
        export const key = "turbidity_readings";
        export async function render(root, role) { await turbidityPage(root, role, page); }
