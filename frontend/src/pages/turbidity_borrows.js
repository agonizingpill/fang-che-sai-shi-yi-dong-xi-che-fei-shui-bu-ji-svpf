        import {turbidityPage} from './turbidity.js';

        const page = {
  "title": "工位借用与还表重试",
  "module": "浊度计轮借",
  "detail": "两处同时提交借用时一支表只分配给一处，无表可领则待表排队；还表后重试原借单，不重复领表，借单留存当时换算凭证。",
  "layout": "split",
  "ledgers": [
    {"path": "/turbidity_loan_tickets", "caption": "借单", "columns": [
      {"name": "code", "label": "借单号"}, {"name": "request", "label": "申请号"},
      {"name": "station", "label": "工位"}, {"name": "meter", "label": "借表"},
      {"name": "calibration", "label": "换算凭证"}, {"name": "state", "label": "状态"}]},
    {"path": "/turbidity_borrow_requests", "caption": "借用申请", "columns": [
      {"name": "code", "label": "申请号"}, {"name": "station", "label": "工位"},
      {"name": "state", "label": "状态"}]},
    {"path": "/turbidity_meters", "caption": "浊度计台账", "columns": [
      {"name": "code", "label": "表号"}, {"name": "kind", "label": "类型"},
      {"name": "state", "label": "状态"}, {"name": "station", "label": "所在工位"}]}
  ],
  "actions": [
    {"name": "borrow_meter", "label": "工位提交借用", "path": "/turbidity_borrows/borrow",
     "fields": [
       {"name": "code", "label": "申请号", "kind": "text", "initial": "BR-24"},
       {"name": "station", "label": "工位号", "kind": "text", "initial": "ST-C"}],
     "help": "有在库借表立即发借单，否则排队待表；同工位不重复提交。",
     "roles": ["operator", "reviewer"], "success": "已提交"},
    {"name": "return_meter", "label": "还表并重试原借单", "path": "/turbidity_borrows/return",
     "fields": [
       {"name": "ticket", "label": "借单号", "kind": "text", "initial": "TK-BR-001"}],
     "help": "借单关闭、表回库，并把表优先重试给仍在待表的工位。",
     "roles": ["operator", "reviewer"], "success": "已归还"}
  ]
};

        export const {title} = page;
        export const key = "turbidity_borrows";
        export async function render(root, role) { await turbidityPage(root, role, page); }
