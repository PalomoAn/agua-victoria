const MES=['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'],mes=d=>MES[d.getUTCMonth()],my=d=>mes(d)+' '+d.getUTCFullYear();
const W='var(--w)',S='var(--s)',X='var(--x)',G='var(--g)';
const el$=(q)=>document.querySelector('.av '+q);
const put=(name,src,row,field,fmt)=>dash.draw(name,(el)=>{const d=dash.data(src);el.textContent=d.status==='ok'&&d.data[row]?fmt(d.data[row][field]):'—'});
const I=v=>d3.format(',')(+v),P=v=>d3.format('.0f')(+v)+'%';
dash.calc('cal_stats',{title:'Cifras del calendario de diciembre',description:'Conteos y mediana de las filas del calendario',inputs:['calendar'],fn:(calendar)=>{const h=calendar.map(r=>+r.hours_per_week).sort((a,b)=>a-b);const n=h.length;return [{median:n%2?h[(n-1)/2]:(h[n/2-1]+h[n/2])/2,under24:h.filter(x=>x<=24).length,notdaily:calendar.filter(r=>+r.days_per_week<7).length,entries:n}]}});
dash.calc('share',{title:'Parte del agua que aporta el acueducto',description:'Acueducto entre el total reportado, primer y último año',inputs:['supply'],fn:(supply)=>{const p=r=>Math.round(1000*r.aqueduct/r.total_reported)/10;return [{first:p(supply[0]),last:p(supply[supply.length-1])}]}});
dash.calc('fc_err',{title:'Error de la estimación',description:'Error absoluto medio del modelo de lluvia y de suponer el promedio de los otros años',inputs:['forecast'],fn:(forecast)=>{const a=forecast.map(r=>+r.actual_lps),n=a.length,s=a.reduce((x,y)=>x+y,0);return [{model:Math.round(forecast.reduce((x,r)=>x+Math.abs(r.actual_lps-r.predicted_lps),0)/n),average:Math.round(a.reduce((x,v)=>x+Math.abs((s-v)/(n-1)-v),0)/n)}]}});
put('under24','cal_stats',0,'under24',I);put('notdaily','cal_stats',0,'notdaily',I);put('entries','cal_stats',0,'entries',I);
put('share','share',0,'last',P);put('share0','share',0,'first',P);
put('d0','aqueduct_vs_dam',0,'dam_pct',v=>v+'%');put('d1','aqueduct_vs_dam',1,'dam_pct',v=>v+'%');put('a0','aqueduct_vs_dam',0,'aqueduct_lps',I);put('a1','aqueduct_vs_dam',1,'aqueduct_lps',I);
put('mae','fc_err',0,'model',I);put('mae0','fc_err',0,'average',I);
function box(el,id,aria,h){const d=dash.data(id);if(d.status==='loading')return null;el.classList.remove('loading');
 if(d.status!=='ok'){el.textContent=d.status==='error'?'No se pudieron cargar los datos de esta gráfica.':'—';return null}
 el.replaceChildren();const w=el.clientWidth||600;const s=d3.select(el).append('svg').attr('width',w).attr('height',h).attr('role','img').attr('aria-label',aria);
 const tip=d3.select(el).append('div').attr('class','tip').style('display','none');
 const show=(x,y,t)=>{tip.style('display','block').text(t);const n=tip.node();tip.style('left',Math.max(0,Math.min(w-n.offsetWidth,x+10))+'px').style('top',Math.max(0,y-36)+'px')};
 return {rows:d.data,w,h,s,show,hide:()=>tip.style('display','none')}}
