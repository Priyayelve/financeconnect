// All three series share the same dollar scale and start at month zero.
function repaymentChart(schedule, initial) {
  let principal=0, interest=0;
  const points=[{month:0, principal, interest, balance:initial}];
  for(const row of schedule) {
    principal+=row.principal;
    interest+=row.interest;
    points.push({month:row.month, principal, interest, balance:row.balance});
  }
  const last=schedule.length;
  const max=Math.max(initial,interest);
  const x=m=>4+592*m/last;
  const y=v=>184-178*v/max;
  const series=[['principal','Principal paid','#008362'],['interest','Interest paid','#b86617'],['balance','Remaining balance','#315895']];
  const line=key=>points.map(p=>x(p.month)+','+y(p[key])).join(' ');
  const html=`<article class="repayment">
    <div class="row"><h2>Loan repayment</h2><b id="period"></b></div>
    <div class="legend">${series.map(([key,title,color])=>`<div><em style="background:${color}"></em>${title}<strong id="total-${key}"></strong></div>`).join('')}</div>
    <small>${money(max)}</small>
    <svg viewBox="0 0 600 190" role="img" aria-label="Cumulative principal and interest paid and outstanding balance over ${last} months">
      ${[0,.25,.5,.75,1].map(n=>`<path d="M4 ${y(n*max)}h592" stroke="#dce6ef" stroke-dasharray="4 4"/>`).join('')}
      ${series.map(([key,,color])=>`<polyline points="${line(key)}" stroke="${color}" stroke-width="3" fill="none"/><circle id="dot-${key}" r="5" fill="${color}"/>`).join('')}
      <line id="marker" y1="4" y2="184" stroke="#65778a" stroke-dasharray="3 3"/>
    </svg>
    <small>$0</small>
    <input aria-label="Repayment month" type="range" min="0" max="${last}" value="${Math.ceil(last/2)}">
    <div class="row"><small>Start</small><small>Month ${last}</small></div>
  </article>`;
  const range=document.createElement('div');
  range.innerHTML=html;
  const slider=range.querySelector('input');
  slider.oninput=()=>{
    const point=points[slider.value];
    range.querySelector('#period').textContent='Month '+point.month;
    const marker=range.querySelector('#marker');
    marker.setAttribute('x1',x(point.month));
    marker.setAttribute('x2',x(point.month));
    for(const [key] of series) {
      range.querySelector('#total-'+key).textContent=money(point[key]);
      const dot=range.querySelector('#dot-'+key);
      dot.setAttribute('cx',x(point.month));
      dot.setAttribute('cy',y(point[key]));
    }
  };
  slider.oninput();
  return range;
}
