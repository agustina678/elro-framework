(()=>{
const $=id=>document.getElementById(id);
const ref=compute(basin,defaults), fmt=x=>x.toFixed(3), params=[...defaults];
let step=0,view='production',cell=0;
const names=['Upstream demand','Midstream demand','Delta demand','Agriculture intensity','Industry intensity','Transmission','T1 → T2','T2 → O1'];
const labels=basin.nodes.map(n=>n.replace('|',' · '));
function controls(){
 const indices=[[0,1,2],[3,4],[5,6,7],[0],[0,1,2]][step];
 $('controls').innerHTML=(step===4?'<label>Attribute by<select id="chain"><option value="production">Nutrient chain</option><option value="consumption">Supply chain</option></select></label>':'')+
 (step===3?'<label>Inspect cell<select id="cell">'+ref.R.map((_,i)=>'<option>'+i+'</option>').join('')+'</select></label>':'')+
 indices.map(i=>`<label for="p${i}">${names[i]} <output id="o${i}">${params[i]}%</output></label><input type="range" id="p${i}" min="0" max="${i<5?200:100}" value="${params[i]}">`).join('');
 indices.forEach(i=>$('p'+i).oninput=e=>{params[i]=+e.target.value;$('o'+i).value=params[i]+'%';draw()});
 if($('chain')){$('chain').value=view;$('chain').onchange=e=>{view=e.target.value;draw()}}
 if($('cell')){$('cell').value=cell;$('cell').onchange=e=>{cell=+e.target.value;draw()}}
}
function bars(title,items,a,b){
 const scale=Math.max(1e-14,...a.concat(b).map(Math.abs));
 const signed=a.concat(b).some(v=>v<0);
 const mark=(v,c)=>`<span class="${c}" style="left:${signed?(50+Math.min(0,v)/scale*50):0}%;width:${Math.abs(v)/scale*(signed?50:100)}%"></span>`;
 return `<h3>${title}</h3><div class="row key"><span>Group</span><span></span><span>Baseline</span><span>Current</span></div>`+items.map((n,i)=>`<div class="row"><span>${n}</span><div class="bar ${signed?'signed':''}">${mark(a[i],'fixed')}${mark(b[i],'now')}</div><code>${fmt(a[i])}</code><code>${fmt(b[i])}</code></div>`).join('');
}
function network(m){
 const [s,a,b]=params.slice(5).map(v=>v/100);
 const j1=m.t1*s,j2=m.t2*s;
 const link=(d,v)=>`<path fill="none" d="${d}" stroke="${v?'#438697':'#dde5e3'}" stroke-width="${v?2+16*v/Math.max(.001,sum(m.D)):1}"/>`;
 const node=(x,y,n)=>`<circle cx="${x}" cy="${y}" r="5" fill="#24566a"/><text x="${x}" y="${y-13}" text-anchor="middle">${n}</text>`;
 return `<svg class="flow" viewBox="0 0 480 184" role="img" aria-label="Downstream routing from six producers through two tributaries to two outlets. Line width indicates transmitted load.">
 <g font-size="17" fill="#142f3a">
 ${link('M40 44H165',m.t1)}${link('M40 105H295',s*(m.D[3]+m.D[4]))}
 ${link('M40 165H439',s*m.D[5])}${link('M165 44 C230 44 220 105 295 105',j1*a)}
 ${link('M165 44H439',j1*(1-a))}${link('M295 105 Q360 105 400 44',j2*b)}
 ${link('M295 105 Q360 105 400 165',j2*(1-b))}
 ${node(40,44,'1–3')}${node(40,105,'4–5')}${node(40,165,'6')}${node(165,44,'T1')}${node(295,105,'T2')}${node(439,44,'O1')}${node(439,165,'O2')}
 </g></svg><p>Producers 1–6 → tributaries → outlets. Line width follows transmitted load as a fraction of total input.</p>`;
}
function draw(){
 const m=compute(basin,params);
 let html='';
 if(step===0) html=bars('Induced production',labels,ref.x,m.x)+
  '<p>Total output '+fmt(sum(m.x))+' · Release '+fmt(sum(m.D))+' · Delivered '+fmt(sum(m.M))+'</p>';
 if(step===1) html=bars('Direct release at production sites',labels,ref.D,m.D)+
  bars('Same release by final demand',basin.regions,...[ref,m].map(z=>basin.regions.map((_,j)=>sum(z.C.map(r=>r[j])))));
 if(step===2) html=bars('Routing and retention',['River input','T1 inflow','T2 inflow','O1 delivery','O2 delivery','Retained'],...[ref,m].map(z=>[sum(z.D),z.t1,z.t2,...z.M,z.loss]))+
  '<p>Input '+fmt(sum(m.D))+' = delivery '+fmt(sum(m.M))+' + retention '+fmt(m.loss)+'. Tributary flows are intermediate totals.</p>';
 if(step===3) html=bars('Coastal response index',m.R.map((_,i)=>'Cell '+i),ref.R,m.R)+
  '<p>Cell '+cell+' · K weights '+fmt(basin.K[0][cell])+' and '+fmt(basin.K[1][cell])+'. Outlet loads '+m.M.map(fmt).join(' and ')+'. Response '+fmt(m.R[cell])+'.</p>';
 if(step===4){
  const groups=m[view].groups;
  html=bars('Delivered load by '+view,basin.regions,...[ref,m].map(z=>z[view].groups.map(g=>sum(g.m))))+
  bars('Net response to removal',basin.regions,...[ref,m].map(z=>z[view].groups.map(g=>g.net)))+
  '<p>Positive response · '+groups.map((g,i)=>basin.regions[i]+' '+(sum(m.R)?fmt(100*g.positive/sum(m.R))+'%':'undefined')).join(' · ')+'</p>'+
  '<p>All-source response '+fmt(sum(m.R))+' · Separate sum '+fmt(sum(groups.map(g=>g.net)))+' · Residual '+fmt(m[view].residual)+'</p>';
 }
 if(step===2)html=network(m)+html.replace(' = delivery ',' ≈ delivery ');
 if(step===3){
   const scale=Math.max(...ref.R,...m.R);
   html='<div class="cells" aria-label="Synthetic cell index, darker shading indicates larger response">'+m.R.map((v,i)=>`<span class="${i===cell?'chosen':''}" style="background:rgb(36 124 122 / ${.06+.5*v/scale})">${i}</span>`).join('')+'</div>'+html;
 }
 $('plot').innerHTML=html;
}
const buttons=document.querySelectorAll('[data-step]');
buttons.forEach((el,i)=>el.onclick=()=>{
 step=i;buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===el)));
 document.querySelectorAll('.method').forEach((m,j)=>m.hidden=i!==j);
 controls();draw();
});
$('reset').onclick=()=>{params.splice(0,8,...defaults);view='production';cell=0;controls();draw()};
controls();draw();
if(location.hash==='#reproduce')$('reproduce').open=true;
})();
