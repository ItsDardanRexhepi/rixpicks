// rixpicks-ws-shadow: Durable Object port of scripts/futures_ws_listener.py (shadow: writes R2 shadow/ws/ only).
const CFG_URL = 'https://raw.githubusercontent.com/ItsDardanRexhepi/rixpicks/main/config_leagues.json';
const STALE_S = 60, FLUSH_S = 15, MOVE_IMMEDIATE_C = 1.0;
const nowIso = () => new Date().toISOString().replace(/\.\d+Z$/, '+00:00');
function b64(buf){let s='';for(const c of new Uint8Array(buf))s+=String.fromCharCode(c);return btoa(s)}
async function kalshiHeaders(env, method, path){
  if(!this_key){const pem=env.KPRIV.replace(/-----[^-]+-----/g,'').replace(/\s+/g,'');
    this_key=await crypto.subtle.importKey('pkcs8',Uint8Array.from(atob(pem),c=>c.charCodeAt(0)),{name:'RSA-PSS',hash:'SHA-256'},false,['sign']);}
  const ts=Date.now().toString();
  const sig=b64(await crypto.subtle.sign({name:'RSA-PSS',saltLength:32},this_key,new TextEncoder().encode(ts+method+path)));
  return {'KALSHI-ACCESS-KEY':env.KID,'KALSHI-ACCESS-TIMESTAMP':ts,'KALSHI-ACCESS-SIGNATURE':sig,'User-Agent':'rix/1.0'};
}
let this_key=null;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));