const tx=(s,x,y,t,a,c)=>s.append('text').attr('x',x).attr('y',y).attr('text-anchor',a||'start').attr('class',c||null).text(t);
function yax(s,y,l,r,w,f,n){y.ticks(n||4).forEach(t=>{s.append('line').attr('x1',l).attr('x2',w-r).attr('y1',y(t)).attr('y2',y(t)).style('stroke',t===0?'var(--color-fg)':'var(--e)');tx(s,l-7,y(t)+4,f(t),'end')})}
const LARGO=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
const M=()=>{const d=dash.data('meta');return d.status==='ok'?d.data:{month:'2026-12',days:31,skip:[],updated:''}},MI=()=>+M().month.slice(5)-1,MM=()=>MES[MI()];
const fecha=t=>t?+t.slice(8)+' de '+LARGO[+t.slice(5,7)-1]+' de '+t.slice(0,4):'—';
dash.draw('mlargo',el=>{el.textContent=LARGO[MI()]+' de '+M().month.slice(0,4)});dash.draw('mcorto',el=>{el.textContent=LARGO[MI()]});dash.draw('upd',el=>{el.textContent=fecha(M().updated)});
dash.draw('falta',el=>{const k=M().skip;el.textContent=k.length?' COMAPA no muestra el calendario completo '+(k.length===1?'del día ':'de los días ')+k.join(', ').replace(/, (\d+)$/,' y $1')+'.':''});
const pick={pa:'EL MIRADOR, COLONIA',pb:'EL PALMAR, COLONIA'},drawAll=()=>['pa','tc','ga','gb','bars','tk','hc','hs','hg'].forEach(n=>dash.draw(n));
['pa','pb'].forEach(k=>dash.draw(k,(el)=>{const d=dash.data('calendar');if(d.status!=='ok'){el.replaceChildren();return}
 const L=[...d.data].sort((a,b)=>a.name.localeCompare(b.name,'es'));if(!L.some(r=>r.id===pick[k]))pick[k]=(d.data.find(r=>r.colonia_raw===pick[k])||L[0]).id;
 el.replaceChildren(...L.map(r=>new Option(r.name,r.id)));el.value=pick[k];el.onchange=()=>{pick[k]=el.value;drawAll()}}));
// The pickers follow the colonia chosen at the top (turno.js), once per choice, so they can still be changed by hand.
let seguida=null;const seguir=()=>{const c=turno.current,d=dash.data('calendar');if(!c||c===seguida||d.status!=='ok')return false;seguida=c;
 const r=d.data.find(r=>r.colonia_raw===c.raw&&r.sector===c.sector)||d.data.find(r=>r.colonia_raw===c.raw);if(r)pick.pa=r.id;return !!r};
dash.onData(seguir);document.addEventListener('colonia',()=>{if(seguir())drawAll()});
const chosen=(rows,k)=>rows.find(r=>r.id===pick[k])||rows.find(r=>r.colonia_raw===pick[k]);
const slots=r=>(r.slots||'').split('|').filter(Boolean).map(x=>{const [d,h]=x.split('@'),[a,b]=h.split('-').map(Number);return {d:d.split(',').map(Number),a,b}});
[['ga','pa'],['gb','pb']].forEach(([n,k])=>dash.draw(n,(el)=>{const d=dash.data('calendar'),r=d.status==='ok'?chosen(d.data,k):null,w0=el.clientWidth||400;
 const c=box(el,'calendar','Horario de agua del mes: días a lo ancho y horas hacia abajo',Math.round(Math.min(330,Math.max(230,w0*.62)))+46);if(!c||!r)return;
 const hd=d3.select(el).insert('div','svg').attr('class','gt');hd.append('span').attr('class','n').text(d3.format('.0f')(+r.hours_per_week));hd.append('span').text('horas por semana, de 168');
 const {s,w,h}=c,l=30,t=2,b=24,x=d3.scaleBand().domain(d3.range(1,M().days+1)).range([l,w]).paddingInner(w<300?.12:.2),y=d3.scaleLinear().domain([0,24]).range([t,h-b]),Z=slots(r);
 [0,6,12,18,24].forEach(q=>tx(s,l-6,q===0?y(q)+11:q===24?y(q):y(q)+5,q,'end'));
 x.domain().forEach(i=>{if([1,10,20,M().days].includes(i))tx(s,x(i)+x.bandwidth()/2,h-6,i,i===M().days?'end':'middle');if(M().skip.includes(i))return;s.append('rect').attr('x',x(i)).attr('width',x.bandwidth()).attr('y',y(0)).attr('height',y(24)-y(0)).style('fill','var(--e)');
  Z.filter(z=>z.d.includes(i)).forEach(z=>s.append('rect').attr('x',x(i)).attr('width',x.bandwidth()).attr('y',y(z.a)).attr('height',y(z.b)-y(z.a)).style('fill',W));});
 const F=v=>String(Math.floor(v)).padStart(2,'0')+':'+String(Math.round(v%1*60)).padStart(2,'0'),off=el.querySelector('svg').offsetTop;
 s.on('pointermove',e=>{const m=d3.pointer(e),i=Math.max(1,Math.min(M().days,Math.floor((m[0]-l)/x.step())+1)),z=Z.filter(q=>q.d.includes(i));c.show(x(i),off+m[1],i+' '+MM()+': '+(M().skip.includes(i)?'sin dato':z.length?z.map(q=>F(q.a)+' a '+F(q.b)).join(', '):'sin agua'))}).on('pointerleave',c.hide)}));
