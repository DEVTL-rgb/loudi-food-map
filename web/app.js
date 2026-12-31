'use strict';
const $=s=>document.getElementById(s), live=location.protocol==='http:'&&location.hostname==='127.0.0.1';
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const money=r=>r.other_price&&r.price!==r.other_price?'¥'+Math.min(r.price,r.other_price)+'–'+r.cap:'¥'+r.price;
const short=r=>r.name.split(/[（(]/)[0], byId=id=>DB.rows.find(r=>r.id===id);
const dist=(a,b)=>Math.hypot((a.lat-b.lat)*111.2,(a.lng-b.lng)*98.45);
const locs=DB.borders.map(x=>x.properties.name);
const presets=['米粉','三合汤','酸辣','麻辣','清淡','腊味','鱼头','家常','香甜','小吃'];
let ranked=[],selected,view='city',seq=0;
$('engine').textContent=live?'本地 AI 模式':'离线地图';
$('area').innerHTML+=locs.map(d=>`<option>${d}</option>`).join('');
$('chips').innerHTML=presets.map(s=>`<button data-flavor="${s}">${s}</button>`).join('')+'<button class="camera" id="camera">＋ 以图找菜</button>';
const words=Object.keys(Object.values(DB.affinity)[0]);
function gram(s){return new Set((s.match(/[\u3400-\u9fff]+/g)||[]).flatMap(w=>Array.from(w.slice(1),(_,i)=>w.slice(i,i+2))))}
function offline(q,cap,area){
  const mild=/不吃辣|不要辣|无辣|不能吃辣|不辣|忌辣/.test(q);
  if(mild) q='清淡 '+q.replace(/不吃辣|不要辣|无辣|不能吃辣|不辣|忌辣/g,'');
  const tags=words.filter(w=>q.includes(w)), g=gram(q),out=[];
  for(const r of DB.rows){
    if(!r.active||r.cap>cap||area&&area!==r.district)continue;
    const text=[...r.tags,...r.dishes,r.name].join(' '),rg=gram(text);
    if(mild&&(!r.tags.includes('清淡')||/[辣椒]/.test(text)))continue;
    let sem=tags.length?tags.reduce((s,t)=>s+DB.affinity[r.id][t],0)/tags.length:.5;
    let lit=q.length===1?Number(text.includes(q)):[...g].filter(x=>rg.has(x)).length/Math.max(g.size,1);
    let tag=tags.filter(x=>r.tags.includes(x)).length/Math.max(tags.length,1);
    out.push({id:r.id,score:.45*sem+.30*lit+.10*tag+.15*(1-r.cap/cap),literal:lit,tag,semantic:sem});
  }
  out.sort((a,b)=>b.score-a.score||byId(a.id).cap-byId(b.id).cap||a.id.localeCompare(b.id));
  return {items:out,tags,message:tags.length?'离线使用预计算的 BGE 标签向量':'按菜名片段和价格排序'};
}
async function search(e){
  if(e)e.preventDefault();
  if(!$('form').reportValidity())return;
  const curr=++seq,q=$('q').value.trim(),cap=+$('budget').value,area=$('area').value;
  let ans;
  for(const b of document.querySelectorAll('[data-flavor]'))b.classList.toggle('on',q===b.dataset.flavor);
  const n=q.match(/(?:不超过|人均|预算|最多|上限)\s*(\d{1,4})\s*(?:块|元)?/);
  if(n&&+n[1]>0&&+n[1]<cap){$('budget').value=n[1];return search()}
  if(live){
    $('status').textContent='正在本机解析口味与计算向量…';
    try{ans=await post('/query',{q,cap,area})}
    catch{ans=offline(q,cap,area);ans.message='本地模型不可用，已切换离线排序'}
  }else ans=offline(q,cap,area);
  if(curr!==seq)return;
  ranked=ans.items.map(x=>({...byId(x.id),...x}));
  ranked.forEach((r,i)=>{r.order=i+1;r.matched=ans.tags.filter(x=>r.tags.includes(x))});
  const isUnknown=q&&ranked.length&&!ranked.some(r=>r.literal>0||r.tag>0);
  $('status').textContent=ans.message+(ans.tags.length?' · '+ans.tags.join('、'):'')+(isUnknown?' · 未命中菜名或标签，仅列相近候选':'')+' · 每店限额，口味为菜名推断';
  selected=ranked[0];view=area?'zoom':'city';$('list').scrollTop=0;
  render()
}
function select(id,next){
  selected=ranked.find(r=>r.id===id)||selected;
  view=next||view;render();
  let el=$('list').querySelector('.on');
  if(el)$('list').scrollTop=el.offsetTop-$('list').offsetTop;
  if(innerWidth<760)$('map').scrollIntoView({block:'start',behavior:'smooth'})
}
function render(){
  $('num').textContent=ranked.length+' 家候选';
  $('list').innerHTML=ranked.map((r,i)=>`<button data-choose="${r.id}" class="${r.id===selected.id?'on':''}"><div class="resulttop"><strong><i>${String(i+1).padStart(2,'0')}</i>${esc(short(r))}</strong><b class="cost">${money(r)}</b></div><div class="resultbody"><p>${r.district}　${esc(r.dishes.slice(0,2).join(' / '))}</p><div class="reason">${r.matched.length?'偏好相符　'+esc(r.matched.join('、')):r.literal>0?'有相同菜名或字词':'其他候选'}</div></div></button>`).join('')||'<p class="blank">没有符合条件的店。请调整预算或地区。</p>';
  for(const mode of ['city','tour','zoom'])$(mode).classList.toggle('on',mode===view);
  if(!selected){$('map').innerHTML='';$('caption').textContent='当前没有符合条件的点位';$('detail').innerHTML='<p class="blank">暂无结果。资料不全时，地图会保留空白。</p>';return}
  const r=selected;
  if(view==='tour'){tour(r);return}
  if(view==='zoom')pinmap(ranked.filter(x=>x.district===r.district),false);else citymap();
  $('detail').innerHTML=`<div class="eyebrow">${r.district}　 /　${r.id}　 /　人均 ${money(r)}</div>
  <h3>${esc(r.name)}</h3><p>${esc(r.address)}　</p>
  <p class="story">${esc(r.culture)}</p><p>菜品线索　${esc(r.dishes.join('、'))}</p>
  <p class="hint">${esc(r.note)}${r.other_price?' 检索按较高价计算。':''}</p>
  <div class="actions"><button id="plan">从这里规划路线 →</button><button id="why">推荐依据</button></div>`;
  $('plan').onclick=()=>{view='tour';render()};
  $('why').onclick=()=>show(`<h2>${esc(r.name)}</h2><p>语义相似度 ${r.semantic.toFixed(3)}，字词重合度 ${r.literal.toFixed(3)}，偏好标签覆盖 ${r.tag.toFixed(3)}，综合分 ${r.score.toFixed(3)}。分值用来排序，不能解释成满意概率。</p><p>${esc(r.evidence)}</p><p>${esc(r.note)}</p>`)
}
const paper=`<defs><pattern id="dots" width="15" height="15" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r=".8" fill="#977e43" opacity=".18"/></pattern><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(33)"><path d="M0 0V6" stroke="#294b39" stroke-width=".8" opacity=".17"/></pattern>
<g id="hill" stroke="#708977" stroke-linejoin="round" stroke-width="1.5"><path d="M0 40Q16 25 25 8L36 20L49 0L75 40" fill="#c3ceb3"/><path d="M26 40L49 0L44 21L54 14L75 40M8 36L24 13L19 33" fill="#95ad91"/><path d="M0 44H60M45 48H79" fill="none"/></g></defs>
<rect width="800" height="410" fill="url(#dots)"/><g transform="translate(748,48)" fill="#355142"><text x="0" y="-17" font-size="13" text-anchor="middle" font-family="Georgia">N</text><path d="M0 -12L-7 13L0 8L7 13Z"/><path d="M0 -7V6L5 10Z" fill="#fff8ea"/></g>`;
function citymap(){
  const geo=DB.borders,coords=geo.flatMap(o=>o.geometry.coordinates.flat(2));
  const xs=coords.map(p=>p[0]),ys=coords.map(p=>p[1]),left=Math.min(...xs),top=Math.max(...ys);
  const scale=Math.min(714/((Math.max(...xs)-left)*.886),365/(top-Math.min(...ys)));
  const px=([x,y])=>[400+(x-(left+Math.max(...xs))/2)*scale*.886,218+((top+Math.min(...ys))/2-y)*scale];
  let svg=paper+`<use href="#hill" transform="translate(59 302) scale(1.2)"/><use href="#hill" transform="translate(120 332) scale(.72)"/><use href="#hill" transform="translate(611 73) scale(.8)"/><g transform="translate(682 97)" fill="none" stroke="#65836c" stroke-width="2"><path d="M-7 -5q6 -2 12 5q4 -8 13 -10M20 -20q4 -1 8 4q5 -6 10 -7"/></g>`;
  let pins='';
  const colors=['#a6c8b3','#e6c893','#c3d4b1','#e5b597','#a7c8c2'];
  geo.forEach((o,i)=>{
    const name=o.properties.name,group=ranked.filter(r=>r.district===name),active=selected.district===name;
    const path=o.geometry.coordinates.map(poly=>poly.map(ring=>'M'+ring.map(p=>px(p).map(x=>x.toFixed(1)).join(',')).join('L')+'Z').join('')).join('');
    svg+=`<g data-region="${name}"><path d="${path}" stroke="#fffcf2" stroke-width="4" stroke-linejoin="round" fill="${group.length?colors[i]:'#e3dfcf'}"/><path d="${path}" fill="url(#hatch)" stroke="#626d53" stroke-width=".75"/></g>`;
    const pos=px(o.properties.centroid),item=active?selected:group[0];
    let [x,y]=item?px([item.lng,item.lat]):pos;
    
    const tx=pos[0],ty=pos[1]+[-46,46,-46,48,-46][i],bg=active?'#a83621':'#285847';
    pins+=`<g ${group.length?'data-region="'+name+'" tabindex="0" role="button" aria-label="'+name+'共'+group.length+'家"':''}>
    <path d="M${x} ${y}L${tx} ${ty}" stroke="${bg}" fill="none" stroke-width="1.5"/>
    <circle cx="${x}" cy="${y}" r="${active?10:7}" fill="${bg}" stroke="white" stroke-width="3"/>
    <rect x="${tx-58}" y="${ty-18}" width="116" height="36" rx="6" fill="${group.length?bg:'#868578'}"/>
    <text x="${tx}" y="${ty+6}" text-anchor="middle" font-size="17" font-weight="bold" fill="#fffdf1">${name} ${group.length}</text></g>`
  });
  $('map').innerHTML=svg+pins;
  $('caption').textContent='点击街区查看各店位置　·　数字为预算内候选家数，圆点为区内代表店'
}


function pinmap(rows,route){
 const xs=rows.map(x=>x.lng),ys=rows.map(x=>x.lat),cx=(Math.max(...xs)+Math.min(...xs))/2,cy=(Math.max(...ys)+Math.min(...ys))/2;
 const scale=Math.min(555/Math.max(.4,(Math.max(...xs)-Math.min(...xs))*98.45),240/Math.max(.4,(Math.max(...ys)-Math.min(...ys))*111.2));
 const pts=rows.map(x=>[400+(x.lng-cx)*98.45*scale,233+(cy-x.lat)*111.2*scale]);
 const grid=[.05,.1,.2,.5,1,2,5,10,20,50,100].find(x=>x*scale>=70)||100,step=grid*scale;
 let svg=paper,labels='',dots='',busy=[];
 for(let i=400%step;i<740;i+=step)if(i>75)svg+=`<line x1="${i}" y1="65" x2="${i}" y2="405" stroke="#ded8bc"/><text x="${i}" y="83" font-size="12" fill="#807760">${(cx+(i-400)/scale/98.45).toFixed(3)}°E</text>`;
 for(let j=233%step;j<410;j+=step)if(j>103&&j<360)svg+=`<path d="M0 ${j}H800" stroke="#ded8bc"/><text x="8" y="${j-4}" font-size="12" fill="#807760">${(cy-(j-233)/scale/111.2).toFixed(3)}°N</text>`;
 if(route) svg+=`<polyline points="${pts.map(p=>p.join(',')).join(' ')}" stroke="#b83620" stroke-width="4" fill="none" stroke-dasharray="9 6"/>`;
 pts.forEach(([x,y],i)=>{
   const r=rows[i],active=r.id===selected.id,c=active?'#ae351f':'#215e50';
   let a=x,b=y;
   for(let k=0;k<150&&busy.some(([u,v])=>Math.hypot(u-a,v-b)<37);k++){
     a=x+Math.cos(k*2.4)*Math.sqrt(k+1)*15;b=y+Math.sin(k*2.4)*Math.sqrt(k+1)*15;
     a=Math.min(773,Math.max(32,a));b=Math.min(377,Math.max(95,b));
   }
   busy.push([a,b]);
   svg+=`<path d="M${x} ${y}L${a} ${b}" stroke="#485f47"/><circle cx="${x}" cy="${y}" r="4" fill="#232e27"/>`;
   dots+=`<g data-id="${r.id}" tabindex="0" role="button" aria-label="${esc(r.name)}"><title>${esc(r.name)}　${money(r)}</title><circle cx="${a}" cy="${b}" r="17" stroke="#fff8e7" stroke-width="3" fill="${c}"/><text text-anchor="middle" x="${a}" y="${b+6}" font-size="17" font-weight="700" fill="white">${route?i+1:r.order}</text></g>`;
   if(route||active||rows.length<=3){
     let t=short(r).slice(0,9),w=t.length*17+18,l=Math.max(4,Math.min(796-w,a-w/2)),h=b>320?b-51:b+22;
     labels+=`<g data-id="${r.id}"><rect x="${l}" y="${h}" width="${w}" height="29" rx="5" fill="#fffdf7" stroke="#d0c5a8"/><text x="${l+w/2}" y="${h+20}" fill="${c}" text-anchor="middle" font-weight="bold" font-size="16">${esc(t)}</text></g>`
   }
 });
 $('map').innerHTML=svg+labels+dots+`<path d="M24 382v6h${step}v-6" stroke="#354838" stroke-width="2" fill="none"/><text x="30" y="379" font-size="14" fill="#354838">${grid} km</text>`;
 $('caption').textContent=selected.district+'　·　'+(route?'序号为游览次序，虚线为直线示意':'序号对应食单名次，重叠点由引线标出')+'　·　虚构坐标'
}
function tour(start){
 let stops=[start],sum=0,km=[];
 while(stops.length<3){
   const prev=stops.at(-1);
   const next=ranked.filter(r=>r.district===start.district&&!stops.includes(r)&&dist(prev,r)<=5)
     .sort((a,b)=>(b.score-.12*dist(prev,b))-(a.score-.12*dist(prev,a)))[0];
   if(!next)break;
   let d=dist(prev,next);km.push(d);sum+=d;stops.push(next)
 }
 pinmap(stops,true);
 $('detail').innerHTML=`<h3>${start.district}寻味路线　${stops.length} 站</h3><p class="hint">${stops.length>1?'直线合计约 '+sum.toFixed(2)+' 公里。按同区、单段直线不超过 5 公里选点，路线仅作示意。':'同区 5 公里内没有第二家符合条件的店，可换起点或调整预算。'} 每站消费一次，按较高人均合计约 ¥${stops.reduce((s,r)=>s+r.cap,0)}。</p>`+
 stops.map((r,i)=>`<div class="tourrow"><b>0${i+1}</b><span><button data-choose="${r.id}">${esc(r.name)}</button>${money(r)}<br>${esc(r.dishes[0])} ${i?'　·　距上站直线 '+km[i-1].toFixed(2)+' km':''}</span></div>`).join('')
}
function show(html){$('about').innerHTML=html;$('modal').showModal()}
function activate(e){
 const t=e.target.closest('[data-region],[data-id],[data-choose],[data-flavor]');
 if(!t)return;
 if(t.dataset.region){let r=ranked.find(x=>x.district===t.dataset.region);if(r)select(selected.district===t.dataset.region?selected.id:r.id,'zoom')}
 if(t.dataset.id||t.dataset.choose)select(t.dataset.id||t.dataset.choose,'zoom');
 if(t.dataset.flavor){$('q').value=t.dataset.flavor;search()}
}
document.addEventListener('click',activate);
$('map').onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();activate(e)}};
$('form').onsubmit=search;

