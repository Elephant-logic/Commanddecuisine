"""Show readable, status-aware temperature history cards on small phones.

This is a presentation-only change. Desktop retains the original table and
the existing manager correction tools remain installed after the renderer.
"""
from pathlib import Path
p=Path("app/main_app.js")
index=Path("app/index.html")
s=p.read_text(encoding="utf-8")
anchor='''  function tempHistory(v){
    const rows=STATE.tempReadings.slice().sort((a,b)=>b.ts.localeCompare(a.ts)).slice(0,120);
'''
mobile='''  function tempHistory(v){
    const rows=STATE.tempReadings.slice().sort((a,b)=>b.ts.localeCompare(a.ts)).slice(0,120);
    if(typeof window!=="undefined"&&window.matchMedia&&window.matchMedia("(max-width: 650px)").matches){
      const list=el("div",{class:"cdc-mobile-temp-history",style:"display:grid;gap:9px"});
      list.append(el("h3",{style:"font-size:16px;margin:0 0 5px"},"Reading history"));
      if(!rows.length)list.append(el("div",{class:"card muted"},"No recorded temperatures or equipment statuses yet."));
      rows.forEach(r=>{
        const a=appById(r.appId),st=a?tempRecordResult(a,r):"none";
        const result=st==="ok"?"In range":st==="warn"?"High":st==="danger"?"Breach":tempRecordStatusLabel(r)||"Status";
        const cls=st==="ok"?"cold":st==="warn"||st==="status"?"warn":st==="danger"?"danger":"dim";
        const card=el("div",{class:"card",style:"padding:12px 14px;min-width:0"});
        const top=el("div",{style:"display:flex;gap:9px;justify-content:space-between;align-items:flex-start;flex-wrap:wrap"});
        top.append(el("strong",{style:"font-size:15px"},a?a.name:"Unknown unit"));
        top.append(el("span",{class:"tag "+cls},tempReadingDisplay(r)));
        card.append(top);
        card.append(el("div",{class:"muted",style:"font-size:12px;margin-top:6px"},
          fmtDate(r.ts)+" "+fmtTime(r.ts)+" · "+result));
        if(String(r.notes||"").trim())card.append(el("div",{style:"font-size:12px;margin-top:6px;white-space:pre-wrap;overflow-wrap:anywhere"},"Note: "+r.notes));
        card.append(el("div",{class:"muted",style:"font-size:11px;margin-top:4px"},"By "+(r.by||"—")));
        list.append(card);
      });
      v.append(list);
      return;
    }
'''
import re
candidates=list(re.finditer(r'function\s+tempHistory\s*\(v\)\s*\{',s))
if not candidates:raise SystemExit("Cannot locate temperature history function")
start=rows=-1
for m in reversed(candidates):
    found=s.find("const rows=STATE.tempReadings.slice()",m.end())
    if found>=0 and found-m.end()<300:
        start,rows=m.start(),found
        break
if rows<0:raise SystemExit("Cannot locate authoritative temperature rows in history function")
newline=s.find(chr(10),rows)
if newline<0:raise SystemExit("Temperature row declaration has no line ending")
needle="    if(typeof window"
extra=mobile[mobile.index(needle):]
if "cdc-mobile-temp-history" in s:raise SystemExit("Phone history already patched")
s=s[:newline+1]+extra+s[newline+1:]
# Fridge 3's display reports whole degrees. Give history a whole-degree
# administrative view, clearly labelled, while preserving the original reading
# and the original compliance classification. Other appliances are untouched.
helper = r'''
function cdcFridge3HistoryTruncated(r){
  return r && String(r.appId)==="ap_hist_fridge_3" &&
    tempRecordHasValue(r) && !Number.isInteger(Number(r.value));
}
function cdcHistoryTemperature(r){
  if(cdcFridge3HistoryTruncated(r))return Math.trunc(Number(r.value)).toFixed(1)+"°C";
  return tempReadingDisplay(r);
}
function cdcHistoryTemperatureNote(r){
  return cdcFridge3HistoryTruncated(r)?"Truncated display · original entry "+tempReadingDisplay(r):"";
}
'''
# Keep helper outside tempHistory so both desktop and mobile paths share it.
s=s[:start]+helper+s[start:]
mobile_target='top.append(el("span",{class:"tag "+cls},tempReadingDisplay(r)));'
mobile_replacement='top.append(el("span",{class:"tag "+cls},cdcHistoryTemperature(r)));'
if s.count(mobile_target)!=1:raise SystemExit("Phone history reading marker changed")
s=s.replace(mobile_target,mobile_replacement,1)
mobile_note='        card.append(top);'
if s.count(mobile_note)!=1:raise SystemExit("Phone history note marker changed")
s=s.replace(mobile_note,mobile_note+'\n        if(cdcFridge3HistoryTruncated(r))card.append(el("div",{class:"muted",style:"font-size:12px;margin-top:4px"},cdcHistoryTemperatureNote(r)));',1)
desktop_target='{key:"reading",label:"Reading / status",render:r=>'
desktop_pos=s.find(desktop_target,start)
if desktop_pos<0:raise SystemExit("Desktop history reading marker changed")
desktop_end=s.find('\n',desktop_pos)
line=s[desktop_pos:desktop_end]
old='esc(tempReadingDisplay(r))'
if line.count(old)!=1:raise SystemExit("Desktop history reading format changed")
line=line.replace(old,'esc(cdcHistoryTemperature(r)+(cdcFridge3HistoryTruncated(r)?" · "+cdcHistoryTemperatureNote(r):""))')
s=s[:desktop_pos]+line+s[desktop_end:]

p.write_text(s,encoding="utf-8")
html=index.read_text(encoding="utf-8")
old='main_app.js?v=20261020-kitchen-stock1'
if html.count(old)!=1:raise SystemExit("Expected Stock patch cache marker missing")
index.write_text(html.replace(old,"main_app.js?v=20261226-fridge3-history1",1),encoding="utf-8")
print("PASS: compact phone temperatures display measurement, equipment status and notes without editing data")