dash.draw('bars',(el)=>{const c=box(el,'calendar','Horas programadas por semana en cada colonia, de menos a más',300);if(!c)return;const {s,w,h}=c,l=34,t=34,b=8,D=[...c.rows].sort((a,b)=>a.hours_per_week-b.hours_per_week);
 const x=d3.scaleLinear().domain([0,D.length]).range([l,w]),y=d3.scaleLinear().domain([0,120]).range([h-b,t]);yax(s,y,l,0,w,I);
 const bw=(w-l)/D.length,A=[chosen(D,'pa'),chosen(D,'pb')];
 D.forEach((r,i)=>{const on=A.includes(r);s.append('rect').attr('x',x(i)).attr('width',on?Math.max(3,bw):Math.max(.6,bw*.72)).attr('y',y(+r.hours_per_week)).attr('height',Math.max(1,y(0)-y(+r.hours_per_week))).style('fill',on?X:W)});
 const lab=(i,str,cls,gap)=>{const q=x(i),a=q>w*.75?'end':q<w*.2?'start':'middle',n=tx(s,q,0,str,a,cls),W0=n.node().getComputedTextLength(),x0=a==='end'?q-W0:a==='start'?q:q-W0/2,top=d3.max(D.slice(Math.max(0,Math.floor(x.invert(x0))),Math.ceil(x.invert(x0+W0))+1),z=>+z.hours_per_week),Y=y(top)-gap;n.attr('y',Y);s.append('line').attr('x1',q).attr('x2',q).attr('y1',Y+4).attr('y2',y(+D[i].hours_per_week)).style('stroke','var(--color-fg)')};
 [...new Set(A)].forEach(r=>lab(D.indexOf(r),r.name.split(',')[0],'k',9));
 const m=Math.floor(D.length/2);lab(m,'La mitad recibe '+Math.round(+D[m].hours_per_week)+' horas o menos',null,30);
 s.on('pointermove',e=>{const i=Math.max(0,Math.min(D.length-1,Math.floor(x.invert(d3.pointer(e)[0])))),r=D[i];c.show(x(i),y(+r.hours_per_week),r.name+': '+r.hours_per_week+' h')}).on('pointerleave',c.hide)});
dash.draw('damc',(el)=>{const c=box(el,'dam_monthly','Nivel de la presa por mes, de 1991 a 2026',340);if(!c)return;const {s,w,h}=c,l=52,r=2,t=26,b=26,p=d3.utcParse('%Y-%m-%d'),D=c.rows.map(q=>({d:p(q.month),v:+q.pct}));
 const x=d3.scaleUtc().domain(d3.extent(D,q=>q.d)).range([l,w-r]),y=d3.scaleLinear().domain([0,115]).range([h-b,t]);yax(s,y,l,r,w,v=>v+'%');
 s.append('path').attr('d',d3.area().x(q=>x(q.d)).y0(y(0)).y1(q=>y(q.v))(D)).style('fill',W);
 [['2022-04-01','2024-06-20'],['2025-03-20','2026-05-01']].forEach(a=>s.append('rect').attr('x',x(p(a[0]))).attr('width',x(p(a[1]))-x(p(a[0]))).attr('y',h-b).attr('height',7).style('fill',X));
 const lo=D.reduce((a,q)=>q.d<p('2003-01-01')&&q.v<a.v?q:a,D[0]),lo2=D.filter(q=>q.d>p('2020-01-01')).reduce((a,q)=>q.v<a.v?q:a);
 [[lo,'middle'],[lo2,'end']].forEach(([q,a])=>{s.append('line').attr('x1',x(q.d)).attr('x2',x(q.d)).attr('y1',y(q.v)-4).attr('y2',18).style('stroke','var(--color-fg)').style('stroke-dasharray','2 3');tx(s,x(q.d)+(a==='end'?6:0),13,my(q.d)+': '+Math.round(q.v)+'%',a,'k')});
 x.ticks(Math.max(3,Math.floor(w/120))).forEach(k=>tx(s,Math.min(w-18,Math.max(l+16,x(k))),h-1,d3.utcFormat('%Y')(k),'middle'));
 s.on('pointermove',e=>{const q=D[d3.bisector(z=>z.d).center(D,x.invert(d3.pointer(e)[0]))];c.show(x(q.d),y(q.v),my(q.d)+': '+q.v+'%')}).on('pointerleave',c.hide)});
