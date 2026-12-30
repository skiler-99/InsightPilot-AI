"""Static presentation markup. Never interpolate input into these strings."""

BRAND = """
<style>
.stMainBlockContainer {max-width: 1280px; padding-top: 3.6rem; padding-bottom:3rem;}
[data-testid="stMetric"] {background:#f4f8f8; border:1px solid #deeaeb;
border-radius:14px;padding:14px 16px;}
[data-testid="stMetricValue"] {font-size:1.65rem; font-weight:650;}
[data-testid="stMetricLabel"] {color:#3b5868;}
[data-testid="stSidebar"] {background:#f4f8f9;}
.ip-top {display:flex;align-items:center;gap:10px; margin-bottom:10px;}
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
@media (max-width:750px) {.ip-art{display:none}.ip-badge{font-size:.7rem}}
</style>
<div class="ip-top">
<span class="ip-icon" aria-hidden="true">↗</span>
<div class="ip-title">InsightPilot <span style="color:#087664">AI</span></div>
<span class="ip-badge">● &nbsp; Local session</span></div>
"""

WELCOME = """
<div class="ip-hero"><div><div class="ip-kicker">DATA WORKSPACE</div>
<h1>Get to know your data.</h1>
<p>Check for missing values, compare groups and explore trends in a local,
interactive workspace.</p></div>
<div class="ip-art" aria-hidden="true">
<span style="height:24%"></span><span style="height:47%"></span>
<span style="height:38%"></span><span style="height:69%"></span>
<span style="height:55%"></span><span style="height:92%"></span>
</div></div>
"""
