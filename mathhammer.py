"""Mathhammer page: unit vs unit damage calculator (Monte Carlo + averages). Static page, no data needed."""

MH_CSS = """
.mh-grid{display:grid;grid-template-columns:1.35fr 1fr;gap:28px;margin-top:8px}.mh-grid>div{min-width:0}
.mh label{display:block;font-family:var(--mono);font-size:11px;color:var(--muted);margin-bottom:3px}
.mh .row{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:10px}.mh .row>div{min-width:0}
.mh input[type=text],.mh input[type=number],.mh select{width:100%}
.mh .w70{width:70px}.mh .w90{width:90px}.mh .w130{width:130px}.mh .w180{width:180px}
.wpn{border:1px solid var(--rule);border-radius:3px;padding:12px;margin-bottom:12px}
.wpn .top{display:flex;gap:10px;align-items:flex-end;flex-wrap:wrap}
.chk{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--text2);margin:6px 14px 0 0;cursor:pointer}
.chk input{accent-color:#d0262d}
.xbtn{background:transparent;border:1px solid var(--rule2);color:var(--text2);border-radius:3px;padding:7px 10px;cursor:pointer;font:inherit;font-size:13px}
.xbtn:hover{color:var(--text);border-color:var(--red)}
.res .big{font-family:var(--mono);font-size:34px;color:var(--text);line-height:1.1}
.res .kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:10px 0 16px}.res .kpis>div{border-top:2px solid var(--red);padding-top:8px;min-width:0}
.res .kpis span{display:block;font-family:var(--mono);font-size:11px;color:var(--muted)}
.funnel td{padding:6px 8px}.sticky{position:sticky;top:60px}
@media(max-width:900px){.mh-grid{grid-template-columns:1fr}.sticky{position:static}.res .kpis{grid-template-columns:repeat(2,1fr)}}
"""