dash.draw('supc',(el)=>{const c=box(el,'supply','Agua por fuente, de 2000 a 2022',340);if(!c)return;const {s,w,h}=c,l=48,r=92,t=8,b=26;
 const D=c.rows.map(q=>({y:q.year,v:[+q.aqueduct,+q.penita,+q.wells_north+ +q.wells_south+ +q.wells_urban]})),col=[W,S,G],nm=['Acueducto','La Peñita','Pozos'];
 const x=d3.scaleBand().domain(D.map(q=>q.y)).range([l,w-r]).paddingInner(.12),y=d3.scaleLinear().domain([0,1700]).range([h-b,t]);yax(s,y,l,r,w,I);
 D.forEach((q,i)=>{let a=0;q.v.forEach((v,k)=>{s.append('rect').attr('x',x(q.y)).attr('width',x.bandwidth()).attr('y',y(a+v)).attr('height',y(a)-y(a+v)).style('fill',col[k]);if(i===D.length-1)tx(s,w-r+8,(y(a)+y(a+v))/2+4,nm[k],'start','k');a+=v});
 if(i%(w<480?11:5)===0)tx(s,x(q.y)+x.bandwidth()/2,h-6,q.y,'middle')});
 s.on('pointermove',e=>{const m=d3.pointer(e),i=Math.max(0,Math.min(D.length-1,Math.floor((m[0]-l)/x.step()))),q=D[i];c.show(x(q.y),m[1],q.y+': acueducto '+q.v[0]+', manantiales '+q.v[1]+', pozos '+q.v[2])}).on('pointerleave',c.hide)});
dash.draw('chgc',(el)=>{const c=box(el,'history','Promedio de horas programadas en ocho martes, de noviembre de 2025 a diciembre de 2026',250);if(!c)return;const {s,w,h}=c,l=4,b=26,t=26,p=d3.utcParse('%Y-%m-%d'),D=c.rows.map(q=>({d:p(q.date),v:+q.mean_hours})),x=d3.scaleBand().domain(d3.range(D.length)).range([l,w]).paddingInner(.1),y=d3.scaleLinear().domain([0,12]).range([h-b,t]);
 D.forEach((q,i)=>{s.append('rect').attr('x',x(i)).attr('width',x.bandwidth()).attr('y',y(q.v)).attr('height',y(0)-y(q.v)).style('fill',W);tx(s,x(i)+x.bandwidth()/2,y(q.v)-7,q.v.toFixed(1),'middle','k');tx(s,x(i)+x.bandwidth()/2,h-7,mes(q.d)+((i===0||i===2)&&w>=480?' '+q.d.getUTCFullYear():''),'middle')})});
// ¿Cómo ha cambiado mi colonia? One line per colonia in colonia_months.csv; a split colonia matches by sector too.
const hrow=r=>{const d=dash.data('colonia_months');if(d.status!=='ok'||!r)return null;return d.data.find(q=>q.colonia_raw===r.colonia_raw&&q.sector===r.sector)||d.data.find(q=>q.colonia_raw===r.colonia_raw&&q.sector==='')||null};
const hpts=q=>dash.data('colonia_months').data.columns.slice(3).map(c=>({c,d:d3.utcParse('%Y-%m')(c),v:q[c]===''?null:+q[c]}));
const hpick=()=>{const d=dash.data('calendar');return d.status==='ok'?chosen(d.data,'pa'):null};
const mlargo=d=>LARGO[d.getUTCMonth()]+' de '+d.getUTCFullYear(),HS=v=>{const n=Math.round(v);return n+(n===1?' hora':' horas')};
dash.draw('hc',(el)=>{const d=dash.data('calendar');if(d.status!=='ok'){el.replaceChildren();return}
 el.replaceChildren(...[...d.data].sort((a,b)=>a.name.localeCompare(b.name,'es')).map(r=>new Option(r.name,r.id)));const r=chosen(d.data,'pa');if(r)el.value=r.id;el.onchange=()=>{pick.pa=el.value;drawAll()}});
