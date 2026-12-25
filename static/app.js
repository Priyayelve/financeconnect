'use strict';
const $ = selector => document.querySelector(selector);
const pages = {
  dashboard: ['Dashboard', 'Your financial overview', 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'],
  transactions: ['Transactions', 'Search and manage your income and expenses', 'M3 7h18l-4-4M21 17H3l4 4'],
  budgets: ['Budgets', 'Compare monthly spending with your plan', 'M3 6h16v4M3 6l14-3v3M3 6v14h18V10H3m18 4h-5v3h5'],
  goals: ['Savings goals', 'Track progress toward your next milestone', 'M12 2a10 10 0 1 0 10 10H12zM16 2v6h6z'],
  loan: ['Loan calculator', 'Estimate fixed monthly payments and interest', 'M5 2h14v20H5zM8 6h8M9 11h1m4 0h1M9 15h1m4 0h1M9 19h1m4 0h1'],
  reports: ['Reports', 'Monthly cash flow and category breakdown', 'M3 3v18h18M8 16v-5m5 5V5m5 11V8']
};
const colors = ['#10ae83','#315895','#efa54a','#9074db','#3fb6ce','#e97b75','#70829e','#ad9365'];
const icon = path => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
const escapeText = value => String(value).replace(/[&<>"']/g, c => '&#'+c.charCodeAt(0)+';');
const money = cents => (cents/100).toLocaleString('en-US',{style:'currency', currency:'USD'});
const dollars = cents => cents == null ? '' : (cents/100).toFixed(2);
const cents = value => {
  if (!/^(?:[0-9]+(?:[.][0-9]{0,2})?|[.][0-9]{1,2})$/.test(value))
    throw Error('Use a nonnegative amount with up to two decimal places.');
  const [whole, part=''] = value.split('.');
  return Number(whole)*100 + Number(part.padEnd(2,'0'));
};
const sum = rows => rows.reduce((total,r)=>total+r.cents,0);
const monthDate = key => new Date(key+'-01T12:00:00');
const monthName = key => monthDate(key).toLocaleString('en-US',{month:'long',year:'numeric'});
let state, page, month, categories, rows, expenses, income, plans, span=6;

async function api(path, method='GET', body) {
  const response = await fetch('/api/'+path, {method,
    headers:{'Content-Type':'application/json','X-CSRF-Token':state?.csrf || ''},
    body:JSON.stringify(body)});
  if(response.status===204) return;
  const data = await response.json();
  if(data.reset) {
    $('dialog').close();
    await refresh();
    notify(data.error);
  }
  if(!response.ok) throw Error(data.error || 'Request failed.');
  return data;
}
let timer;
function notify(message) {
  $('#toast').textContent=message;
  $('#toast').hidden=false;
  clearTimeout(timer);
  timer=setTimeout(()=>$('#toast').hidden=true,4000);
}
async function refresh() {
  state=await api('state');
  categories=Object.fromEntries(state.categories.map(c=>[c.id,c]));
  month ||= state.today.slice(0,7);
  render();
}
function render() {
  if(!state) return;
  page=Object.keys(pages).find(p=>'#'+p===location.hash) || 'dashboard';
  rows=state.transactions.filter(r=>r.day.startsWith(month)).sort((a,b)=>b.day.localeCompare(a.day)||b.id-a.id);
  expenses=rows.filter(r=>categories[r.category_id].kind==='expense');
  income=sum(rows)-sum(expenses);
  plans=state.budgets.filter(r=>r.month===month);
  $('nav').innerHTML=Object.entries(pages).map(([id,[title,,path]])=>
    `<a href="#${id}" class="${page===id?'active':''}">${icon(path)}${title}</a>`).join('');
  $('nav .active').setAttribute('aria-current','page');
  $('#mode').innerHTML=state.demo?'<b>Public demo</b> Read-only':'<b>Private sandbox</b> Up to 24 hours';
  $('#switch').textContent=state.demo?'Start sandbox →':'Delete sandbox';
  $('h1').textContent=pages[page][0];
  $('#subtitle').textContent=pages[page][1];
  const target=page==='dashboard'?'transactions':page;
  const label={transactions:'transaction',budgets:'budget',goals:'goal'}[target];
  $('#actions').innerHTML=(['loan','goals'].includes(page)?'':`
    <label class="month">${icon('M3 5h18v16H3zM3 10h18M8 3v4m8-4v4')}${monthName(month)}
    <input aria-label="Select month" type="month" value="${month}" min="0001-01" max="9999-12"></label>`)+
    (label?`<button data-add="${target}">＋ Add ${label}</button>`:'')+
    (page==='reports'?`<a class="button" href="/api/report.csv?month=${month}">↓ Export CSV</a>`:'');
  if($('.month input')) $('.month input').onchange=e=>{
    if(e.target.value && e.target.validity.valid){month=e.target.value;render();}
  };
  $('#content').innerHTML=({dashboard,transactions,budgets,goals,loan,reports})[page]();
  if(page==='transactions') {
    $('#filters').oninput=filterRows;
    $('#filters').onsubmit=e=>e.preventDefault();
    filterRows();
  }
  if(page==='loan') {
    $('#loan').onsubmit=calculate;
    const {term,unit}=$('#loan').elements;
    unit.onchange=()=>{
      term.max=unit.value==='years'?50:600;
    };
    $('#loan').requestSubmit();
  }
  if(page==='dashboard') $('#span').onchange=e=>{span=Number(e.target.value);render();};
}
function metrics() {
  return '<div class="metrics">'+[
    ['Total income',income,'M6 18 18 6M6 8v10h10'],
    ['Total expenses',sum(expenses),'M6 18 18 6M8 6h10v10'],
    ['Net cash flow',income-sum(expenses),'M2 16l7-7 5 5 8-10m-7 0h7v7']
  ].map(([name,value,path])=>`<article class="metric"><i>${icon(path)}</i><div>${name}<strong>${money(value)}</strong></div></article>`).join('')+'</div>';
}
function breakdown() {
  return state.categories.filter(c=>c.kind==='expense').map((c,i)=>({
    ...c,color:colors[i],actual:sum(expenses.filter(r=>r.category_id===c.id)),
    plan:plans.find(p=>p.category_id===c.id)
  })).sort((a,b)=>b.actual-a.actual);
}
function donut() {
  const total=sum(expenses);
  let start=0;
  const parts=breakdown().filter(c=>c.actual);
  const stops=parts.map(c=>{
    const end=start+100*c.actual/total;
    const stop=`${c.color} ${start}% ${end}%`;
    start=end;
    return stop;
  });
  return `<article><h2>Spending by category</h2><div class="ring" style="background:conic-gradient(${stops.join(',') || '#edf2f6,#edf2f6'})"><div>Expenses<strong id="slice">${money(total)}</strong></div></div>
    ${parts.map(c=>`<a class="part" href="#transactions" data-category="${c.id}"><span><em style="background:${c.color}"></em>${c.name}</span><b>${money(c.actual)}</b></a>`).join('') || 'No expenses this month.'}</article>`;
}
function chart() {
  const points=[];
  for(let offset=span-1;offset>=0;offset--){
    const date=monthDate(month);
    date.setMonth(date.getMonth()-offset);
    const key=date.getFullYear().toString().padStart(4,'0')+'-'+String(date.getMonth()+1).padStart(2,'0');
    const list=state.transactions.filter(r=>r.day.startsWith(key));
    const earned=sum(list.filter(r=>categories[r.category_id].kind==='income'));
    points.push({key,label:date.toLocaleString('en-US',{month:'short'}),earned,spent:sum(list)-earned});
  }
  const max=Math.ceil(Math.max(100,...points.map(p=>Math.max(p.earned,p.spent)))/40000)*40000;
  const x=i=>58+496*i/(span-1), y=v=>220-200*v/max;
  const line=key=>points.map((p,i)=>x(i)+','+y(p[key])).join(' ');
  return `<article class="trend"><div class="row"><h2>Cash flow</h2><select id="span" aria-label="Chart range">${[3,6,12].map(n=>`<option value="${n}" ${n===span?'selected':''}>Last ${n} months</option>`).join('')}</select></div>
    <p><em></em>Income　 <em class="blue"></em>Expenses</p>
    <svg class="chart" viewBox="0 0 580 260">
    <defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="#11bb87" stop-opacity=".22"/><stop offset="1" stop-color="#11bb87" stop-opacity="0"/></linearGradient></defs>
    ${[0,1,2,3,4].map(i=>`<path d="M58 ${220-i*50}h496" stroke="#e6edf2" stroke-dasharray="4 4"/><text x="49" y="${225-i*50}" text-anchor="end">$${Intl.NumberFormat('en',{notation:'compact'}).format(max*i/400)}</text>`).join('')}
    <polygon points="58,220 ${line('earned')} 554,220" fill="url(#fill)"/>
    ${['earned','spent'].map((key,k)=>`<g stroke="${colors[k]}" stroke-width="3"><polyline points="${line(key)}" fill="none" stroke-linejoin="round"/>${points.map((p,i)=>`<circle cx="${x(i)}" cy="${y(p[key])}" r="4" fill="white"/>`).join('')}</g>`).join('')}
    ${points.map((p,i)=>`<text x="${x(i)}" y="249" text-anchor="middle">${p.label}</text><rect tabindex="0" role="button" aria-label="${p.label} income ${money(p.earned)} expenses ${money(p.spent)}" data-point="${p.key}" data-info="${p.label} · In ${money(p.earned)} · Out ${money(p.spent)}" x="${x(i)-20}" y="0" width="40" height="228" fill="transparent"/>`).join('')}</svg>
    <small id="detail">Select a month on the chart to explore it.</small></article>`;
}
function dashboard() {
  return metrics()+`<div class="grid"><div>${chart()}<article><div class="row"><h2>Recent transactions</h2><a href="#transactions">View all →</a></div>${table(rows.slice(0,5),false)}</article></div>
  <div>${donut()}<article><div class="row"><h2>Monthly budget</h2><a href="#budgets">Details →</a></div>${progress(sum(expenses),sum(plans))}</article></div></div>`;
}
function controls(r,resource) {
  return state.demo?'':`<button class="link" data-edit="${resource}" data-id="${r.id}">Edit</button>`;
}
function table(list,edit=true) {
  if(!list.length) return '<p>No matching transactions.</p>';
  return `<div class="scroll"><table><thead><tr><th>Description</th><th>Category</th><th>Date</th><th>Amount</th>${edit&&!state.demo?'<th></th>':''}</tr></thead><tbody>${list.map(r=>{
    const c=categories[r.category_id], positive=c.kind==='income';
    return `<tr><td>${escapeText(r.name)}</td><td><span class="tag">${c.name}</span></td><td>${r.day}</td><td class="${positive?'green':''}">${positive?'+':'−'}${money(r.cents)}</td>${edit&&!state.demo?'<td>'+controls(r,'transactions')+'</td>':''}</tr>`;
  }).join('')}</tbody></table></div>`;
}
let selected='';
function options(id,expensesOnly=false) {
  return state.categories.filter(c=>!expensesOnly||c.kind==='expense').map(c=>
    `<option value="${c.id}" ${c.id===Number(id)?'selected':''}>${c.name} · ${c.kind}</option>`).join('');
}
function transactions() {
  const html=`<article><form id="filters"><input name="search" type="search" placeholder="Search transactions" aria-label="Search transactions"><select name="category" aria-label="Category"><option value="">All categories</option>${options(selected)}</select><select name="kind" aria-label="Type"><option value="">All types</option><option>income</option><option>expense</option></select></form><div id="results"></div></article>`;
  selected='';
  return html;
}
function filterRows() {
  const {search,category,kind}=Object.fromEntries(new FormData($('#filters')));
  $('#results').innerHTML=table(rows.filter(r=>r.name.toLowerCase().includes(search.toLowerCase()) &&
    (!category||r.category_id===Number(category)) && (!kind||categories[r.category_id].kind===kind)));
}
function progress(actual,target) {
  const percent=target?Math.round(actual/target*100):0;
  return `<div class="row amount">${money(actual)} of ${money(target)}<b>${target?percent+'%':'Unplanned'}</b></div><progress max="${target||1}" value="${actual}" class="${actual>target?'over':''}"></progress>`;
}
function budgets() {
  return `<article><h2>Total monthly spending</h2>${progress(sum(expenses),sum(plans))}</article><div class="cards">${breakdown().map(c=>`<article><div class="row"><h2>${c.name}</h2>${c.plan?controls(c.plan,'budgets'):`<button class="link" data-add="budgets" data-cat="${c.id}">Set plan</button>`}</div>${progress(c.actual,c.plan?.cents||0)}</article>`).join('')}</div>`;
}
function goals() {
  if(!state.goals.length) return '<article>Add a savings goal to get started.</article>';
  return '<div class="cards">'+state.goals.map(r=>`<article><div class="row"><h2>${escapeText(r.name)}</h2>${controls(r,'goals')}</div>${progress(r.saved,r.cents)}<p>${r.saved===r.cents?'Goal reached!':money(r.cents-r.saved)+' remaining'}</p></article>`).join('')+'</div>';
}
function reports() {
  return metrics()+`<article><h2>Expense report · ${monthName(month)}</h2><div class="scroll"><table><thead><tr><th>Category</th><th>Planned</th><th>Actual</th><th>Remaining</th></tr></thead><tbody>${breakdown().map(c=>{
    const planned=c.plan?.cents||0;
    return `<tr><td>${c.name}</td><td>${money(planned)}</td><td>${money(c.actual)}</td><td>${money(planned-c.actual)}</td></tr>`;
  }).join('')}</tbody></table></div></article><article><h2>Monthly ledger</h2>${table(rows,false)}</article>`;
}
function amountField(label,name,value,min='0.01',max='1000000000') {
  return `<label>${label}<input required name="${name}" type="number" step="0.01" min="${min}" max="${max}" value="${dollars(value)}"></label>`;
}
function loan() {
  return `<article><form id="loan">${amountField('Loan amount ($)','principal',2500000)}${amountField('Annual rate (%)','rate',650,0,100)}
    <label>Term<input required name="term" type="number" min="1" max="50" value="5"></label>
    <label>Unit<select name="unit"><option value="years">Years</option><option value="months">Months</option></select></label><button>Calculate</button></form></article><div id="schedule"></div>`;
}
async function calculate(e) {
  e.preventDefault();
  const data=Object.fromEntries(new FormData(e.target));
  try {
    const months=Number(data.term)*(data.unit==='years'?12:1);
    const result=await api('loan','POST',{cents:cents(data.principal),basis_points:cents(data.rate),months});
    if(!e.target.isConnected) return;
    $('#schedule').innerHTML=`<article><h2>${money(result.payment)} monthly</h2><p>Total interest ${money(result.interest)} · Total repaid ${money(result.interest+cents(data.principal))}</p></article><article id="ledger"><h2>Amortization schedule</h2><div class="scroll"><table><thead><tr><th>Month</th><th>Payment</th><th>Principal</th><th>Interest</th><th>Balance</th></tr></thead><tbody>${result.schedule.map(r=>`<tr><td>${r.month}</td><td>${money(r.payment)}</td><td>${money(r.principal)}</td><td>${money(r.interest)}</td><td>${money(r.balance)}</td></tr>`).join('')}</tbody></table></div></article>`;
    $('#ledger').before(repaymentChart(result.schedule,cents(data.principal)));
  } catch(err){
    if(e.target.isConnected) $('#schedule').textContent=err.message;
  }
}
async function switchMode() {
  if(!state.demo&&!confirm('Delete your private copy and all changes?')) return;
  await api('sandbox',state.demo?'POST':'DELETE');
  await refresh();
}
async function editor(resource,id,category) {
  if(state.demo) {
    if(!confirm('Start a temporary sandbox? Changes last up to 24 hours and may be lost when the service restarts.')) return;
    await switchMode();
  }
  const r=state[resource].find(item=>item.id===Number(id))||{};
  const budget=resource==='budgets', goal=resource==='goals';
  const form=$('#editor');
  const day=month===state.today.slice(0,7)?state.today:month+'-01';
  form.innerHTML=`<div class="notice">All records are fictional. Never enter real financial or banking information.</div><div class="row"><h2>${id?'Edit':'Add'} ${budget?'budget':goal?'goal':'transaction'}</h2><button class="link" type="button" aria-label="Close">✕</button></div>
    ${budget?'':`<label>${goal?'Goal name':'Description'}<input required maxlength="80" name="name" value="${escapeText(r.name||'')}"></label>`}
    ${goal?'':`<label>Category<select name="category_id">${options(r.category_id||category||3,budget)}</select></label>
    <label>${budget?'Month':'Date'}<input name="date" type="${budget?'month':'date'}" required value="${budget?month:r.day||day}"></label>`}
    ${amountField(goal?'Target ($)':budget?'Planned ($)':'Amount ($)','amount',r.cents)}
    ${goal?amountField('Saved ($)','saved',r.saved||0,0):''}
    <div role="alert"></div><button>Save changes</button>${id?'<button type="button" class="link danger">Delete</button>':''}`;
  const dialog=$('dialog');
  form.querySelector('.link').onclick=()=>dialog.close();
  async function save(method,data) {
    try {
      await api(resource+(id?'/'+id:''),method,data);
      if(data&&!goal) month=(data.day||data.month).slice(0,7);
      dialog.close();
      await refresh();
      notify(method==='DELETE'?'Deleted':'Changes saved');
    } catch(err){form.querySelector('[role=alert]').textContent=err.message;}
  }
  if(id) form.querySelector('.danger').onclick=()=>{if(confirm('Delete this record?')) save('DELETE');};
  form.onsubmit=e=>{
    e.preventDefault();
    const values=Object.fromEntries(new FormData(form));
    const data={};
    try {
      data.cents=cents(values.amount);
      if(goal) data.saved=cents(values.saved);
    } catch(err) {
      form.querySelector('[role=alert]').textContent=err.message;
      return;
    }
    if(!budget) data.name=values.name;
    if(!goal) {
      data.category_id=Number(values.category_id);
      data[budget?'month':'day']=values.date;
    }
    save(id?'PUT':'POST',data);
  };
  dialog.showModal();
}
$('#switch').onclick=()=>switchMode().catch(err=>notify(err.message));
document.addEventListener('click',e=>{
  const target=e.target.closest('[data-add],[data-edit],[data-category],[data-point]');
  if(!target) return;
  const d=target.dataset;
  if(d.point){month=d.point;render();}
  else if(d.category) selected=d.category;
  else editor(d.add||d.edit,d.id,d.cat).catch(err=>notify(err.message));
});
for(const event of ['mouseover','focusin']) document.addEventListener(event,e=>{
  if(e.target.dataset.info) $('#detail').textContent=e.target.dataset.info;
});
document.addEventListener('keydown',e=>{
  if(e.key==='Enter'&&e.target.dataset.point){month=e.target.dataset.point;render();}
});
window.addEventListener('hashchange',()=>{
  $('dialog').close();
  render();
  window.scrollTo(0,0);
});
refresh().catch(err=>$('#content').textContent=err.message);