export class FuturesWS {
  constructor(state, env){
    this.state=state; this.env=env; this.running=false;
    this.board={}; this.dirty={}; this.connected={poly:false,kalshi:false};
    this.lastMsg={poly:0,kalshi:0}; this.reconnects={poly:0,kalshi:0};
    this.sockets={poly:null,kalshi:null}; this.rows=0; this.putFail=0; this.errs=[]; this.started=0;
    this.lg=null; this.lastFlush=0; this.lastHeart=0; this.lastClean=0;
  }
  err(m){this.errs.push(nowIso()+' '+m);if(this.errs.length>12)this.errs.shift();console.log(m)}
  async fetch(req){
    const u=new URL(req.url);
    if(u.pathname==='/status'){return Response.json(this.heart())}
    await this.start();
    return Response.json({ok:true,...this.heart()});
  }
  heart(){const n=Date.now()/1000;return {ts:nowIso(),running:this.running,uptime_s:this.started?Math.round(n-this.started):0,connected:this.connected,reconnects:this.reconnects,
    last_msg_age_s:Object.fromEntries(Object.entries(this.lastMsg).map(([k,v])=>[k,v?Math.round((n-v)*10)/10:null])),keys_tracked:Object.keys(this.board).length,rows_written:this.rows,put_fail:this.putFail,recent_errors:this.errs}}
  async start(){
    if(this.running){await this.state.storage.setAlarm(Date.now()+5000);return}
    this.running=true; this.started=Date.now()/1000;
    await this.state.storage.setAlarm(Date.now()+5000);
    this.state.waitUntil?.(Promise.resolve());
    this.polyLeg(); this.kalshiLeg();
  }
  async loadLeagues(){
    const r=await fetch(CFG_URL); const cfg=await r.json(); const out={};
    for(const [lg,ent] of Object.entries(cfg.leagues||{})){const f=ent.futures||{};out[lg]={poly_slug:f.poly_slug,kalshi:f.kalshi||[]}}
    this.lg=out; return out;
  }
  update(league,key,cents){
    if(cents==null||!isFinite(cents)||cents<=0||cents>=100)return;
    const old=this.board[key]; if(old===cents)return;
    this.board[key]=cents; (this.dirty[league]=this.dirty[league]||{})[key]=cents;
    if(old!=null&&Math.abs(cents-old)>=MOVE_IMMEDIATE_C)this.flush();
  }
  async flush(){
    const lgs=Object.keys(this.dirty); if(!lgs.length)return;
    const lines=lgs.map(lg=>JSON.stringify({ts:nowIso(),league:lg,board:this.dirty[lg]})); this.rows+=lgs.length; this.dirty={};
    const key='shadow/ws/ticks/'+Date.now()+'.jsonl';
    for(let i=0;i<3;i++){try{await this.env.FEEDS.put(key,lines.join('\n')+'\n');return}catch(e){this.putFail++;await sleep(300)}}
  }
  async alarm(){
    const n=Date.now()/1000;
    try{
      for(const leg of ['poly','kalshi']){
        if(this.connected[leg]&&this.lastMsg[leg]&&n-this.lastMsg[leg]>STALE_S){this.err(leg+' stale, closing');try{this.sockets[leg]?.close()}catch{} this.connected[leg]=false;this.lastMsg[leg]=n}
      }
      if(n-this.lastFlush>=FLUSH_S){this.lastFlush=n;await this.flush()}
      if(n-this.lastHeart>=30){this.lastHeart=n;try{await this.env.FEEDS.put('shadow/ws/heartbeat.json',JSON.stringify(this.heart()))}catch(e){this.putFail++}}
      if(n-this.lastClean>=3600){this.lastClean=n;await this.clean()}
    }catch(e){this.err('alarm '+String(e).slice(0,100))}
    await this.state.storage.setAlarm(Date.now()+5000);
  }
  async clean(){
    const cutoff=Date.now()-36*3600*1000; let cursor;
    for(let p=0;p<5;p++){const l=await this.env.FEEDS.list({prefix:'shadow/ws/ticks/',cursor,limit:500});
      const del=l.objects.filter(o=>Number(o.key.split('/').pop().replace('.jsonl',''))<cutoff).map(o=>o.key);
      if(del.length)await this.env.FEEDS.delete(del); if(!l.truncated)break; cursor=l.cursor}
  }
  async wsConnect(url,headers){
    const r=await fetch(url,{headers:{Upgrade:'websocket',...headers}});
    if(!r.webSocket)throw new Error('no ws status '+r.status);
    r.webSocket.accept(); return r.webSocket;
  }
  async polyDiscover(){
    const amap={};
    for(const [lg,f] of Object.entries(this.lg)){
      if(!f.poly_slug)continue;
      try{
        const ev=await (await fetch('https://gamma-api.polymarket.com/events?slug='+f.poly_slug,{headers:{'User-Agent':'rix/1.0'}})).json();
        const e=(ev||[])[0]; if(!e)continue;
        if(e.endDate&&e.endDate<nowIso())continue;
        for(const m of e.markets||[]){
          let ids=m.clobTokenIds; if(typeof ids==='string')ids=JSON.parse(ids);
          let prs=m.outcomePrices; if(typeof prs==='string')prs=JSON.parse(prs||'[]');
          if(prs&&prs.length&&prs.every(p=>[0,1].includes(Number(p))))continue;
          if(!m.question||!ids||!ids.length)continue;
          amap[ids[0]]=[lg,m.question];
        }
      }catch(e){this.err('poly discover '+lg+' '+String(e).slice(0,80))}
    }
    return amap;
  }
  async polyLeg(){
    let backoff=1;
    while(true){
      try{
        await this.loadLeagues().catch(()=>{}); if(!this.lg)throw new Error('no cfg');
        const amap=await this.polyDiscover();
        if(!Object.keys(amap).length){this.err('poly no assets');await sleep(60000);continue}
        const ws=await this.wsConnect('https://ws-subscriptions-clob.polymarket.com/ws/market',{});
        this.sockets.poly=ws; this.connected.poly=true; this.lastMsg.poly=Date.now()/1000; this.reconnects.poly++; backoff=1;
        const ping=setInterval(()=>{try{ws.send('PING')}catch{}},20000);
        ws.send(JSON.stringify({type:'market',assets_ids:Object.keys(amap)}));
        await new Promise(res=>{
          ws.addEventListener('message',e=>{
            this.lastMsg.poly=Date.now()/1000; const raw=String(e.data); if(!raw||raw==='PONG'||raw==='PING')return;
            let msg; try{msg=JSON.parse(raw)}catch{return}
            for(const ev of Array.isArray(msg)?msg:[msg]){
              if(!ev||typeof ev!=='object')continue;
              if(ev.event_type==='book'){
                const a=amap[ev.asset_id]; if(!a)continue;
                const bids=(ev.bids||[]).filter(b=>b.price).map(b=>+b.price), asks=(ev.asks||[]).filter(x=>x.price).map(x=>+x.price);
                const v=asks.length?Math.min(...asks):(bids.length?Math.max(...bids):null);
                if(v!=null)this.update(a[0],'P:'+a[1],Math.round(v*1000)/10);
              }else if(ev.event_type==='price_change'){
                for(const c of ev.changes||[]){const a=amap[c.asset_id]; if(!a||c.side!=='SELL')continue; this.update(a[0],'P:'+a[1],Math.round(parseFloat(c.price)*1000)/10)}
              }
            }});
          ws.addEventListener('close',()=>res()); ws.addEventListener('error',()=>res());
        });
        clearInterval(ping);
      }catch(e){this.err('poly leg '+String(e).slice(0,100))}
      this.connected.poly=false; await sleep((backoff+Math.random())*1000); backoff=Math.min(60,backoff*2);
    }
  }
  async kalshiDiscover(){
    const tmap={};
    for(const [lg,f] of Object.entries(this.lg)){
      for(const series of f.kalshi||[]){
        let cursor=null;
        for(let i=0;i<4;i++){
          const path='/trade-api/v2/markets';
          let url='https://api.elections.kalshi.com'+path+'?series_ticker='+series+'&status=open&limit=200'+(cursor?'&cursor='+cursor:'');
          try{
            const r=await fetch(url,{headers:await kalshiHeaders(this.env,'GET',path)});
            if(!r.ok){this.err('kalshi discover '+series+' '+r.status);break}
            const d=await r.json(); for(const m of d.markets||[])tmap[m.ticker]=lg; cursor=d.cursor; if(!cursor)break;
          }catch(e){this.err('kalshi discover '+String(e).slice(0,80));break}
          await sleep(250);
        }
        await sleep(250);
      }
    }
    return tmap;
  }
  async kalshiLeg(){
    let backoff=1;
    while(true){
      try{
        await sleep(2000); if(!this.lg)await this.loadLeagues();
        const tmap=await this.kalshiDiscover();
        if(!Object.keys(tmap).length){this.err('kalshi no markets');await sleep(60000);continue}
        const ws=await this.wsConnect('https://api.elections.kalshi.com/trade-api/ws/v2',await kalshiHeaders(this.env,'GET','/trade-api/ws/v2'));
        this.sockets.kalshi=ws; this.connected.kalshi=true; this.lastMsg.kalshi=Date.now()/1000; this.reconnects.kalshi++; backoff=1;
        ws.send(JSON.stringify({id:1,cmd:'subscribe',params:{channels:['ticker'],market_tickers:Object.keys(tmap)}}));
        await new Promise(res=>{
          ws.addEventListener('message',e=>{
            this.lastMsg.kalshi=Date.now()/1000; let msg; try{msg=JSON.parse(String(e.data))}catch{return}
            if(msg.type!=='ticker')return; const m=msg.msg||{}; const tk=m.market_ticker; if(!(tk in tmap))return;
            const ask=m.yes_ask_dollars; const cents=(ask!=null&&ask!=='')?Math.round(parseFloat(ask)*1000)/10:((m.yes_ask!=null&&m.yes_ask!=='')?parseFloat(m.yes_ask):null);
            if(cents!=null)this.update(tmap[tk],'K:'+tk,cents);
          });
          ws.addEventListener('close',()=>res()); ws.addEventListener('error',()=>res());
        });
      }catch(e){this.err('kalshi leg '+String(e).slice(0,100))}
      this.connected.kalshi=false; await sleep((backoff+Math.random())*1000); backoff=Math.min(60,backoff*2);
    }
  }
}

