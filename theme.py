"""Visual theme: green-energy look (CSS and hero banner). No calculation logic here."""

CSS = """
<style>
.stApp {background: linear-gradient(180deg,#eef8f1 0%,#f4fbf6 220px,#f4fbf6 100%);}
[data-testid="stSidebar"] {background: linear-gradient(180deg,#d9f1e1 0%,#bfe6cb 100%);}
[data-testid="stHeader"] {background: transparent;}
.hero {border-radius:18px; overflow:hidden; margin:-0.5rem 0 1rem 0; min-height:340px;
  box-shadow:0 6px 20px rgba(20,80,50,.18); background:#0e5a3a; position:relative;}
.hero > svg {position:absolute; left:0; top:0; width:100%; height:100%;}
[data-testid="stHeaderActionElements"], .stMarkdown h1 a, .stMarkdown h2 a, .stMarkdown h3 a {display:none !important;}
.hero h1 svg, .hero .txt svg {display:none !important;}
.hero .txt {position:relative; padding:44px 48px; max-width:52%;}
.hero h1 {margin:0; padding:0; font-size:4.2rem; font-weight:800; letter-spacing:-1px; text-shadow:0 2px 6px rgba(0,0,0,.25); line-height:1.15; color:#fff;}
.hero p {margin:.6rem 0 0 0; font-size:1.4rem; line-height:1.4; color:#e4f7ea;}
.hero .chips span {display:inline-block; background:rgba(255,255,255,.18); border:1px solid rgba(255,255,255,.35);
  color:#fff; border-radius:999px; padding:7px 18px; margin:18px 10px 0 0; font-size:1rem; font-weight:600;}
@media (max-width:760px){.hero{min-height:0;} .hero > svg{opacity:.3;} .hero .txt{max-width:100%; padding:24px 20px;} .hero h1{font-size:2.6rem;} .hero p{font-size:1.05rem;} .hero .chips span{font-size:.8rem; padding:4px 12px; margin:10px 6px 0 0;}}
@keyframes spin {to {transform: rotate(360deg);}}
.blade {transform-origin: 0 0; animation: spin 7s linear infinite;}
.blade.b2 {animation-duration: 9s;} .blade.b3 {animation-duration: 6s;}
@keyframes drift {0%{transform:translateX(0)} 50%{transform:translateX(18px)} 100%{transform:translateX(0)}}
.cloud {animation: drift 12s ease-in-out infinite;}
[data-testid="stMetric"] {background:#ffffff; border:1px solid #cfe9d8; border-left:6px solid #1f9d55;
  border-radius:14px; padding:14px 16px; box-shadow:0 2px 8px rgba(20,80,50,.08);}
[data-testid="stMetricValue"] {color:#0e5a3a;}
.stepper {display:flex; align-items:center; background:#fff; border:1px solid #d3e8da; border-radius:16px; padding:14px 18px; margin:6px 0 12px 0; box-shadow:0 1px 4px rgba(20,80,50,.08);}
.stepper .stp {display:flex; flex-direction:column; align-items:center; gap:6px; min-width:90px;}
.stepper .dot {width:38px; height:38px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700;}
.stepper .lbl {font-size:.85rem; color:#0b4a2d;}
.stepper .bar {flex:1; height:4px; border-radius:2px; margin:0 4px 24px 4px;}
.devcard {display:flex; gap:18px; align-items:flex-start; background:#fff; border:1px solid #d3e8da; border-radius:16px; padding:18px 20px; box-shadow:0 1px 4px rgba(20,80,50,.08);}
.devcard img {width:96px; height:96px; border-radius:50%; object-fit:cover; border:3px solid #e6f6ec; flex:none;}
.devcard .k {font-size:.72rem; letter-spacing:.08em; color:#5e7a6a;} .devcard .n {font-size:1.3rem; font-weight:700; color:#0b4a2d; margin:2px 0 8px 0;}
.devcard .r {font-size:.95rem; line-height:1.7; color:#1c3a2a;}
.devcard a.li {display:inline-block; margin-top:10px; background:#1f9d55; color:#fff !important; padding:7px 16px; border-radius:8px; text-decoration:none; font-weight:600; font-size:.9rem;}
.flow {background:#fff; border:1px solid #d3e8da; border-radius:16px; padding:16px 18px; margin:0 0 14px 0; box-shadow:0 1px 4px rgba(20,80,50,.08);}
.flow .fh {font-weight:700; color:#0b4a2d; margin-bottom:10px;}
.flow .fr {display:flex; align-items:stretch; gap:6px; flex-wrap:wrap;}
.flow .fb {flex:1; min-width:110px; background:#e6f6ec; border-radius:12px; padding:10px 8px; text-align:center; display:flex; flex-direction:column; gap:2px; animation:pop .6s ease both;}
.flow .fb:nth-child(3) {animation-delay:.15s;} .flow .fb:nth-child(5) {animation-delay:.3s;} .flow .fb:nth-child(7) {animation-delay:.45s;} .flow .fb:nth-child(9) {animation-delay:.6s;}
.flow .fb b {color:#0b4a2d; font-size:.95rem;} .flow .fb span {color:#4a6b58; font-size:.78rem;}
.flow .fin {background:#1f9d55;} .flow .fin b, .flow .fin span {color:#fff;}
.flow .fo {align-self:center; font-size:1.4rem; font-weight:700; color:#1f9d55;}
.flow .ff {margin-top:10px; font-size:.85rem; color:#3d6b52; text-align:center;}
@keyframes pop {from {opacity:0; transform:translateY(8px);} to {opacity:1; transform:none;}}
.live {background:#fff; border-radius:14px; padding:12px 14px; margin-bottom:6px;}
.live .lk {font-size:.75rem; color:#4a6b58;} .live .lv {font-size:1.7rem; font-weight:700; color:#0b4a2d;} .live .lv span {font-size:.9rem; font-weight:500;}
.live .lb {height:8px; border-radius:4px; background:#97C459; margin-top:6px; overflow:hidden;} .live .lb div {height:8px; background:#1f9d55;}
.live .ls {display:flex; justify-content:space-between; font-size:.72rem; color:#4a6b58; margin-top:4px;}
[data-testid="stSidebar"] [data-testid="stPills"] button {border-radius:999px;}
/* custom navigation */
.st-key-nav_s0, .st-key-nav_s1, .st-key-nav_s2, .st-key-nav_s3, .st-key-nav_s4, .st-key-nav_s5 {margin-left:-6px;}
div[class*="st-key-nav_s"] .stButton > button {border:0; border-radius:0; height:50px; background:#eef3ef; color:#5e5e5e; font-size:1rem;
  clip-path:polygon(0 0,calc(100% - 16px) 0,100% 50%,calc(100% - 16px) 100%,0 100%,16px 50%); box-shadow:none;}
div[class*="st-key-nav_s"] .stButton > button:hover {filter:brightness(.96); color:#0b4a2d;}
div[class*="st-key-sub_"] .stButton > button {height:auto; min-height:84px; padding:12px 4px; border-radius:16px; background:#fff; color:#2f5f46;
  border:1.5px solid #d3e8da; box-shadow:none; font-weight:500;}
div[class*="st-key-sub_"] .stButton > button > div, div[class*="st-key-sub_"] .stButton > button div[data-testid="stMarkdownContainer"] {flex-direction:column; gap:6px; align-items:center;}
div[class*="st-key-sub_"] .stButton > button:hover {border-color:#1f9d55; background:#f3fbf6; color:#0b4a2d;}
div[class*="st-key-sub_"] .stButton > button span[data-testid="stIconMaterial"] {width:38px; height:38px; border-radius:50%; background:#eef3ef; color:#4a6b58;
  display:flex; align-items:center; justify-content:center; font-size:22px; margin:0;}
/* main steps: big white cards */
.stTabs [data-baseweb="tab-list"] {gap:10px; background:transparent; padding:2px 0 8px 0; flex-wrap:wrap;}
.stTabs [data-baseweb="tab"] {background:#ffffff; border:1.5px solid #d3e8da; border-radius:14px; padding:12px 22px; height:auto;
  box-shadow:0 1px 3px rgba(20,80,50,.08); transition:all .15s ease;}
.stTabs [data-baseweb="tab"] p {font-size:1.02rem; font-weight:600; color:#2f5f46; margin:0;}
.stTabs [data-baseweb="tab"]:hover {border-color:#1f9d55; transform:translateY(-1px); box-shadow:0 4px 10px rgba(20,80,50,.14);}
.stTabs [aria-selected="true"] {background:#e6f6ec; border-color:#1f9d55; border-bottom:4px solid #1f9d55; box-shadow:0 4px 12px rgba(31,157,85,.22);}
.stTabs [aria-selected="true"] p {color:#0b4a2d !important;}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none;}
/* sub tabs inside a step: mini cards */
.stTabs .stTabs [data-baseweb="tab-list"] {gap:10px; padding:0 0 8px 0;}
.stTabs .stTabs [data-baseweb="tab"] {background:#fff; border:1px solid #d3e8da; border-radius:12px; padding:10px 18px; box-shadow:none; transform:none;}
.stTabs .stTabs [data-baseweb="tab"] p {font-size:.95rem; font-weight:500; color:#2f5f46;}
.stTabs .stTabs [data-baseweb="tab"]:hover {border-color:#1f9d55; background:#f3fbf6; transform:none; box-shadow:none;}
.stTabs .stTabs [aria-selected="true"] {background:#e6f6ec; border:2px solid #1f9d55; border-bottom:2px solid #1f9d55; box-shadow:none;}
.stTabs .stTabs [aria-selected="true"] p {color:#0b4a2d !important; font-weight:600;}
div.stButton > button, div.stDownloadButton > button {background:#1f9d55; color:#fff; border:0; border-radius:10px;}
div.stButton > button:hover, div.stDownloadButton > button:hover {background:#0e7a40; color:#fff;}
[data-testid="stAlert"] {border-radius:12px;}
h2, h3 {color:#0e5a3a;}
/* polish: motion, badges, empty state, table, mobile */
@keyframes pulse {0%,100%{transform:scale(1);opacity:.22} 50%{transform:scale(1.18);opacity:.34}}
.sunp {transform-origin:center; transform-box:fill-box; animation:pulse 4s ease-in-out infinite;}
@keyframes tw {0%,100%{opacity:.25} 50%{opacity:1}}
.star {animation:tw 2.4s ease-in-out infinite;}
@media (prefers-reduced-motion: reduce) {.blade,.cloud,.star,.sunp,.flow .fb {animation:none !important;}}
.empty {text-align:center; background:#fff; border:1px dashed #b7dcc4; border-radius:16px; padding:18px 12px 10px 12px; margin:6px 0 8px 0;}
.empty .et {font-size:1.1rem; font-weight:700; color:#0b4a2d; margin-top:2px;} .empty .ex {font-size:.92rem; color:#4a6b58; margin-top:2px;}
.bdrow {display:flex; gap:10px; flex-wrap:wrap; margin:4px 0;}
.bd {width:104px; text-align:center; font-size:.78rem; color:#2f5f46; line-height:1.2;}
.bd .bi {font-family:'Material Symbols Rounded'; font-feature-settings:'liga'; font-size:26px; width:52px; height:52px; border-radius:50%;
  display:flex; align-items:center; justify-content:center; margin:0 auto 4px auto; background:#e6f6ec; color:#0e7a40; border:2px solid #1f9d55;}
.bd.off {color:#8a9b92;} .bd.off .bi {background:#eef3ef; color:#a3b2aa; border:2px dashed #c9d6ce;}
.bdn {font-size:.82rem; color:#4a6b58; margin-top:4px;}
.rtwrap {max-height:420px; overflow:auto; border:1px solid #d3e8da; border-radius:14px; background:#fff;}
table.rt {width:100%; border-collapse:separate; border-spacing:0; font-size:.88rem;}
table.rt th {position:sticky; top:0; background:#e6f6ec; color:#0b4a2d; text-align:left; padding:9px 10px; font-weight:600; z-index:1;}
table.rt td {padding:8px 10px; border-top:1px solid #eef3ef; vertical-align:top; color:#1c3a2a;}
table.rt tr:hover td {background:#f6fbf8;}
table.rt .num {text-align:right; font-weight:600; font-variant-numeric:tabular-nums;} table.rt .sm {font-size:.76rem; color:#5e7a6a;}
table.rt .shr {min-width:110px;} .pb {height:8px; border-radius:4px; background:#eef3ef; margin-bottom:2px; overflow:hidden;} .pb div {height:8px; border-radius:4px;}
.s1 {background:#d85a30;} .s2 {background:#378add;} .so {background:#8a9b92;}
.sp {display:inline-block; font-size:.74rem; color:#fff; border-radius:999px; padding:1px 9px; white-space:nowrap;}
.up {font-size:.72rem; border-radius:6px; padding:1px 7px; margin-left:2px; white-space:nowrap;}
.up.en {background:#e6f1fb; color:#0c447c;} .up.vol {background:#faeeda; color:#633806;} .up.mass {background:#eaf3de; color:#27500a;}
.up.dist {background:#eeedfe; color:#3c3489;} .up.oth {background:#efefef; color:#444;}
@media (max-width: 760px) {
  .hero .txt {max-width:100%; padding:18px 18px;} .hero h1 {font-size:1.5rem;} .hero {min-height:230px;}
  .st-key-nav_desktop {display:none;}
  .st-key-subtiles [data-testid="stHorizontalBlock"] {flex-direction:row !important; flex-wrap:wrap !important; gap:8px !important;}
  .st-key-subtiles [data-testid="stColumn"] {flex:1 1 30% !important; min-width:30% !important; width:auto !important;}
  div[class*="st-key-sub_"] .stButton > button {min-height:76px; font-size:.82rem;}
  .devcard {flex-direction:column; align-items:center; text-align:center;}
}
@media (min-width: 761px) {.st-key-nav_mobile_box {display:none;}}
</style>
"""

