/* Approved dated NFL pick card (owner 12/13): 4-leg anytime TD parlay, Kalshi +822, not placed.
   Mounted on the NFL tab and the Home board; live leg tracking via the adapter's ESPN feeds. */
(function(){'use strict';
var DATA={
  "date": "2026-12-13",
  "cards": [
    {
      "sport": "NFL",
      "type": "4-leg parlay",
      "title": "ANYTIME TD",
      "date": "Sun Dec 13",
      "source": "Not placed · RixPicks",
      "oddsLabel": "From kalshi",
      "total": "+822",
      "selectionOnly": true,
      "resolveFinal": true,
      "legs": [
        {
          "player": "Jonathan Taylor",
          "market": "Anytime TD · IND @ PHI",
          "matchup": "IND @ PHI",
          "line": 1,
          "lineText": "1+",
          "odds": "-122",
          "timeLabel": "10:00 AM PT",
          "x": {
            "event": "401873114",
            "league": "nfl",
            "commence": "2026-12-13T18:00Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873114",
            "away": "IND",
            "home": "PHI",
            "athlete": "4242335",
            "team": "IND",
            "anytime": true
          }
        },
        {
          "player": "Amon-Ra St. Brown",
          "market": "Anytime TD · TEN @ DET",
          "matchup": "TEN @ DET",
          "line": 1,
          "lineText": "1+",
          "odds": "-138",
          "timeLabel": "10:00 AM PT",
          "x": {
            "event": "401873117",
            "league": "nfl",
            "commence": "2026-12-13T18:00Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873117",
            "away": "TEN",
            "home": "DET",
            "athlete": "4374302",
            "team": "DET",
            "anytime": true
          }
        },
        {
          "player": "Christian McCaffrey",
          "market": "Anytime TD · LAR @ SF",
          "matchup": "LAR @ SF",
          "line": 1,
          "lineText": "1+",
          "odds": "-186",
          "timeLabel": "1:25 PM PT",
          "x": {
            "event": "401873120",
            "league": "nfl",
            "commence": "2026-12-13T21:25Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873120",
            "away": "LAR",
            "home": "SF",
            "athlete": "3117251",
            "team": "SF",
            "anytime": true
          }
        },
        {
          "player": "Jaxon Smith-Njigba",
          "market": "Anytime TD · NYG @ SEA",
          "matchup": "NYG @ SEA",
          "line": 1,
          "lineText": "1+",
          "odds": "-104",
          "timeLabel": "1:25 PM PT",
          "x": {
            "event": "401873121",
            "league": "nfl",
            "commence": "2026-12-13T21:25Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873121",
            "away": "NYG",
            "home": "SEA",
            "athlete": "4430878",
            "team": "SEA",
            "anytime": true
          }
        }
      ],
      "sources": [
        {
          "label": "Kalshi NFL touchdowns builder",
          "url": "https://kalshi.com/combos/football/nfl/touchdowns"
        },
        {
          "label": "IND @ PHI ESPN",
          "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873114"
        },
        {
          "label": "TEN @ DET ESPN",
          "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873117"
        },
        {
          "label": "LAR @ SF ESPN",
          "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873120"
        },
        {
          "label": "NYG @ SEA ESPN",
          "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873121"
        }
      ],
      "details": "Kalshi combo quote, 9:35 AM PT snapshot, combined +822. All four are protected full-game 1+ TD markets.\nJonathan Taylor · 1+ TD · IND @ PHI · -122\nAmon-Ra St. Brown · 1+ TD · TEN @ DET · -138\nChristian McCaffrey · 1+ TD · LAR @ SF · -186\nJaxon Smith-Njigba · 1+ TD · NYG @ SEA · -104"
    }
  ]
};
function day(){var p={};new Intl.DateTimeFormat('en-CA',{timeZone:'America/Los_Angeles',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).forEach(function(x){p[x.type]=x.value;});return p.year+'-'+p.month+'-'+p.day;}
function start(){if(day()!==DATA.date||document.getElementById('rixDec13Nfl'))return;
if(!window.RPApp){window.addEventListener('rp-slip-ready',start,{once:true});return;}
var panel=document.getElementById('st-nfl');if(!panel)return;
panel.setAttribute('data-home-league','1');/* show on Home while today's cards are live */
if(!document.getElementById('rixDec13NflCss')){var cs=document.createElement('style');cs.id='rixDec13NflCss';cs.textContent='body.tab-home #st-nfl[data-home-league="1"]::before{content:"NFL"}';document.head.appendChild(cs);}
var box=document.createElement('section');box.id='rixDec13Nfl';box.className='nx-section rx-shot';box.dataset.filter='live';
box.innerHTML='<h2 class="sect">PICKS FROM RIX</h2>';
var grid=document.createElement('div');grid.className='rp-slip-grid';box.appendChild(grid);
panel.prepend(box);
var empty=panel.querySelector('.rp-empty');if(empty)empty.style.display='none';
window.RPApp.register(grid,DATA.cards);
/* Home board (home-board.js): this sport's cards go on the shared Home board */
(window.RPHomeCards=window.RPHomeCards||[]).push({key:'nfl',label:'NFL',panel:'st-nfl',cards:DATA.cards});window.dispatchEvent(new Event('rp-home-cards'));
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
