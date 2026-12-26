"""Restore the existing missing-temperature-log feature's static file route.

Extend the history review range without changing saved readings or the editor. The original JS file is already shipped
in the release, but was accidentally omitted from server.py RUNTIME_FILES.
"""
from pathlib import Path

server=Path("app/server.py")
existing=Path("app/temperature_gap_fill.js")
if not server.is_file() or not existing.is_file():
    raise SystemExit("Missing server or original temperature_gap_fill.js")

source=server.read_text(encoding="utf-8")
start=source.find("RUNTIME_FILES = (")
end=source.find("\n)",start)
if start<0 or end<start:
    raise SystemExit("Static file whitelist has changed; cannot safely patch")
allowed=source[start:end]
target="'/temperature_gap_fill.js'"
if target in allowed:
    raise SystemExit("Original temperature gap file is already whitelisted")

needle="'/kitchen_fixes_20260810.js',"
if allowed.count(needle)!=1:
    raise SystemExit("Expected legacy temperature scripts whitelist marker missing")
allowed=allowed.replace(needle,needle+" '/temperature_gap_fill.js',",1)
source=source[:start]+allowed+source[end:]

# This original feature was being requested by the index page with a stale
# query string and 404 response. Bump only its script version so phones retry.
old='temperature_gap_fill.js?v=20261013-pmdue1'
new='temperature_gap_fill.js?v=20261101-staticroute1'
if source.count(old)!=1:
    raise SystemExit("Expected temperature-gap script tag has changed")
source=source.replace(old,new,1)
server.write_text(source,encoding="utf-8")
print("PASS: restored the original temperature gaps static route; no UI or data changes")

# Keep weekly reports, but let staff review older missed rounds in Temperatures > History.
history = Path("app/kitchen_fixes_20260810.js")
js = history.read_text(encoding="utf-8")
def change(old, new):
    global js
    if old not in js:
        raise SystemExit("Temperature history marker missing: " + old[:60])
    js = js.replace(old, new, 1)

# Index once per review instead of scanning all readings for every unit and date.
change("    for(let offset=days-1;offset>=0;offset--){", """
    const latest=new Map();
    const key=(id,d,p)=>JSON.stringify([id,d,p]);
    for(const r of STATE.tempReadings||[]){
      if(!r||!r.ts)continue;
      const d=typeof tempRecordLocalDay==='function'?tempRecordLocalDay(r):String(r.ts).slice(0,10);
      const k=key(r.appId,d,slotForReading(r)), prior=latest.get(k);
      if(!prior||String(r.ts).localeCompare(String(prior.ts))>0)latest.set(k,r);
    }
    for(let offset=days-1;offset>=0;offset--){""")
change("const reading=readingFor(a.id,ds,period);","const reading=latest.get(key(a.id,ds,period));")
change("function missingRoundGroups(days=7){","function missingRoundGroups(days=7, result=coverage(days)){")
change("coverage(days).missing.forEach","result.missing.forEach")
change("""  tempHistory=function(v){
    const c=coverage(7), groups=missingRoundGroups(7);""","""  let reviewDays=31;
  function reviewCard(){
    const c=coverage(reviewDays), groups=missingRoundGroups(reviewDays,c);""")
change("'Temperature coverage — last 7 days'", "reviewDays===7?'Temperature coverage — last 7 days':'Temperature coverage — last '+reviewDays+' days'")
change("    card.append(el('div',{class:'grid g3'},", """
    const range=el('select',{class:'inp','aria-label':'Temperature history range',style:'width:auto;max-width:100%'});
    for(const days of [7,31,90,365])range.append(el('option',{value:String(days)},'Last '+days+' days'));
    range.value=String(reviewDays);
    range.addEventListener('change',()=>{
      reviewDays=Number(range.value);
      const next=reviewCard();
      card.replaceWith(next);
      next.querySelector('select').focus({preventScroll:true});
    });
    card.append(el('label',{style:'display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px'},'Check for missing readings',range));
    card.append(el('div',{class:'grid g3'},""")
change("groups.slice(0,14).forEach","groups.forEach")
change("""    v.append(card);
    originalTempHistory(v);""","""    return card;
  }
  tempHistory=function(v){
    v.append(reviewCard());
    originalTempHistory(v);""")
history.write_text(js,encoding="utf-8")
server.write_text(source.replace("kitchen_fixes_20260810.js?v=20261013-pmdue1",
                                 "kitchen_fixes_20260810.js?v=20261226-history1"),encoding="utf-8")
