/* Home board (owner 12/10, layout B): on Home, every dated sport module's cards go on ONE board.
   - One featured card, open: the next card to start (ties go to sport order below).
   - Everything else closed, three across, grouped under small sport labels.
   - Sport chips (All / per sport, with counts) filter the board; hidden when only one sport.
   Sport tabs are untouched: each module still mounts its own cards in its panel (#st-nba, ...).
   A dated module joins by pushing {key,label,panel,cards} to window.RPHomeCards and firing
   'rp-home-cards' (see nba-dec10.js / nhl-dec10.js). Panels that went on the board get
   data-on-board="1" and are hidden on Home only (rp-slip.css). */
(function(){'use strict';
var ORDER=['nfl','ncaaf','nba','ncaab','nhl','mlb','wnba','soccer','tennis','ufcboxing'];
var timer=null;
function rank(k){var i=ORDER.indexOf(k);return i<0?99:i;}
function startOf(c){var best=null;(c.legs||[]).forEach(function(l){var t=Date.parse(((l||{}).x||{}).commence||'');if(isFinite(t)&&(best===null||t<best))best=t;});return best;}
function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
function build(){
  timer=null;
  var home=document.getElementById('home');if(!home||!window.RPApp)return;
  var seen={},sports=[];
  (window.RPHomeCards||[]).forEach(function(s){if(!s||!s.key||seen[s.key]||!(s.cards||[]).length)return;seen[s.key]=1;sports.push(s);});
  if(!sports.length)return;
  sports.sort(function(a,b){return rank(a.key)-rank(b.key);});
  /* featured: earliest start still ahead; if all started, earliest overall */
  var now=Date.now(),all=[];
  sports.forEach(function(s,si){s.cards.forEach(function(c,ci){all.push({s:s,c:c,t:startOf(c),o:si*1000+ci});});});
  function pick(list){return list.slice().sort(function(a,b){var ta=a.t===null?Infinity:a.t,tb=b.t===null?Infinity:b.t;return ta-tb||a.o-b.o;})[0];}
  var feat=pick(all.filter(function(e){return e.t!==null&&e.t>now;}))||pick(all);
  var old=document.getElementById('rpHomeBoard');if(old)old.parentNode.removeChild(old);
  var board=el('section','nx-section rx-shot');board.id='rpHomeBoard';board.dataset.filter='all';
  var head=el('div','rpb-head');head.appendChild(el('h2','sect',"Today's picks"));
  var chips=el('div','rpb-chips');chips.setAttribute('role','group');chips.setAttribute('aria-label','Filter by sport');
  function chip(key,label,n){var b=el('button','rpb-chip');b.type='button';b.dataset.key=key;b.appendChild(document.createTextNode(label+' '));b.appendChild(el('span','rpb-n',String(n)));b.setAttribute('aria-pressed',key==='all'?'true':'false');chips.appendChild(b);}
  chip('all','All',all.length);sports.forEach(function(s){chip(s.key,s.label,s.cards.length);});
  if(sports.length>1)head.appendChild(chips);
  board.appendChild(head);
  var fg=el('div','rp-slip-grid rpb-feat');fg.dataset.sport=feat.s.key;board.appendChild(fg);
  var groups=[];
  sports.forEach(function(s){
    var rest=s.cards.filter(function(c){return c!==feat.c;});if(!rest.length)return;
    var g=el('div','rpb-group');g.dataset.sport=s.key;
    g.appendChild(el('div','rpb-lab',s.label));
    var grid=el('div','rp-slip-grid');g.appendChild(grid);board.appendChild(g);groups.push({grid:grid,cards:rest});
  });
  var st=document.getElementById('st-home');
  home.insertBefore(board,st&&st.parentNode===home?st.nextSibling:home.firstChild);
  /* featured mounts first so it is the first slip in <main> and starts open; group cards start closed */
  window.RPApp.register(fg,[feat.c]);
  groups.forEach(function(g){window.RPApp.register(g.grid,g.cards);});
  sports.forEach(function(s){var p=document.getElementById(s.panel);if(p)p.setAttribute('data-on-board','1');});
  /* Picks are up: drop the off-day panel ("No active ... cards", "While you wait") and the off-day headline. */
  document.body.classList.add('rp-board-live');
  liveHeadline();
  chips.addEventListener('click',function(e){
    var b=e.target.closest('.rpb-chip');if(!b)return;var k=b.dataset.key;board.dataset.filter=k;
    [].forEach.call(chips.children,function(c){c.setAttribute('aria-pressed',c===b?'true':'false');});
    [].forEach.call(board.querySelectorAll('[data-sport]'),function(n){n.hidden=!(k==='all'||n.dataset.sport===k);});
  });
}
function liveHeadline(){
  var h=document.getElementById('rp-today-h');if(!h)return;
  [].forEach.call(h.childNodes,function(n){if(n.nodeType===3&&/Picks Incoming/.test(n.textContent))n.textContent=n.textContent.replace('Picks Incoming',"Today's Rix Picks");});
}
function soon(){if(!timer)timer=setTimeout(build,120);}
window.addEventListener('rp-home-cards',soon);
window.addEventListener('rp-slip-ready',soon);
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',soon);else soon();
})();
