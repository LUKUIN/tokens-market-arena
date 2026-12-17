"""A self-contained, offline timeline. Never export the engine's private state."""

import json
from bisect import bisect_left


def replay(s, notes, equity, duration):
    trades = s["trades"]
    events = s.get("event_history", []) + s["events"]
    frames = [[0, s["genesis"], 0, 0, 0]]
    if s.get("opening_frame"):
        frames.append(s["opening_frame"])
    # Count only executions and events known at each quote, including a separate
    # closing frame even when it shares the last tick with the final market quote.
    for p in s["equity_curve"]:
        if not p.get("settlement"):
            frames.append(
                [
                    p["tick"],
                    p["equity"],
                    p.get("seconds", 0),
                    p.get("trade_count"),
                    p.get("event_seq"),
                ]
            )
    frames.append(
        [
            s["tick"],
            round(equity, 2),
            max(duration, frames[-1][2]),
            len(trades),
            s.get("event_seq", len(events)),
        ]
    )
    ticks = [p[0] for p in frames]
    legacy = any(p[3] is None or p[4] is None for p in frames)
    if legacy:
        trade_ticks = [x["tick"] for x in trades]
        for p in frames[1:-1]:
            p[3] = bisect_left(trade_ticks, p[0])
    seq = [p[4] for p in frames]
    timeline = []
    for x in events:
        if x.get("kind") in ("open", "close"):
            continue
        index = bisect_left(ticks, x["tick"], 1) if legacy else bisect_left(seq, x.get("seq", 0), 1)
        timeline.append([x["tick"], x["text"], index])
    tape = dict(
        frames=frames,
        prices=s["price_history"],
        trades=trades,
        notes=[[x["tick"], x["text"]] for x in notes],
        events=timeline,
    )
    raw = json.dumps(tape, ensure_ascii=False, separators=(",", ":"))
    return PLAYER.replace("__DATA__", raw.replace("<", r"\u003c"))