dash.draw('hs',(el)=>{const st=dash.data('colonia_months').status,q=hrow(hpick());if(!q){el.textContent=st==='loading'?'—':st==='error'?'No se pudieron cargar los meses anteriores.':'No hay meses anteriores de esta colonia.';return}
 const P=hpts(q).filter(p=>p.v!==null),last=P[P.length-1];if(!last){el.textContent='No hay meses anteriores de esta colonia.';return}
 const ago=P.find(p=>+p.d===Date.UTC(last.d.getUTCFullYear()-1,last.d.getUTCMonth(),1))||P[0];
 if(ago===last){el.textContent='Solo hay datos de '+mlargo(last.d)+': '+HS(last.v)+' a la semana.';return}
 const now=last.c===M().month?'Este mes tiene ':'En '+mlargo(last.d)+' tenía ';
 el.textContent='En '+mlargo(ago.d)+' tenía '+HS(ago.v)+' a la semana. '+now+Math.round(last.v)+' en promedio'+(Math.abs(last.v-ago.v)<=2?', más o menos lo mismo.':'.')});
dash.draw('hg',(el)=>{const q=hrow(hpick()),c=box(el,'colonia_months','Horas programadas por semana en la colonia elegida, mes por mes',240);if(!c)return;if(!q){el.textContent='—';return}
 const {s,w,h}=c,l=34,r=12,t=14,b=26,D=hpts(q),x=d3.scalePoint().domain(D.map(p=>p.c)).range([l+8,w-r]),y=d3.scaleLinear().domain([0,Math.max(24,d3.max(D,p=>p.v)||0)]).nice().range([h-b,t]);yax(s,y,l,r,w,I);
 s.append('path').attr('d',d3.line().defined(p=>p.v!==null).x(p=>x(p.c)).y(p=>y(p.v))(D)).style('fill','none').style('stroke',W).style('stroke-width',3);
 D.filter(p=>p.v!==null).forEach(p=>s.append('circle').attr('cx',x(p.c)).attr('cy',y(p.v)).attr('r',3.5).style('fill',W));
 const n=D.length-1;D.forEach((p,i)=>{const jan=p.d.getUTCMonth()===0&&x(p.c)-x(D[0].c)>70&&x(D[n].c)-x(p.c)>60;if(i===0||i===n||jan)tx(s,x(p.c),h-6,i===0||i===n?my(p.d):mes(p.d)+' '+p.d.getUTCFullYear(),i===0?'start':i===n?'end':'middle')});
 s.on('pointermove',e=>{const m=d3.pointer(e)[0],p=D.reduce((a,z)=>Math.abs(x(z.c)-m)<Math.abs(x(a.c)-m)?z:a);c.show(x(p.c),p.v===null?y(0):y(p.v),my(p.d)+': '+(p.v===null?'sin datos':p.v+' h por semana'))}).on('pointerleave',c.hide)});
dash.draw('fcc',(el)=>{const c=box(el,'forecast','Caudal real y estimado de los manantiales, de 2000 a 2022',290);if(!c)return;const {s,w,h}=c,l=42,r=84,t=10,b=26,D=c.rows.map(q=>({y:+q.year,a:+q.actual_lps,p:+q.predicted_lps}));
 const x=d3.scaleLinear().domain(d3.extent(D,q=>q.y)).range([l+6,w-r]),y=d3.scaleLinear().domain([0,560]).range([h-b,t]);yax(s,y,l,r,w,I);
 [['a',W,3],['p',X,2]].forEach(k=>s.append('path').attr('d',d3.line().x(q=>x(q.y)).y(q=>y(q[k[0]]))(D)).style('fill','none').style('stroke',k[1]).style('stroke-width',k[2]));
 const z=D[D.length-1];tx(s,w-r+8,y(z.p)-2,'Estimado','start','k');tx(s,w-r+8,y(z.a)+13,'Real','start','k');
 D.filter((q,i)=>i%(w<480?10:5)===0).forEach(q=>tx(s,x(q.y),h-6,q.y,'middle'));
 s.on('pointermove',e=>{const q=D[d3.bisector(z=>z.y).center(D,x.invert(d3.pointer(e)[0]))];c.show(x(q.y),y(Math.max(q.a,q.p)),q.y+': real '+q.a+', estimado '+q.p)}).on('pointerleave',c.hide)});
