const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const raw=fs.readFileSync('nba-dec10.js','utf8');
const s=JSON.parse(raw.match(/var DATA=(\{[\s\S]*\});\nfunction day/)[1]);
let n=0;function test(name,f){f();console.log('PASS '+name);n++;}
test('no dollar amounts anywhere in the dated module',()=>assert(!raw.includes('$')));
test('date gate targets today',()=>assert.equal(s.date,'2026-12-10'));
test('four approved cards in order: ML, Knicks, Sixers, Blazers',()=>{assert.equal(s.cards.length,4);assert.deepEqual(s.cards.map(c=>c.title),['MONEYLINE','NY @ CHA','DET @ PHI','POR @ DAL']);});
test('combo totals are the real Kalshi builder quotes, never derived',()=>{assert.deepEqual(s.cards.map(c=>c.total),['+5395','+79','+112','+83']);s.cards.forEach(c=>assert.equal(c.totalLabel,undefined));});
test('ML card has ten legs, each a priced moneyline with an ESPN event',()=>{const c=s.cards[0];assert.equal(c.type,'10-leg parlay');assert.equal(c.legs.length,10);c.legs.forEach(l=>{assert.equal(l.lineText,'ML');assert(l.x.ml&&l.x.mlAbbr&&l.x.event&&l.x.espnUrl.includes(l.x.event));assert(/^[+-]\d+$/.test(l.odds));});});
test('every SGP has 4-6 legs, all priced props with participation-gated tracking',()=>{s.cards.slice(1).forEach(c=>{assert(c.type.endsWith('SGP'));assert(c.legs.length>=4&&c.legs.length<=6);c.legs.forEach(l=>{assert(/^[+-]\d+$/.test(l.odds));assert.equal(l.x.requireBasketballParticipation,true);assert(l.x.athlete&&l.x.team);assert(l.lineText.endsWith('+'));});});});
test('unplaced picks carry selection-only wording and final resolution',()=>s.cards.forEach(c=>{assert.equal(c.source,'Not placed · RixPicks');assert.equal(c.selectionOnly,true);assert.equal(c.resolveFinal,true);assert.equal(c.oddsLabel,'From kalshi');}));
test('every card carries source links and provenance details',()=>s.cards.forEach(c=>{assert(c.sources.length>=2);assert(c.sources.some(x=>x.url.includes('kalshi.com')));assert(c.details.includes('Kalshi combo-builder quote'));}));
test('module mounts into the NBA tab with a fake RPApp',()=>{
  const reg=[];const panel={prepend(){},querySelector:()=>({style:{}})};const head={appendChild(){}};
  const document={readyState:'complete',getElementById:id=>id==='st-nba'?panel:null,createElement:()=>({setAttribute(){},appendChild(){},style:{},dataset:{}}),addEventListener(){},head};
  const window={RPApp:{register:(g,specs)=>reg.push(specs)},addEventListener(){}};
  const FixedDate=class extends Date { constructor(){super('2026-12-10T19:00:00Z');} };
  vm.runInNewContext(raw,{window,document,Date:FixedDate,Intl,Event:function(){},setInterval(){},setTimeout,clearTimeout,fetch:()=>Promise.reject()});
  assert.equal(reg.length,1);assert.equal(reg[0].length,4);});
console.log(n+' Dec 10 NBA card checks passed');