const REPO='ItsDardanRexhepi/rixpicks';
async function ghj(env,method,path,body){
  const r=await fetch('https://api.github.com/repos/'+REPO+'/'+path,{method,headers:{Authorization:'Bearer '+env.GH_TOKEN,Accept:'application/vnd.github+json','User-Agent':'rixpicks-ws','Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
  let j=null;try{j=await r.json()}catch{}
  return {s:r.status,j};
}
async function readShard(env,path,ref){
  const raw=await fetch('https://api.github.com/repos/'+REPO+'/contents/'+path+'?ref='+ref,{headers:{Authorization:'Bearer '+env.GH_TOKEN,Accept:'application/vnd.github.raw','User-Agent':'rixpicks-ws'}});
  if(raw.status===404)return '';
  if(raw.status!==200)throw new Error('read '+raw.status);
  return await raw.text();
}
async function batchCommit(env,st){
  const rep={ts:nowIso(),ok:false,started:true};
  try{await env.FEEDS.put('shadow/ws/commit_report.json',JSON.stringify(rep))}catch{}
  try{
    for(let attempt=0;attempt<7;attempt++){
      const ref=await ghj(env,'GET','git/ref/heads/main'); if(ref.s!==200){rep.err='ref '+ref.s;break}
      const head=ref.j.object.sha;
      const days=[nowIso().slice(0,10)]; const yd=new Date(Date.now()-86400000).toISOString().slice(0,10); days.unshift(yd);
      const old={}; let since='9';
      for(const d of days){old[d]=await readShard(env,'data/futures_ws_ticks/'+d+'.jsonl',head)}
      // oldest candidate: last ts already in the newest shard that has rows, else start of the earliest day
      let lastTs='';for(const d of days){const t=old[d].trimEnd().split('\n').pop();if(t){try{const x=JSON.parse(t).ts;if(x>lastTs)lastTs=x}catch{}}}
      const startMs=lastTs?Date.parse(lastTs)-120000:Date.now()-3600000;
      const l=await env.FEEDS.list({prefix:'shadow/ws/ticks/',startAfter:'shadow/ws/ticks/'+String(Math.floor(startMs)-1),limit:1000}); const rows=[];
      const objs=l.objects.filter(o=>+o.key.split('/').pop().replace('.jsonl','')>=startMs).slice(0,400);rep.files=objs.length;for(let i=0;i<objs.length;i+=25){const txts=await Promise.all(objs.slice(i,i+25).map(async o=>{try{return await (await env.FEEDS.get(o.key)).text()}catch{return ''}}));for(const txt of txts)for(const ln of txt.split('\n')){if(!ln)continue;try{const r=JSON.parse(ln);if(!lastTs||r.ts>lastTs)rows.push(r)}catch{}}}
      rep.rows=rows.length; rep.last_ts=lastTs;
      if(!rows.length){rep.ok=true;rep.note='no new rows';break}
      rows.sort((a,b)=>a.ts<b.ts?-1:a.ts>b.ts?1:0);
      const byDay={};for(const r of rows){(byDay[r.ts.slice(0,10)]=byDay[r.ts.slice(0,10)]||[]).push(JSON.stringify(r))}
      const hb=await st.fetch(new Request('https://do/status')); const h=await hb.json();
      const heart={ts:h.ts,connected:h.connected,reconnects:h.reconnects,last_msg_age_s:h.last_msg_age_s,keys_tracked:h.keys_tracked,rows_written:h.rows_written};
      const tree=[];
      for(const [d,ls] of Object.entries(byDay)){
        const prev=old[d]===undefined?await readShard(env,'data/futures_ws_ticks/'+d+'.jsonl',head):old[d];
        const body=(prev&&!prev.endsWith('\n')?prev+'\n':prev)+ls.join('\n')+'\n';
        const b=await ghj(env,'POST','git/blobs',{content:body,encoding:'utf-8'}); if(b.s!==201){rep.err='blob '+b.s;throw new Error('x')}
        tree.push({path:'data/futures_ws_ticks/'+d+'.jsonl',mode:'100644',type:'blob',sha:b.j.sha});
      }
      const b2=await ghj(env,'POST','git/blobs',{content:JSON.stringify(heart,null,1),encoding:'utf-8'}); if(b2.s!==201){rep.err='blob2 '+b2.s;break}
      tree.push({path:'data/futures_ws_heartbeat.json',mode:'100644',type:'blob',sha:b2.j.sha});
      const hc=await ghj(env,'GET','git/commits/'+head);
      const tr=await ghj(env,'POST','git/trees',{base_tree:hc.j.tree.sha,tree}); if(tr.s!==201){rep.err='tree '+tr.s;break}
      const cm=await ghj(env,'POST','git/commits',{message:'ws ticks batch '+rows.length+' rows [cf-ws]',tree:tr.j.sha,parents:[head]}); if(cm.s!==201){rep.err='commit '+cm.s;break}
      const up=await ghj(env,'PATCH','git/refs/heads/main',{sha:cm.j.sha,force:false});
      if(up.s===200){rep.ok=true;rep.commit=cm.j.sha.slice(0,8);break}
      rep.err='push '+up.s; rep.tries=attempt+1; await sleep(400);
    }
  }catch(e){rep.err=(rep.err||'')+' exc '+String(e).slice(0,120)}
  try{await env.FEEDS.put('shadow/ws/commit_report.json',JSON.stringify(rep))}catch{}
  return rep;
}
export default {
  async fetch(req,env){
    const pu=new URL(req.url);
    if(pu.pathname==='/r2'){const k=pu.searchParams.get('key')||'';if(!(k.startsWith('shadow/')||k.startsWith('jobs/'))||k.includes('..'))return new Response('no',{status:403});const o=await env.FEEDS.get(k);return o?new Response(o.body):new Response('404',{status:404})}
    if(pu.pathname==='/ticks'){const since=+pu.searchParams.get('since')||0;const l=await env.FEEDS.list({prefix:'shadow/ws/ticks/',limit:1000});let out='';
      for(const o of l.objects){const t=+o.key.split('/').pop().replace('.jsonl','');if(t>=since){out+=await (await env.FEEDS.get(o.key)).text()}}
      return new Response(out,{headers:{'content-type':'text/plain'}})}
const id=env.WS.idFromName('main');const st=env.WS.get(id);const u=new URL(req.url);
    return st.fetch(new Request('https://do/'+(u.pathname==='/status'?'status':'start')))},
  async scheduled(ev,env,ctx){const st=env.WS.get(env.WS.idFromName('main'));ctx.waitUntil(st.fetch(new Request('https://do/start')));if(env.WS_COMMIT==='on'&&new Date().getUTCMinutes()%10<5)ctx.waitUntil(batchCommit(env,st))}
};