HERO = """
<div class="hero">
<svg viewBox="0 -280 1200 540" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMaxYMax slice">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b4a2d"/><stop offset="1" stop-color="#2aa876"/></linearGradient>
    <radialGradient id="sun"><stop offset="0" stop-color="#fff6b0"/><stop offset="1" stop-color="#ffd54a"/></radialGradient>
  </defs>
  <rect x="0" y="-280" width="1200" height="540" fill="url(#sky)"/>
  <circle cx="1110" cy="20" r="66" fill="#ffe27a" opacity=".22"/>
  <circle cx="1110" cy="20" r="36" fill="url(#sun)"/>
  <g class="cloud" fill="#ffffff" opacity=".3"><ellipse cx="760" cy="50" rx="60" ry="15"/><ellipse cx="810" cy="42" rx="38" ry="13"/></g>
  <g class="cloud" fill="#ffffff" opacity=".22"><ellipse cx="980" cy="120" rx="50" ry="12"/><ellipse cx="1020" cy="112" rx="30" ry="10"/></g>
  <path d="M0 215 Q220 170 440 205 T840 198 T1200 188 L1200 260 L0 260Z" fill="#1c7f55"/>
  <path d="M0 240 Q280 205 540 235 T1200 225 L1200 260 L0 260Z" fill="#14633f"/>
  <g transform="translate(1200 260) scale(1.3) translate(-1200 -260)">
  <rect x="837.125" y="96" width="5.75" height="118" fill="#f2fff6"/><g transform="translate(840 96) scale(1.15)"><g class="blade " fill="#f2fff6"><path d="M0 0 L-3 -46 L3 -46Z M0 0 L40 22 L36 27Z M0 0 L-40 22 L-36 27Z"/></g></g>
  <rect x="922.625" y="122" width="4.75" height="96" fill="#f2fff6"/><g transform="translate(925 122) scale(0.95)"><g class="blade b2" fill="#f2fff6"><path d="M0 0 L-3 -46 L3 -46Z M0 0 L40 22 L36 27Z M0 0 L-40 22 L-36 27Z"/></g></g>
  <rect x="988.05" y="144" width="3.9000000000000004" height="78" fill="#f2fff6"/><g transform="translate(990 144) scale(0.78)"><g class="blade b3" fill="#f2fff6"><path d="M0 0 L-3 -46 L3 -46Z M0 0 L40 22 L36 27Z M0 0 L-40 22 L-36 27Z"/></g></g>
  <g>
    <polygon points="1040,246 1112,246 1126,224 1054,224" fill="#1b4f8a" stroke="#cfe8ff" stroke-width="2"/>
    <path d="M1062 224 L1048 246 M1082 224 L1068 246 M1102 224 L1090 246 M1051 235 L1119 235" stroke="#cfe8ff" stroke-width="1"/>
    <polygon points="1134,252 1206,252 1220,230 1148,230" fill="#1b4f8a" stroke="#cfe8ff" stroke-width="2"/>
  </g>
  </g>
</svg>
<div class="txt">
  <h1>TraceCO2e</h1>
  <p>Free carbon accounting, tracing and reporting tool for Scope 1, 2 and 3</p>
  <div class="chips"><span>200+ countries</span><span>1,800+ emission factors</span><span>40+ standards mapped</span></div>
</div>
</div>
"""