MH_BODY = r"""
<section class="mh"><div class="mh-grid">
<div>
  <h2>Attacker</h2>
  <div class="row">
    <div style="flex:1 1 240px"><label for="aname">Unit name (start typing to pick a saved or team unit)</label><input type="text" id="aname" value="My unit" list="alist" autocomplete="off"><datalist id="alist"></datalist></div>
    <div style="align-self:flex-end"><button class="xbtn" id="saveA" type="button">Save unit</button> <button class="xbtn" id="delA" type="button">Delete saved</button> <button class="xbtn" id="teamA" type="button">Copy for team library</button></div>
  </div>
  <div id="weapons"></div>
  <button class="xbtn" id="addW" type="button">+ Add weapon profile</button>

  <h3>Hit roll</h3>
  <div class="row">
    <div class="w130"><label for="hmod">Hit modifier</label><select id="hmod"><option value="1">+1 to hit</option><option value="0" selected>None</option><option value="-1">-1 to hit</option></select></div>
    <div class="w180"><label for="hrr">Re-roll hits</label><select id="hrr"><option value="none">None</option><option value="ones">Re-roll 1s</option><option value="all">Re-roll all failed</option></select></div>
    <div class="w130"><label for="hcrit">Critical hits on</label><select id="hcrit"><option value="6">6</option><option value="5">5+</option><option value="4">4+</option></select></div>
  </div>
  <label class="chk"><input type="checkbox" id="gsus"> Sustained hits (all weapons)</label>
  <span class="row" style="display:inline-flex;margin:0"><input class="w70" type="number" id="gsusx" value="1" min="1" max="3" aria-label="Sustained hits value"></span>
  <label class="chk"><input type="checkbox" id="glet"> Lethal hits (all weapons)</label>

  <h3>Wound roll</h3>
  <div class="row">
    <div class="w130"><label for="wmod">Wound modifier</label><select id="wmod"><option value="1">+1 to wound</option><option value="0" selected>None</option><option value="-1">-1 to wound</option></select></div>
    <div class="w180"><label for="wrr">Re-roll wounds</label><select id="wrr"><option value="none">None</option><option value="ones">Re-roll 1s</option><option value="all">Re-roll all failed</option></select></div>
    <div class="w130"><label for="wcrit">Critical wounds on</label><select id="wcrit"><option value="6">6</option><option value="5">5+ (Anti-X 5+)</option><option value="4">4+ (Anti-X 4+)</option><option value="3">3+ (Anti-X 3+)</option><option value="2">2+ (Anti-X 2+)</option></select></div>
  </div>
  <label class="chk"><input type="checkbox" id="gdev"> Devastating wounds (all weapons)</label>

  <h2 style="margin-top:28px">Target</h2>
  <div class="row">
    <div style="flex:1 1 240px"><label for="dname">Target name (start typing to pick a saved or team target)</label><input type="text" id="dname" value="Target" list="tlist" autocomplete="off"><datalist id="tlist"></datalist></div>
    <div style="align-self:flex-end"><button class="xbtn" id="saveT" type="button">Save target</button> <button class="xbtn" id="delT" type="button">Delete saved</button> <button class="xbtn" id="teamT" type="button">Copy for team library</button></div>
  </div>
  <div class="row">
    <div class="w70"><label for="dT">Toughness</label><input type="number" id="dT" value="4" min="1"></div>
    <div class="w70"><label for="dSv">Save (+)</label><input type="number" id="dSv" value="3" min="2" max="7"></div>
    <div class="w70"><label for="dInv">Invuln (+)</label><input type="number" id="dInv" value="0" min="0" max="6" title="0 = none"></div>
    <div class="w70"><label for="dW">Wounds</label><input type="number" id="dW" value="2" min="1"></div>
    <div class="w70"><label for="dN">Models</label><input type="number" id="dN" value="5" min="1"></div>
    <div class="w70"><label for="dFnp">FNP (+)</label><input type="number" id="dFnp" value="0" min="0" max="6" title="0 = none"></div>
  </div>
  <label class="chk"><input type="checkbox" id="dCov"> In cover (+1 to armour save)</label>
  <label class="chk"><input type="checkbox" id="dRed"> -1 damage</label>
  <label class="chk"><input type="checkbox" id="dHalf"> Halve damage</label>
  <label class="chk"><input type="checkbox" id="dSt"> Stealth / -1 to be hit</label>
</div>

<div><div class="sticky res">
  <h2 id="rtitle">Result</h2>
  <div class="kpis">
    <div><span>Average damage</span><div class="big" id="kDmg">–</div></div>
    <div><span>Average models slain</span><div class="big" id="kKill">–</div></div>
    <div><span>Chance to wipe</span><div class="big" id="kWipe">–</div></div>
  </div>
  <div class="tbl"><table class="funnel"><thead><tr><th>Step</th><th class="num">Average</th></tr></thead><tbody id="funnel"></tbody></table></div>
  <div id="dist" style="height:260px;margin-top:12px"></div>
  <p class="src" id="rnote"></p>
  <p><button class="xbtn" id="share" type="button">Copy link to this matchup</button> <span class="src" id="shared"></span></p>
</div></div>
</div></section>

<section><h2>How it works</h2>
<p class="note">Every combination is rolled 20,000 times, so variable attacks and damage (D3, D6+1, 2D6), re-rolls, feel no pain and wasted damage on each model are all counted properly. Rules applied: an unmodified 1 always fails and an unmodified 6 always hits and wounds; hit and wound modifiers are capped at ±1 (Stealth counts towards the hit cap); Lethal hits wound automatically on a critical hit; Sustained hits add extra hits on a critical hit; Devastating wounds skip all saves on a critical wound; Twin-linked re-rolls failed wounds; Torrent hits automatically; Blast adds 1 attack per 5 target models; cover adds 1 to the armour save except for a 3+ or better save against AP 0; damage beyond a model's remaining wounds is lost. Check your codex and the latest Event Companion for any rule that works differently in 11th edition.</p>
<p class="src" id="libnote">Type a unit or target name and pick it from the suggestions to load it. Saved units and targets stay in this browser. Team units are shared with everyone: use "Copy for team library" and paste the result into <code>data/units.json</code> on GitHub.</p></section>
"""