$('area').onchange=()=>search();
for(const mode of ['tour','zoom','city'])$(mode).onclick=()=>{view=mode;render()};
$('reset').onclick=()=>{$('q').value='';$('budget').value=80;$('area').value='';$('photos').hidden=true;search()};
$('explain').onclick=()=>show('<h2>合成数据演示</h2><p>示例包含 5 个虚构街区和 15 家虚构店铺。所有价格和位置均为演示数据，不能用于导航。</p><p>系统先筛选预算和地区，再依据语义相似度、字词重合、标签匹配和预算余量排序。地图数字为符合预算条件的候选数。</p><p>离线版使用预计算标签向量。运行 Python 服务后可用 Qwen、BGE 和 CLIP 处理偏好及照片。</p>');
async function post(url,payload){
 const resp=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
 if(!resp.ok)throw Error('服务暂不可用');
 return resp.json()
}
$('camera').onclick=()=>{
 if(!live)return show('<h2>用照片找口味</h2><p>请先在项目目录运行 <code>python app.py</code>，从本机网址打开地图，再选择一张菜品照片。图片只在本机处理，离线单文件不含模型权重。</p>');
 $('photo').click()
};
$('photo').onchange=async e=>{
 let file=e.target.files[0];if(!file)return;
 if(file.size>6000000){show('<p>请选择小于 6 MB 的菜品照片。</p>');return}
 const box=$('photos');box.hidden=false;box.textContent='本机 CLIP 识别中…';
 try{
  const resp=await fetch('/photo',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});
  const a=await resp.json();if(!resp.ok)throw Error();
  box.innerHTML='仅供参考，请选一个接近的类别 '+a.filter(x=>x.tag!=='其他').map(x=>`<button data-flavor="${esc(x.tag)}">${esc(x.tag)}</button>`).join('')
 }catch{box.textContent='识别失败，请检查图片格式或本地模型。'}finally{e.target.value=''}
};
search();