dash.calc('map_stats',{title:'Colonias ubicadas en el mapa',description:'Colonias del calendario cuyo código postal tiene límites disponibles',inputs:['map_areas'],fn:(map_areas)=>[{placed:map_areas.reduce((a,r)=>a+ +r.colonias,0)}]});
put('placed','map_stats',0,'placed',I);
const mval=(q,d)=>{const e=document.querySelector(q);return e?e.value:d};
dash.draw('mdate',(el)=>{const d=dash.data('history'),r=d.status==='ok'&&d.data[+mval('.av #mi',0)];el.textContent=r?(d=>d.getUTCDate()+' '+my(d))(d3.utcParse('%Y-%m-%d')(r.date)):'—'});
dash.draw('mapc',(el)=>{const d=dash.data('map_areas');if(d.status==='loading')return;el.classList.remove('loading');if(d.status!=='ok'){el.textContent=d.status==='error'?'No se pudieron cargar los datos del mapa.':'—';return}
 el.replaceChildren();const day=mval('.av #mv','week')==='day',key=day?'d'+mval('.av #mi',0):'mean_week',max=day?16:100,unit=day?' h ese día':' h por semana';
 const w=el.clientWidth||600,h=Math.max(380,Math.min(560,w*.75)),num=v=>v===null||v===''||v===undefined?null:+v;
 const F=d.data.map(r=>({r,type:'Feature',geometry:typeof r.geometry==='string'?JSON.parse(r.geometry):r.geometry})),wide=f=>{const b=d3.geoPath().bounds(f);return b[1][0]-b[0][0]},fit=F.filter(f=>+f.r.colonias>0&&wide(f)<.05);
 const path=d3.geoPath(d3.geoIdentity().reflectY(true).fitExtent([[6,6],[w-6,h-40]],{type:'FeatureCollection',features:fit}));
 const s=d3.select(el).append('svg').attr('width',w).attr('height',h).attr('role','img').attr('aria-label','Mapa de Ciudad Victoria por código postal, según las horas de agua programadas');
 const tip=d3.select(el).append('div').attr('class','tip').style('display','none');
 F.forEach(f=>{const v=num(f.r[key]);s.append('path').attr('d',path(f)).style('fill',v===null?G:W).style('fill-opacity',v===null?.18:.12+.88*Math.min(1,v/max)).style('stroke','var(--color-bg)').style('stroke-width',1)
  .on('pointermove',e=>{const m=d3.pointer(e,el);tip.style('display','block').text(v===null?'CP '+f.r.cp+': sin datos':'CP '+f.r.cp+': '+v+unit+(day?'':' en promedio, de '+f.r.min_week+' a '+f.r.max_week+' en '+f.r.colonias+(+f.r.colonias===1?' colonia':' colonias'))+'. '+(f.r.names||''));const n=tip.node();tip.style('left',Math.max(0,Math.min(w-n.offsetWidth,m[0]+12))+'px').style('top',Math.max(0,Math.min(h-n.offsetHeight,m[1]+12))+'px')}).on('pointerleave',()=>tip.style('display','none'))});
 const lw=Math.min(220,w-90);d3.range(5).forEach(i=>s.append('rect').attr('x',6+i*lw/5).attr('y',h-30).attr('width',lw/5).attr('height',10).style('fill',W).style('fill-opacity',.12+.88*(i+.5)/5));
 s.append('text').attr('x',6).attr('y',h-5).text('0 h');s.append('text').attr('x',6+lw).attr('y',h-5).attr('text-anchor','end').text(max+' h por '+(day?'día':'semana'))});

