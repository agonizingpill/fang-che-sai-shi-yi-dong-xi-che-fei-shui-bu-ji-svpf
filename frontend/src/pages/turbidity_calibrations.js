        import {turbidityPage} from './turbidity.js';

        const page = {
  "title": "同桶双测稳健换算凭证",
  "module": "浊度计轮借",
  "detail": "用同桶双测稳健拟合借表到标准表的换算，留出桶换算误差不超复核员上限才签发凭证，借单留存当时凭证。",
  "layout": "split",
  "ledgers": [
    {"path": "/turbidity_meters", "caption": "浊度计台账", "columns": [
      {"name": "code", "label": "表号"}, {"name": "kind", "label": "类型"},
      {"name": "state", "label": "状态"}, {"name": "station", "label": "所在工位"}]},
    {"path": "/turbidity_calibrations", "caption": "换算凭证", "columns": [
      {"name": "code", "label": "凭证号"}, {"name": "meter", "label": "借表"},
      {"name": "fit", "label": "拟合快照 slope/intercept"},
      {"name": "max_holdout_error", "label": "留出桶最大误差"},
      {"name": "error_limit", "label": "复核员上限"},
      {"name": "holdout", "label": "留出桶数"},
      {"name": "state", "label": "状态"}, {"name": "token", "label": "计算凭据"}]}
  ],
  "actions": [
    {"name": "fit_calibration", "label": "提交同桶双测稳健拟合", "path": "/turbidity_calibrations/fit",
     "fields": [
       {"name": "meter", "label": "借表号", "kind": "text", "initial": "NTU-L2"},
       {"name": "pairs", "label": "双测样本 JSON", "kind": "json",
        "initial": [{"standard": 1.7, "loan": 2.0}, {"standard": 4.85, "loan": 5.0},
          {"standard": 8.0, "loan": 8.0}, {"standard": 11.15, "loan": 11.0},
          {"standard": 14.3, "loan": 14.0}, {"standard": 17.45, "loan": 17.0},
          {"standard": 20.6, "loan": 20.0}, {"standard": 23.75, "loan": 23.0},
          {"standard": 26.9, "loan": 26.0}, {"standard": 30.05, "loan": 29.0}]}],
     "help": "Huber 稳健线性回归借表→标准表，末段桶留作留出验证。",
     "roles": ["operator", "reviewer"], "success": "已提交"},
    {"name": "issue_calibration", "label": "按上限签发换算凭证", "path": "/turbidity_calibrations/issue",
     "fields": [
       {"name": "code", "label": "凭证号", "kind": "text", "initial": "CAL-24"},
       {"name": "meter", "label": "借表号", "kind": "text", "initial": "NTU-L2"},
       {"name": "token", "label": "计算凭据", "kind": "token", "initial": ""}],
     "help": "留出桶最大误差超过复核员上限将拒绝发单。",
     "roles": ["operator", "reviewer"], "success": "已写入"},
    {"name": "set_error_limit", "label": "复核员调整误差上限", "path": "/turbidity_calibrations/set-error-limit",
     "fields": [
       {"name": "code", "label": "凭证号", "kind": "text", "initial": "CAL-L1"},
       {"name": "error_limit", "label": "新上限 NTU", "kind": "float", "initial": 1.5}],
     "help": "仅复核员；新上限不得低于该凭证留出桶实测误差。",
     "roles": ["reviewer"], "success": "已写入"}
  ]
};

        export const {title} = page;
        export const key = "turbidity_calibrations";
        export async function render(root, role) { await turbidityPage(root, role, page); }