PLAYER = r"""
<section id="replay" hidden>
<style>
#replay .bar{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
#replay h2{margin:0 auto 0 0}
#replay :is(button,select){background:var(--surface);color:var(--ink);font:inherit;font-size:14px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;cursor:pointer}
#replay :is(button:hover,select:hover){border-color:var(--accent)}
#replay #play{background:var(--accent);color:var(--surface);font-weight:bold;min-width:76px}
#replay .board{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(230px,1fr);gap:14px;margin:14px 0}
#replay .pane{padding:14px;background:var(--inset);border-radius:12px;min-width:0}
#replay svg,#seek{display:block;width:100%;height:150px;cursor:pointer;touch-action:pan-y}
#seek{height:22px;margin:0;accent-color:var(--accent)}
#replay output{font:700 21px/1.5 Consolas,monospace;margin-right:auto}
#log{font-size:14px;line-height:1.6;overflow:auto;height:180px;overflow-wrap:anywhere}
#log button{display:block;text-align:left;width:100%;margin:6px 0 0}
#replay small{color:var(--muted)}
#clock{font-variant-numeric:tabular-nums;margin-left:auto}
@media(max-width:730px){#replay .board{grid-template-columns:1fr}#log{height:126px}}
@media print{#replay{display:none}}
</style>
<div class="bar"><h2>逐帧回放</h2><select id="asset" aria-label="图表"><option value="">账户权益</option></select>
<button id="high">权益峰值</button><button id="low">权益低点</button></div>
<div class="board">
<div class="pane"><div class="bar"><output id="figure"></output><small id="clock"></small></div>
<svg id="plot" viewBox="0 0 700 150" preserveAspectRatio="none" role="img" aria-label="全局走势与回放位置">
<path d="M0 25H700M0 75H700M0 125H700" stroke="var(--line)"/>
<path id="trend" fill="none" stroke="var(--accent)" stroke-width="2.5" vector-effect="non-scaling-stroke"/>
<path id="cursor" stroke="var(--muted)" stroke-dasharray="4 3"/>
<circle id="dot" r="5" fill="var(--accent)" stroke="var(--surface)" stroke-width="2"/></svg>
<input type="range" id="seek" aria-label="回放进度" min="0" value="0">
</div>
<div class="pane"><strong>场上动态</strong>　<small id="facts"></small><div><small id="balance"></small></div><div id="log"></div></div></div>
<div class="bar"><button id="play">▶ 播放</button><select id="speed" aria-label="播放速度">
<option value="1">1×</option><option value="5">5×</option><option value="20" selected>20×</option><option value="100">100×</option></select>
<button id="prev">上一节点</button><button id="next">下一节点</button>
<small>每帧为行情快照，成交在下一帧或终局展示。点击动态可定位。</small></div>
<script type="application/json" id="tape">__DATA__</script>
<script>
(()=>{
 const $=id=>document.getElementById(id), data=JSON.parse($('tape').textContent);
 const f=data.frames,n=f.length-1,end=f[n][0],sel=$('asset'),seek=$('seek');
 const fmt=(v,k=2)=>v==null?'—':v.toLocaleString('zh-CN',{maximumFractionDigits:k});
 const counts=f.map(([t,v,sec,c])=>c);
 const notes=data.notes.map(([t,s])=>[t,'草稿 · '+s, f.findIndex((v,i)=>i>0&&v[0]>=t)]);
 let frame=1;
 const executions=data.trades.map((a,j)=>{
    while(frame<n&&counts[frame]<=j) frame++;
    const verb=a.type==='open'?'开仓':a.forced?'强平':'平仓';
    const pnl=a.pnl==null?'':' · 盈亏 '+fmt(a.pnl);
    return [a.tick,verb+' '+a.pair+' '+(a.side==='LONG'?'多':'空')+' '+a.lots+' 手 @ '+fmt(a.fill,5)+pnl,frame];
 });
 const logs=[...notes,...executions,...data.events].sort((a,b)=>b[2]-a[2]||b[0]-a[0]);
 const keys=new Set(logs.map(a=>a[2]));
 const stops=f.flatMap((_,i)=>!i||i===n||keys.has(i)?[i]:[]);
 const X=i=>6+688*i/n;
 let timer,values,ys,index=0;
 for(const pair of Object.keys(data.prices))sel.add(new Option(pair,pair));
 seek.max=n;
 function chart(){
   const p=data.prices[sel.value];
   values=f.map(([t,v])=>p?p[p.length-1-end+t]:v);
   const list=values.filter(Number.isFinite),lo=Math.min(...list),hi=Math.max(...list);
   ys=values.map(v=>hi===lo?75:139-128*(v-lo)/(hi-lo));
   $('trend').setAttribute('d',ys.map((y,i)=>Number.isFinite(y)?((!i||!Number.isFinite(ys[i-1]))?'M':'L')+X(i)+' '+y:'').join(''));
   draw(index);
 }
 function draw(i){
   index=i;seek.value=i;
   const [tick,eq,sec]=f[i],x=X(i),y=ys[i];
   $('cursor').setAttribute('d','M'+x+' 0V150');
   $('dot').setAttribute('cx',x);$('dot').setAttribute('cy',Number.isFinite(y)?y:-50);
   $('figure').textContent=fmt(values[i],sel.value?6:2);
   $('clock').textContent=(i===0?'开局':i===n?'终局':'T'+tick)+' · '+Math.floor(sec/60)+':'+String(Math.floor(sec%60)).padStart(2,'0');
   const lots=data.trades.slice(0,counts[i]).reduce((total,a)=>total+(a.type==='open'?1:-1)*a.lots,0);
   $('facts').textContent=counts[i]+' 笔成交 · 持仓 '+fmt(lots)+' 手';
   $('balance').textContent='权益 '+fmt(eq)+'　净盈亏 '+fmt(eq-f[0][1]);
   const log=$('log');log.replaceChildren();
   if(!i) log.textContent='从开局播放，或点击图表跳到任意一刻。';
   else for(const [t,s,k] of logs.filter(a=>a[2]<=i).slice(0,25)){
     const b=document.createElement('button');b.textContent='T'+t+'  '+s;
     b.onclick=()=>jump(k);log.append(b);
   }
   log.scrollTop=0;
 }
 function pause(){clearTimeout(timer);timer=null;$('play').textContent=index===n?'↺ 重播':'▶ 播放'}
 function jump(i){draw(i);pause()}
 function advance(){
   if(index>=n)return pause();
   const delay=(f[index+1][2]-f[index][2])*1000/Number($('speed').value);
   timer=setTimeout(()=>{draw(index+1);advance()},Math.max(30,delay));
 }
 $('play').onclick=()=>{if(timer)return pause();if(index===n)draw(0);$('play').textContent='Ⅱ 暂停';advance()};
 $('speed').onchange=()=>{if(timer){clearTimeout(timer);advance()}};
 sel.onchange=chart;seek.oninput=()=>jump(+seek.value);
 $('plot').onclick=e=>{const r=$('plot').getBoundingClientRect();jump(Math.round(n*Math.min(1,Math.max(0,((e.clientX-r.left)*700/r.width-6)/688))))};
 $('next').onclick=()=>jump(stops.find(i=>i>index)??n);
 $('prev').onclick=()=>jump(stops.slice().reverse().find(i=>i<index)??0);
 for(const [k,fn] of [['high',Math.max],['low',Math.min]])$(k).onclick=()=>{
   sel.value='';chart();jump(values.indexOf(fn(...values)));
 };
 $('replay').hidden=false;chart();
})();
</script></section>"""