const num=(q,d,a,b)=>{const v=parseFloat(mval('.av '+q,d));return Number.isFinite(v)&&v>=a?Math.min(b,v):d};
dash.draw('tc',(el)=>{const d=dash.data('calendar');if(d.status!=='ok'){el.replaceChildren();return}
 el.replaceChildren(...[...d.data].sort((a,b)=>a.name.localeCompare(b.name,'es')).map(r=>new Option(r.name,r.id)));const r=chosen(d.data,'pa');if(r)el.value=r.id;el.onchange=()=>{pick.pa=el.value;drawAll();visitas.once('tinaco')}});
// Service spans in hours since day 1, joined when one touches the next. Incomplete days are left out.
const spans=r=>{const a=slots(r).flatMap(z=>z.d.filter(d=>!M().skip.includes(d)).map(d=>[(d-1)*24+z.a,(d-1)*24+z.b])).sort((p,q)=>p[0]-q[0]),o=[];a.forEach(p=>{const l=o[o.length-1];if(l&&p[0]<=l[1])l[1]=Math.max(l[1],p[1]);else o.push([...p])});return o};
// A gap that crosses a day without data can't be measured.
const roto=(a,b)=>M().skip.some(d=>(d-1)*24<b&&d*24>a),fin=()=>{let d=M().days;while(d>1&&M().skip.includes(d))d--;return d*24};
const tank=()=>{const d=dash.data('calendar'),r=d.status==='ok'?chosen(d.data,'pa'):null;if(!r)return null;
 const size=+mval('.av #ts','1100'),cap=size||num('#to',5000,50,50000),people=Math.round(num('#tp',4,1,30)),each=+mval('.av #tg','100'),rate=people*each/24,S=spans(r),G=S.slice(1).map((q,i)=>({from:S[i][1],to:q[0],h:q[0]-S[i][1]})).filter(q=>!roto(q.from,q.to)),g=G.reduce((a,b)=>!a||b.h>a.h?b:a,null),need=g?g.h*rate:0;
 return {cap,people,each,rate,S,g,need,v:!S.length?'nada':!g?'corrido':need>cap?'no':need>cap*.85?'justo':'si'}};
const dias=h=>{h=Math.round(h);const d=Math.floor(h/24),x=h%24,D=d?d+(d===1?' día':' días'):'',H=x?x+(x===1?' hora':' horas'):'';return D&&H?D+' y '+H:D||H||'menos de una hora'};
const cuando=t=>{const d=Math.floor(t/24),h=t-d*24,m=Math.round(h%1*60);return (d+1)+' '+MM()+' a las '+Math.floor(h)+':'+String(m).padStart(2,'0')};
const tv=(n,f)=>dash.draw(n,(el)=>{const k=tank();el.textContent=k&&k.g?f(k):'—'}),up=v=>I(Math.ceil(v/10)*10);
tv('tgap',k=>dias(k.g.h));tv('tfrom',k=>cuando(k.g.from));tv('tto',k=>cuando(k.g.to));tv('tneed',k=>up(k.need));tv('tleft',k=>I(Math.max(0,Math.floor((k.cap-k.need)/10)*10)));tv('tdry',k=>dias(k.cap/k.rate));tv('tcut',k=>I(Math.floor(k.cap/k.g.h*24/k.people)));
const verdict=()=>{const k=tank();document.querySelectorAll('.av [data-v]').forEach(e=>{e.hidden=!k||!e.dataset.v.split(' ').includes(k.v)})};
const tanque=()=>{verdict();['tgap','tfrom','tto','tneed','tleft','tdry','tcut','tk'].forEach(n=>dash.draw(n))};
dash.onData(verdict);
dash.draw('tk',(el)=>{verdict();const c=box(el,'calendar','Nivel del tinaco durante el mes',230),k=tank();if(!c||!k)return;['tgap','tfrom','tto','tneed','tleft','tdry','tcut'].forEach(n=>dash.draw(n));
 if(!k.S.length){el.replaceChildren();return}
 const {s,w,h}=c,l=52,b=30,t=24,T=fin(),x=d3.scaleLinear().domain([0,T]).range([l,w]),y=d3.scaleLinear().domain([0,k.cap]).range([h-b,t]),P=[],E=[];
 let lv=k.cap;k.S.forEach((q,i)=>{if(i){const e=k.S[i-1][1],z=e+k.cap/k.rate;if(roto(e,q[0]))lv=0;else if(z<q[0]){P.push([z,0]);E.push([z,q[0]]);lv=0}else lv=k.cap-k.rate*(q[0]-e)}P.push([q[0],lv],[q[1],k.cap])});
 const u0=k.S[k.S.length-1][1],zf=u0+k.cap/k.rate;if(zf<T){P.push([zf,0],[T,0]);E.push([zf,T])}else if(u0<T)P.push([T,k.cap-k.rate*(T-u0)]);
 [0,.5,1].forEach(f=>{s.append('line').attr('x1',l).attr('x2',w).attr('y1',y(k.cap*f)).attr('y2',y(k.cap*f)).style('stroke',f?'var(--e)':'var(--color-fg)');tx(s,l-7,y(k.cap*f)+4,I(Math.round(k.cap*f)),'end')});
 tx(s,l,12,'Litros en el tinaco, día por día');
 s.append('path').attr('d',d3.area().x(p=>x(p[0])).y0(y(0)).y1(p=>y(p[1]))(P)).style('fill',W);
 E.forEach(q=>s.append('rect').attr('x',x(q[0])).attr('width',Math.max(2,x(q[1])-x(q[0]))).attr('y',t).attr('height',h-b-t+7).style('fill',X));
 if(E.length)tx(s,w,12,'En rojo, sin agua','end','k');
 [1,10,20,T/24].forEach(d=>tx(s,d===T/24?w:x((d-.5)*24),h-6,d,d===T/24?'end':'middle'));
 const at=u=>{if(u<P[0][0])return null;const i=d3.bisector(p=>p[0]).right(P,u)-1,p=P[i],q=P[i+1];return !q?Math.max(0,k.cap-k.rate*(u-p[0])):q[0]===p[0]?q[1]:p[1]+(q[1]-p[1])*(u-p[0])/(q[0]-p[0])};
 s.on('pointermove',e=>{const m=d3.pointer(e),u=Math.max(0,Math.min(T-1,x.invert(m[0]))),v=at(u);c.show(m[0],m[1],cuando(Math.floor(u))+': '+(v===null?'antes del primer turno':E.some(q=>u>=q[0]&&u<q[1])?'vacío':I(Math.round(v/10)*10)+' litros'))}).on('pointerleave',c.hide)});
