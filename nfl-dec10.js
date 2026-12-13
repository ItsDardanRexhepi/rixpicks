/* Approved dated NFL pick cards (owner 12/10), rendered through the shared native renderer.
   Mounted on the NFL tab and the Home board; live leg tracking via the adapter's ESPN feeds. */
(function(){'use strict';
var DATA={
  "date": "2026-12-10",
  "cards": [
    {
      "sport": "NFL",
      "type": "3-leg SGP",
      "date": "Thu Dec 10",
      "source": "Not placed · RixPicks",
      "oddsLabel": "From kalshi",
      "selectionOnly": true,
      "resolveFinal": true,
      "sources": [
        {
          "label": "MIN @ NE ESPN",
          "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109"
        }
      ],
      "title": "MIN @ NE",
      "total": "+143",
      "legs": [
        {
          "player": "Minnesota Vikings",
          "market": "Moneyline · MIN @ NE",
          "matchup": "MIN @ NE",
          "line": 1,
          "lineText": "ML",
          "odds": "-213",
          "timeLabel": "5:15 PM PT",
          "x": {
            "event": "401873109",
            "league": "nfl",
            "commence": "2026-12-11T01:15Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109",
            "away": "MIN",
            "home": "NE",
            "ml": "Minnesota Vikings",
            "mlAbbr": "MIN"
          }
        },
        {
          "player": "Justin Jefferson",
          "market": "Receptions · MIN @ NE",
          "matchup": "MIN @ NE",
          "line": 6,
          "lineText": "6+",
          "odds": "-270",
          "timeLabel": "5:15 PM PT",
          "x": {
            "event": "401873109",
            "league": "nfl",
            "commence": "2026-12-11T01:15Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109",
            "away": "MIN",
            "home": "NE",
            "athlete": "4262921",
            "team": "MIN",
            "keys": [
              "receptions"
            ]
          }
        },
        {
          "player": "Rhamondre Stevenson",
          "market": "Rushing yards · MIN @ NE",
          "matchup": "MIN @ NE",
          "line": 30,
          "lineText": "30+",
          "odds": "-525",
          "timeLabel": "5:15 PM PT",
          "x": {
            "event": "401873109",
            "league": "nfl",
            "commence": "2026-12-11T01:15Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109",
            "away": "MIN",
            "home": "NE",
            "athlete": "4569173",
            "team": "NE",
            "keys": [
              "rushingYards"
            ]
          }
        }
      ],
      "details": "Kalshi quote, combined +143.\nMinnesota Vikings · Moneyline · -213\nJustin Jefferson · 6+ receptions · -270\nRhamondre Stevenson · 30+ rushing yards · -525"
    },
    {
      "sport": "NFL",
      "type": "3-leg SGP",
      "date": "Thu Dec 10",
      "source": "Not placed · RixPicks",
      "oddsLabel": "From kalshi",
      "selectionOnly": true,
      "resolveFinal": true,
      "sources": [
        {
          "label": "MIN @ NE ESPN",
          "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109"
        }
      ],
      "title": "MIN @ NE · PROPS",
      "total": "+70",
      "legs": [
        {
          "player": "Kirk Cousins",
          "market": "Passing yards · MIN @ NE",
          "matchup": "MIN @ NE",
          "line": 175,
          "lineText": "175+",
          "odds": "-669",
          "timeLabel": "5:15 PM PT",
          "x": {
            "event": "401873109",
            "league": "nfl",
            "commence": "2026-12-11T01:15Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109",
            "away": "MIN",
            "home": "NE",
            "athlete": "14880",
            "team": "MIN",
            "keys": [
              "passingYards"
            ]
          }
        },
        {
          "player": "T.J. Hockenson",
          "market": "Receptions · MIN @ NE",
          "matchup": "MIN @ NE",
          "line": 3,
          "lineText": "3+",
          "odds": "-376",
          "timeLabel": "5:15 PM PT",
          "x": {
            "event": "401873109",
            "league": "nfl",
            "commence": "2026-12-11T01:15Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109",
            "away": "MIN",
            "home": "NE",
            "athlete": "4036133",
            "team": "MIN",
            "keys": [
              "receptions"
            ]
          }
        },
        {
          "player": "Rhamondre Stevenson",
          "market": "Receptions · MIN @ NE",
          "matchup": "MIN @ NE",
          "line": 2,
          "lineText": "2+",
          "odds": "-426",
          "timeLabel": "5:15 PM PT",
          "x": {
            "event": "401873109",
            "league": "nfl",
            "commence": "2026-12-11T01:15Z",
            "espnUrl": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873109",
            "away": "MIN",
            "home": "NE",
            "athlete": "4569173",
            "team": "NE",
            "keys": [
              "receptions"
            ]
          }
        }
      ],
      "details": "Props-only. Kalshi quote, combined +70.\nKirk Cousins · 175+ passing yards · -669\nT.J. Hockenson · 3+ receptions · -376\nRhamondre Stevenson · 2+ receptions · -426"
    }
  ]
};
function day(){var p={};new Intl.DateTimeFormat('en-CA',{timeZone:'America/Los_Angeles',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).forEach(function(x){p[x.type]=x.value;});return p.year+'-'+p.month+'-'+p.day;}
function start(){if(day()!==DATA.date||document.getElementById('rixDec10Nfl'))return;
if(!window.RPApp){window.addEventListener('rp-slip-ready',start,{once:true});return;}
var panel=document.getElementById('st-nfl');if(!panel)return;
panel.setAttribute('data-home-league','1');/* show on Home while today's cards are live */
if(!document.getElementById('rixDec10NflCss')){var cs=document.createElement('style');cs.id='rixDec10NflCss';cs.textContent='body.tab-home #st-nfl[data-home-league="1"]::before{content:"NFL"}';document.head.appendChild(cs);}
var box=document.createElement('section');box.id='rixDec10Nfl';box.className='nx-section rx-shot';box.dataset.filter='live';
box.innerHTML='<h2 class="sect">PICKS FROM RIX</h2>';
var grid=document.createElement('div');grid.className='rp-slip-grid';box.appendChild(grid);
panel.prepend(box);
var empty=panel.querySelector('.rp-empty');if(empty)empty.style.display='none';
window.RPApp.register(grid,DATA.cards);
/* Home board (home-board.js): this sport's cards go on the shared Home board */
(window.RPHomeCards=window.RPHomeCards||[]).push({key:'nfl',label:'NFL',panel:'st-nfl',cards:DATA.cards});if(typeof window.dispatchEvent==='function')window.dispatchEvent(new Event('rp-home-cards'));
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
