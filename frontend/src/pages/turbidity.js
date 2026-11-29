import {request} from '../api.js';
import {actionForm} from '../controls.js';
import {el} from '../dom.js';
import {dataView, status, titleBlock} from '../widgets.js';

async function loadLedgers(page) {
  const ledgers = [];
  for (const ledger of page.ledgers) {
    const rows = await request(ledger.path);
    ledgers.push(el('section', {class: 'ledger', 'aria-label': ledger.caption},
      el('h2', {}, ledger.caption), dataView(rows, ledger.columns, 'table')));
  }
  return ledgers;
}

function workbenchPanel(page) {
  const notice = status('');
  const result = el('div', {});
  const form = el('form', {class: 'action', id: 'workbench'},
    el('h3', {}, page.workbench.label), el('p', {}, page.workbench.help),
    el('div', {class: 'fields'}, el('label', {}, el('span', {}, '桶样号'),
      el('input', {name: 'bucket_sample', required: '', type: 'text', value: 'BKT-7'}))),
    el('button', {type: 'submit'}, '查询桶样'), notice, result);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    notice.className = 'status';
    try {
      const rows = await request(page.workbench.path,
        {bucket_sample: new FormData(form).get('bucket_sample')});
      if (!rows.length) {
        result.replaceChildren(status('该桶样暂无读数记录。'));
      } else {
        result.replaceChildren(el('div', {class: 'scroll'}, el('table', {},
          el('thead', {}, el('tr', {}, page.workbench.columns.map(c => el('th', {scope: 'col'}, c.label)))),
          el('tbody', {}, rows.map(r => el('tr', {}, page.workbench.columns.map(c => {
            const value = c.name === 'loan_ticket'
              ? (r.loan_ticket ? `${r.loan_ticket.code} · ${r.loan_ticket.meter} · ${r.loan_ticket.state}` : '—')
              : r[c.name];
            return el('td', {}, value === null || value === undefined ? '—' : String(value));
          })))))));
      }
      notice.textContent = `查到 ${rows.length} 条桶样读数`;
      notice.classList.add('ok');
    } catch (error) {
      notice.textContent = error.message;
      notice.classList.add('error');
    }
  });
  return form;
}

export function turbidityPage(root, role, page) {
  const panel = el('div', {class: 'ledgers'});
  const refresh = async () => {
    try {
      panel.replaceChildren(...(await loadLedgers(page)));
    } catch (error) {
      panel.replaceChildren(status(error.message, 'error'));
    }
  };
  const actions = page.actions.filter(x => x.roles.includes(role))
    .map(x => actionForm(x, refresh));
  if (page.workbench) actions.push(workbenchPanel(page));
  root.replaceChildren(titleBlock(page.module, page.title, page.detail),
    el('div', {class: 'work ' + page.layout}, panel,
      actions.length ? el('section', {class: 'actions'}, actions) : null));
  return refresh();
}