document.querySelectorAll('.av #ts,.av #to,.av #tp,.av #tg').forEach(e=>['input','change'].forEach(n=>e.addEventListener(n,()=>{document.querySelectorAll('.av #tol').forEach(x=>{x.hidden=mval('.av #ts','1')!=='0'});tanque();visitas.once('tinaco')})));
const norm=t=>String(t).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
dash.draw('rows',(el)=>{const d=dash.data('calendar');el.replaceChildren();if(d.status!=='ok')return;const q=norm(mval('.av #q',''));
 d.data.filter(r=>norm(r.name+' '+r.sector).includes(q)).sort((a,b)=>a.hours_per_week-b.hours_per_week).forEach(r=>{const tr=document.createElement('tr');tr.dataset.key=r.id;['name','horario','days_per_week','hours_per_week'].forEach(k=>{const td=document.createElement('td');td.textContent=r[k]||'Sin servicio';tr.append(td)});el.append(tr)})});
document.querySelectorAll('.av #q').forEach(i=>i.addEventListener('input',()=>dash.draw('rows')));
document.querySelectorAll('.av #mv').forEach(e=>e.addEventListener('change',()=>{document.querySelectorAll('.av .ms').forEach(x=>{x.hidden=e.value!=='day'});dash.draw('mapc');dash.draw('mdate')}));
document.querySelectorAll('.av #mi').forEach(e=>e.addEventListener('input',()=>{dash.draw('mapc');dash.draw('mdate')}));
dash.draw('promises',(el)=>{const d=dash.data('second_line');el.replaceChildren();if(d.status!=='ok')return;d.data.forEach(r=>{const tr=document.createElement('tr');tr.dataset.key=r.n;['said','what'].forEach(k=>{const td=document.createElement('td');td.textContent=r[k];tr.append(td)});const td=document.createElement('td');if(/^https?:\/\//.test(r.url)){const a=document.createElement('a');a.href=r.url;a.target='_blank';a.rel='noopener';a.textContent='Ver';td.append(a)}tr.append(td);el.append(tr)})});
