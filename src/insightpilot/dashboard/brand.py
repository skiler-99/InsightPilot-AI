"""Static presentation markup. Never interpolate input into these strings."""

BRAND = """
<style>
.stMainBlockContainer {max-width: 1230px; padding-top: 3.25rem; padding-bottom:2rem;}
.stMainBlockContainer [data-testid="stVerticalBlock"] {gap:.75rem}
.st-key-navigation [data-testid="stElementContainer"],
.st-key-navigation [data-testid="stRadio"],
.st-key-navigation [role="radiogroup"] {width:100%!important;max-width:100%!important;}
.st-key-navigation [role="radiogroup"] {
display:flex;flex-wrap:wrap;gap:4px;padding:5px;background:#edf3f5;border-radius:12px;}
.st-key-navigation label[data-testid="stRadioOption"] {
flex:1 1 auto;position:relative;justify-content:center;min-height:39px;
margin:0!important;padding:5px 9px;border-radius:8px;color:#22455a;}
.st-key-navigation label[data-testid="stRadioOption"] > div > div > div:first-child {
position:absolute;opacity:0;width:1px;height:1px;}
.st-key-navigation label[data-testid="stRadioOption"] > div {margin:auto;padding:0;}
.st-key-navigation label p {font-size:.9rem;font-weight:600;color:inherit;}
.st-key-navigation label:hover {background:#dce9ed;}
.st-key-navigation label:has(input:checked) {background:#115946;color:#fff!important;}
.st-key-navigation label:has(input:checked) p {color:white;}
.st-key-navigation label:has(input:focus-visible) {outline:3px solid #2176bb;outline-offset:1px;}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p {color:#405969!important;opacity:1;}
[data-testid="stText"] {overflow-wrap:anywhere; white-space:pre-wrap;}
[data-testid="stMetric"] {background:#f4f8f8; border:1px solid #deeaeb;
border-radius:12px;padding:10px 14px;}
[data-testid="stMetricValue"] {font-size:clamp(1.12rem,2vw,1.55rem); font-weight:650;}
[data-testid="stMetricValue"] > div {white-space:normal;overflow-wrap:anywhere;}
[data-testid="stMetricLabel"] {color:#3b5868;}
[data-testid="stSidebar"] {background:#f4f8f9;}
.ip-top {display:flex;align-items:center;gap:10px; margin-bottom:3px;}
.ip-title {font-size:1.38rem; font-weight:750; letter-spacing:-.055rem; color:#112f42;}
.ip-badge {margin-left:auto;font-size:.8rem;font-weight:600;color:#116654;
background:#e4f6ef;padding:6px 12px;border-radius:30px;}
.ip-hero {display:flex;align-items:center;justify-content:space-between;gap:14px;
background:#102f43; color:white; padding:clamp(24px,4vw,54px);border-radius:20px;}
.ip-hero h1 {font-size:clamp(1.9rem,3vw,2.85rem);letter-spacing:-.08rem;
line-height:1.1;max-width:520px;color:white;padding:12px 0 16px;}
.ip-hero p {max-width:520px;line-height:1.55;font-size:1.03rem;color:#d4e4ea;margin:0;}
.ip-kicker {color:#77e2c5;letter-spacing:.13em;font-size:.72rem;font-weight:700;}
.ip-icon {background:#087664;color:white;width:36px;line-height:36px;
text-align:center;border-radius:10px;font-weight:bold;font-size:1.45rem;}
.ip-art {width:36%;max-width:360px;height:144px;padding:0 12px;
display:flex;gap:6%;align-items:flex-end;border-bottom:1px solid #54717e;
background:repeating-linear-gradient(#375567 0 1px,transparent 1px 36px);}
.ip-art span {flex:1;background:#327889;border-radius:6px 6px 0 0;
border-top:4px solid #83e8cf;}
.ip-art span:last-child {background:#54caae;}
@media (max-width:750px) {
.ip-art{display:none}.ip-badge{font-size:.7rem}.ip-title{font-size:1.15rem}
.stMainBlockContainer {padding-left:.9rem;padding-right:.9rem;}
.st-key-navigation [role="radiogroup"] {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));}
.st-key-navigation label[data-testid="stRadioOption"] {min-height:36px;padding:3px 4px;}
.st-key-summary [data-testid="stHorizontalBlock"] {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;}
.st-key-summary [data-testid="stColumn"] {width:100%!important;min-width:0!important;}
[data-testid="stMetric"] {padding:6px 10px;}
}
</style>
<div class="ip-top">
<span class="ip-icon" aria-hidden="true">↗</span>
<div class="ip-title">InsightPilot <span style="color:#087664">AI</span></div>
<span class="ip-badge">● &nbsp; Local session</span></div>
"""

WELCOME = """
<div class="ip-hero"><div><div class="ip-kicker">DATA WORKSPACE</div>
<h1>What changed in your data?</h1>
<p>Check data quality, trace a revenue change and share a reviewed report.
Start with sample orders or a local table.</p></div>
<div class="ip-art" aria-hidden="true">
<span style="height:24%"></span><span style="height:47%"></span>
<span style="height:38%"></span><span style="height:69%"></span>
<span style="height:55%"></span><span style="height:92%"></span>
</div></div>
"""