MH_JS = r"""
(function(){
const $=id=>document.getElementById(id);
const C={red:'#d0262d',g2:'#4a4343',text:'#e6e0d3',text2:'#b3aa9b',muted:'#8a8176',rule:'#2a2525'};
let wid=0;
function wRow(w){w=Object.assign({name:'Weapon',m:5,a:'2',bs:3,s:4,ap:1,d:'1',sus:0,let:false,dev:false,tl:false,tor:false,blast:false},w||{});
 const id='w'+(wid++);const el=document.createElement('div');el.className='wpn';el.dataset.id=id;
 el.innerHTML=`<div class="top">
 <div class="w180"><label>Weapon</label><input type="text" data-k="name" value="${esc(w.name)}"></div>
 <div class="w70"><label>Models</label><input type="number" data-k="m" min="1" value="${w.m}"></div>
 <div class="w70"><label>Attacks</label><input type="text" data-k="a" value="${esc(w.a)}" title="e.g. 2, D6, D6+1, 2D3"></div>
 <div class="w70"><label>BS/WS (+)</label><input type="number" data-k="bs" min="2" max="6" value="${w.bs}"></div>
 <div class="w70"><label>Strength</label><input type="number" data-k="s" min="1" value="${w.s}"></div>
 <div class="w70"><label>AP (-)</label><input type="number" data-k="ap" min="0" max="6" value="${w.ap}"></div>
 <div class="w70"><label>Damage</label><input type="text" data-k="d" value="${esc(w.d)}" title="e.g. 1, D3, D6+1"></div>
 <button class="xbtn" type="button" data-del>Remove</button></div>
 <div><label class="chk">Sustained hits <input type="number" data-k="sus" min="0" max="3" value="${w.sus}" style="width:56px"></label>
 <label class="chk"><input type="checkbox" data-k="let" ${w.let?'checked':''}> Lethal hits</label>
 <label class="chk"><input type="checkbox" data-k="dev" ${w.dev?'checked':''}> Devastating wounds</label>
 <label class="chk"><input type="checkbox" data-k="tl" ${w.tl?'checked':''}> Twin-linked</label>
 <label class="chk"><input type="checkbox" data-k="tor" ${w.tor?'checked':''}> Torrent</label>
 <label class="chk"><input type="checkbox" data-k="blast" ${w.blast?'checked':''}> Blast</label></div>`;
 el.querySelector('[data-del]').onclick=()=>{el.remove();run();};
 el.querySelectorAll('input').forEach(i=>i.addEventListener('input',deb));
 $('weapons').appendChild(el);}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function readW(el){const o={};el.querySelectorAll('[data-k]').forEach(i=>{const k=i.dataset.k;o[k]=i.type==='checkbox'?i.checked:(i.type==='number'?+i.value:i.value.trim());});return o;}
const IDS=['aname','hmod','hrr','hcrit','gsus','gsusx','glet','wmod','wrr','wcrit','gdev','dname','dT','dSv','dInv','dW','dN','dFnp','dCov','dRed','dHalf','dSt'];
function getState(){const s={w:[...document.querySelectorAll('.wpn')].map(readW)};IDS.forEach(k=>{const e=$(k);s[k]=e.type==='checkbox'?e.checked:e.value;});return s;}
function setState(s){$('weapons').innerHTML='';(s.w&&s.w.length?s.w:[{}]).forEach(wRow);IDS.forEach(k=>{if(s[k]===undefined)return;const e=$(k);if(e.type==='checkbox')e.checked=!!s[k];else e.value=s[k];});run();}
function dice(x){x=String(x||'1').toUpperCase().replace(/\s/g,'');const m=x.match(/^(\d*)D(\d+)([+-]\d+)?$/);if(m)return{n:+(m[1]||1),s:+m[2],p:+(m[3]||0)};const v=parseInt(x,10);return{n:0,s:0,p:isNaN(v)?1:v};}
function roll(d){let t=d.p;for(let i=0;i<d.n;i++)t+=1+Math.floor(Math.random()*d.s);return Math.max(0,t);}
function avg(d){return d.n*(d.s+1)/2+d.p;}
const d6=()=>1+Math.floor(Math.random()*6);
function woundNeed(S,T){if(S>=2*T)return 2;if(S>T)return 3;if(S===T)return 4;if(2*S<=T)return 6;return 5;}
let t0=null;function deb(){clearTimeout(t0);t0=setTimeout(run,250);}
let chart=null;
function run(){
 const s=getState();const ws=s.w.map(w=>Object.assign({},w,{A:dice(w.a),D:dice(w.d)}));
 const T=+s.dT||1,Sv=+s.dSv||7,Inv=+s.dInv||0,W=Math.max(1,+s.dW||1),N=Math.max(1,+s.dN||1),Fnp=+s.dFnp||0;
 const hm=Math.max(-1,Math.min(1,+s.hmod-(s.dSt?1:0))),wm=+s.wmod,hc=+s.hcrit,wc=+s.wcrit;
 const TR=20000;let sumDmg=0,sumKill=0,wipes=0,sA=0,sH=0,sW=0,sU=0,sMW=0;const hist=new Array(N+1).fill(0);
 for(let t=0;t<TR;t++){
  let cur=W,killed=0,dmg=0;
  for(const w of ws){
   if(killed>=N)break;
   let atk=0;for(let i=0;i<w.m;i++)atk+=roll(w.A)+(w.blast?Math.floor(N/5):0);sA+=atk;
   const sus=Math.max(w.sus||0,s.gsus?(+s.gsusx||1):0),leth=w.let||s.glet,dev=w.dev||s.gdev;
   let hits=0,auto=0;
   for(let i=0;i<atk;i++){
    if(w.tor){hits++;continue;}
    let r=d6(),crit=r>=hc,ok=r!==1&&(crit||r+hm>=w.bs);
    if(!ok&&(s.hrr==='all'||(s.hrr==='ones'&&r===1))){r=d6();crit=r>=hc;ok=r!==1&&(crit||r+hm>=w.bs);}
    if(!ok)continue;
    if(crit&&leth)auto++;else hits++;
    if(crit&&sus)hits+=sus;
   }
   sH+=hits+auto;
   const need=woundNeed(w.s,T);let wounds=[];
   for(let i=0;i<auto;i++)wounds.push(false);
   const rr=w.tl?'all':s.wrr;
   for(let i=0;i<hits;i++){
    let r=d6(),crit=r>=wc,ok=r!==1&&(crit||r+wm>=need);
    if(!ok&&(rr==='all'||(rr==='ones'&&r===1))){r=d6();crit=r>=wc;ok=r!==1&&(crit||r+wm>=need);}
    if(ok)wounds.push(crit&&dev);
   }
   sW+=wounds.length;
   let arm=Sv+w.ap;if(s.dCov&&!(Sv<=3&&w.ap===0))arm-=1;const save=Math.min(Inv>0?Inv:99,Math.max(2,arm));
   for(const mortal of wounds){
    if(killed>=N)break;
    if(!mortal){const r=d6();if(r!==1&&r>=save)continue;}else sMW++;
    sU++;
    let dd=roll(w.D);if(s.dHalf)dd=Math.ceil(dd/2);if(s.dRed)dd=Math.max(1,dd-1);
    if(Fnp>0){let k=0;for(let j=0;j<dd;j++)if(d6()<Fnp)k++;dd=k;}
    const dealt=Math.min(dd,cur);cur-=dealt;dmg+=dealt;
    if(cur<=0){killed++;cur=W;}
   }
  }
  sumDmg+=dmg;sumKill+=killed;if(killed>=N)wipes++;hist[killed]++;
 }
 $('rtitle').textContent=(s.aname||'Attacker')+' vs '+(s.dname||'Target');
 $('kDmg').textContent=(sumDmg/TR).toFixed(1);$('kKill').textContent=(sumKill/TR).toFixed(2);$('kWipe').textContent=Math.round(100*wipes/TR)+'%';
 $('funnel').innerHTML=[['Attacks',sA],['Hits (incl. lethal and sustained)',sH],['Wounds',sW],['Devastating wounds',sMW],['Failed saves',sU],['Damage dealt',sumDmg]].map(r=>`<tr><td>${r[0]}</td><td class="num">${(r[1]/TR).toFixed(2)}</td></tr>`).join('');
 $('rnote').textContent=`Target: T${T}, ${Sv}+ save${Inv?`, ${Inv}++`:''}, ${W}W × ${N}${Fnp?`, ${Fnp}+ FNP`:''}. ${TR.toLocaleString('en-GB')} simulated attack sequences.`;
 const data=hist.map((c,i)=>({y:+(100*c/TR).toFixed(1),color:i===N?C.red:C.g2}));
 if(chart)chart.destroy();
 chart=Highcharts.chart('dist',{chart:{type:'column',backgroundColor:'transparent',style:{fontFamily:"'IBM Plex Sans','Segoe UI',Arial,sans-serif"}},title:{text:'Models slain: how often',style:{color:C.text,fontSize:'14px'}},credits:{enabled:false},legend:{enabled:false},
  xAxis:{categories:hist.map((_,i)=>String(i)),labels:{style:{color:C.text2}},lineColor:C.rule,title:{text:null}},
  yAxis:{title:{text:null},labels:{format:'{value}%',style:{color:C.muted}},gridLineColor:C.rule},
  tooltip:{backgroundColor:'#1a1616',borderColor:'#3e3636',style:{color:C.text},pointFormat:'<b>{point.y}%</b> of the time'},
  plotOptions:{column:{borderWidth:0,pointPadding:.05,groupPadding:.05}},series:[{name:'Chance',data}]});
}
const SHARED=__SHARED__;
const AK='bbw_mh_units',TK='bbw_mh_targets';
const TF=['dname','dT','dSv','dInv','dW','dN','dFnp','dCov','dRed','dHalf','dSt'];
const AF=['aname','hmod','hrr','hcrit','gsus','gsusx','glet','wmod','wrr','wcrit','gdev'];
function store(k){try{return JSON.parse(localStorage.getItem(k)||'{}');}catch(e){return {};}}
function put(k,v){try{localStorage.setItem(k,JSON.stringify(v));}catch(e){}}
function tag(u,src){return Object.assign({},u,{_src:src+(u.faction?' · '+u.faction:'')});}
function attackers(){const o={};(SHARED.attackers||[]).forEach(u=>{if(u.aname)o[u.aname]=tag(u,'Team');});Object.entries(store(AK)).forEach(([k,v])=>o[k]=tag(v,'Saved'));return o;}
function targets(){const o={};(SHARED.targets||[]).forEach(u=>{if(u.dname)o[u.dname]=tag(u,'Team');});Object.entries(store(TK)).forEach(([k,v])=>o[k]=tag(v,'Saved'));return o;}
function fillLists(){const opt=o=>Object.keys(o).sort().map(k=>`<option value="${esc(k)}">${esc(o[k]._src)}</option>`).join('');$('alist').innerHTML=opt(attackers());$('tlist').innerHTML=opt(targets());}
function pick(o,keys){const r={};keys.forEach(k=>r[k]=o[k]);return r;}
function loadTarget(t){TF.forEach(k=>{if(t[k]===undefined)return;const e=$(k);if(e.type==='checkbox')e.checked=!!t[k];else e.value=t[k];});run();}
$('aname').addEventListener('input',()=>{const u=attackers()[$('aname').value];if(u)setState(Object.assign(getState(),u));});
$('dname').addEventListener('input',()=>{const t=targets()[$('dname').value];if(t)loadTarget(t);});
function flash(id,txt){const b=$(id),o=b.textContent;b.textContent=txt;setTimeout(()=>b.textContent=o,1500);}
$('saveA').onclick=()=>{const s=getState();const n=s.aname||'My unit';const p=store(AK);p[n]=Object.assign(pick(s,AF),{w:s.w,aname:n});put(AK,p);fillLists();flash('saveA','Saved');};
$('delA').onclick=()=>{const p=store(AK);if(!p[$('aname').value])return flash('delA','Not saved');delete p[$('aname').value];put(AK,p);fillLists();flash('delA','Deleted');};
$('saveT').onclick=()=>{const s=getState();const n=s.dname||'Target';const p=store(TK);p[n]=Object.assign(pick(s,TF),{dname:n});put(TK,p);fillLists();flash('saveT','Saved');};
$('delT').onclick=()=>{const p=store(TK);if(!p[$('dname').value])return flash('delT','Not saved');delete p[$('dname').value];put(TK,p);fillLists();flash('delT','Deleted');};
function copyJSON(id,obj){const t=JSON.stringify(obj);(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>flash(id,'Copied'),()=>{window.prompt('Copy this into data/units.json:',t);});}
$('teamA').onclick=()=>{const s=getState();copyJSON('teamA',Object.assign(pick(s,AF),{w:s.w,faction:''}));};
$('teamT').onclick=()=>{const s=getState();copyJSON('teamT',Object.assign(pick(s,TF),{faction:''}));};
$('addW').onclick=()=>{wRow({});run();};
$('share').onclick=()=>{const h='#'+btoa(unescape(encodeURIComponent(JSON.stringify(getState()))));history.replaceState(null,'',h);
 (navigator.clipboard?navigator.clipboard.writeText(location.href):Promise.reject()).then(()=>$('shared').textContent='Link copied.',()=>$('shared').textContent='Copy the address from your browser bar.');};
IDS.forEach(k=>{const e=$(k);if(k==='aname')return;e.addEventListener(e.type==='checkbox'||e.tagName==='SELECT'?'change':'input',deb);});
fillLists();
let init=null;try{if(location.hash.length>1)init=JSON.parse(decodeURIComponent(escape(atob(location.hash.slice(1)))));}catch(e){}
setState(init||{w:[{name:'Rifle',m:5,a:'2',bs:3,s:4,ap:1,d:'1'}]});
})();
"""

UNITS_FILE = "data/units.json"

def load_units(path=UNITS_FILE):
    import json
    try:
        with open(path, encoding="utf-8") as f: d = json.load(f)
    except Exception: d = {}
    return {"attackers": [u for u in d.get("attackers", []) if isinstance(u, dict)],
            "targets": [u for u in d.get("targets", []) if isinstance(u, dict)]}

def render_mathhammer(page, state, today, units_path=UNITS_FILE):
    import json
    shared = json.dumps(load_units(units_path), ensure_ascii=False).replace("</", "<\\/")
    body = "<style>" + MH_CSS + "</style>" + MH_BODY + "<script>" + MH_JS.replace("__SHARED__", shared) + "</script>"
    lede = ("Pick your weapons and buffs, pick a target, and see the average damage, models slain and the chance to wipe the unit, "
            "from 20,000 simulated rolls.")
    return page("mathhammer.html", "Mathhammer", "Unit vs unit <b>mathhammer</b>", lede, body, state, today, charts=True)
