"""Editable temperature history, with manager-only audited corrections."""
from pathlib import Path
import re
root=Path("app")
main=root/"main_app.js"
s=main.read_text(encoding="utf-8")
start=s.find("function tempHistory(v){")
end=s.find("function tempTrends(v){",start)
if start<0 or end<0 or s.count("function tempHistory(v){")!=1:
    raise SystemExit("Temperature history marker changed")

ui=r'''let cdcHistoryFilters={unit:'',date:'',page:0};
function cdcEditTemperature(r,onSaved){
  if(!isMgr()){toast('Manager access required','warn');return;}
  const b=el('div',{});
  const unit=el('select',{class:'inp'});
  (STATE.appliances||[]).filter(a=>a.type==='fridge'||a.type==='freezer'||String(a.id)===String(r.appId)).forEach(a=>unit.append(el('option',{value:a.id},a.name)));
  unit.value=r.appId;
  const date=el('input',{class:'inp',type:'date',value:tempRecordLocalDay(r),max:todayISO()});
  const dt=new Date(r.ts);
  const initialTime=Number.isFinite(dt.getTime())?String(dt.getHours()).padStart(2,'0')+':'+String(dt.getMinutes()).padStart(2,'0'):'';
  const time=el('input',{class:'inp',type:'time',value:initialTime});
  const mode=el('select',{class:'inp'});
  Object.entries(TEMP_EQUIPMENT_STATUSES).forEach(([k,l])=>mode.append(el('option',{value:k},l)));
  mode.value=tempRecordHasValue(r)?'reading':r.equipmentStatus||'not_in_use';
  const inp=el('input',{class:'inp num mono',type:'text',inputmode:'decimal',placeholder:'°C',value:tempRecordHasValue(r)?String(r.value):''});
  const notes=el('textarea',{class:'inp',rows:'3',placeholder:'Optional note / corrective action'});notes.value=r.notes||'';
  const reason=el('input',{class:'inp',type:'text',placeholder:'Optional reason for correction'});
  const paint=()=>{inp.disabled=mode.value!=='reading';};mode.addEventListener('change',paint);paint();
  b.append(lf('Equipment',unit),el('div',{class:'grid g2'},lf('Date',date),lf('Time',time)),lf('Equipment status',mode),lf('Temperature (°C)',inp),lf('Notes',notes),lf('Reason for change',reason),el('div',{class:'muted',style:'font-size:12px'},'Recorded by '+(r.by||'—')));
  let busy=false;
  async function submit(remove){
    if(busy)return;
    if(remove&&!confirm('Remove this saved record? The correction will be recorded in the audit history.'))return;
    let change=null;
    if(!remove){
      const raw=String(inp.value||'').trim().replace(',','.');
      const val=mode.value==='reading'?Number(raw):null;
      if(mode.value==='reading'&&(!raw||!Number.isFinite(val)||val < -60||val >120)){toast('Enter a valid temperature','warn');return;}
      if(tempStatusNeedsAction(mode.value)&&!notes.value.trim()){toast('Add a fault/action note','warn');return;}
      if(!unit.value||!date.value||date.value>todayISO()||!time.value){toast('Choose a valid equipment, date and time','warn');return;}
      const timeChanged=date.value!==tempRecordLocalDay(r)||time.value!==initialTime;
      const stamp=timeChanged?new Date(date.value+'T'+time.value+':00'):dt;
      if(!Number.isFinite(stamp.getTime())||stamp.getTime()>Date.now()+300000){toast('Choose a valid recording time','warn');return;}
      const period=timeChanged?(Number(time.value.split(':')[0])<12?'AM':'PM'):String(r.period||tempRecordPeriod(r)).toUpperCase();
      change={appId:unit.value,ts:timeChanged?stamp.toISOString():r.ts,period,equipmentStatus:mode.value,value:val,notes:notes.value.trim()};
    }
    busy=true;saveBtn.disabled=true;removeBtn.disabled=true;
    try{
      if(!serverMode)throw new Error('Connect to the server to edit saved records.');
      const res=await api('/api/temperature-history/edit',{method:'POST',body:JSON.stringify({id:r.id,expected:{appId:r.appId,ts:r.ts,period:r.period,value:r.value,equipmentStatus:r.equipmentStatus||'',notes:r.notes||'',correctedAt:r.correctedAt||''},change,reason:reason.value.trim()})});
      if(!res||res.ok!==true)throw new Error('Temperature change was not saved');
      const removed=new Set(res.removedIds||[]);
      STATE.tempReadings=(STATE.tempReadings||[]).filter(x=>!removed.has(x.id)&&x.id!==r.id);
      if(res.reading)STATE.tempReadings.push(res.reading);
      try{const verify=await api('/api/temperature-readings',{cache:'no-store'});if(verify&&verify.ok&&Array.isArray(verify.readings))STATE.tempReadings=verify.readings;}catch(e){}
      m.close();toast(remove?'Record removed':'Record updated','ok');onSaved();
    }catch(e){toast(e.message||'Record could not be saved','bad');}
    finally{busy=false;saveBtn.disabled=false;removeBtn.disabled=false;}
  }
  const removeBtn=el('button',{class:'btn ghost',html:icon('trash')+'Remove record',onclick:()=>submit(true)});
  const saveBtn=el('button',{class:'btn primary',html:icon('save')+'Save changes',onclick:()=>submit(false)});
  const m=modal({title:'Edit temperature record',body:b,footer:[removeBtn,el('button',{class:'btn ghost',html:'Cancel',onclick:()=>m.close()}),saveBtn]});
}
function tempHistory(v){
  const root=el('div',{class:'cdc-mobile-temp-history',style:'display:grid;gap:9px'});
  const controls=el('div',{class:'card',style:'padding:12px 14px'});
  controls.append(el('h3',{style:'font-size:16px;margin:0 0 10px'},'Reading history'));
  const unit=el('select',{class:'inp','aria-label':'Filter equipment'},el('option',{value:''},'All equipment'));
  (STATE.appliances||[]).forEach(a=>unit.append(el('option',{value:a.id},a.name)));unit.value=cdcHistoryFilters.unit;
  const date=el('input',{class:'inp',type:'date','aria-label':'Filter date',value:cdcHistoryFilters.date});
  controls.append(el('div',{class:'grid g2'},lf('Equipment',unit),lf('Date',date)));
  const reset=el('button',{class:'btn ghost sm',html:'Clear filters',onclick:()=>{unit.value='';date.value='';readFilters();}});
  controls.append(reset);root.append(controls);
  const list=el('div',{style:'display:grid;gap:9px'});root.append(list);
  const foot=el('div',{style:'display:flex;align-items:center;gap:8px;justify-content:space-between;flex-wrap:wrap'});root.append(foot);
  function readFilters(){cdcHistoryFilters={unit:unit.value,date:date.value,page:0};draw();}
  unit.addEventListener('change',readFilters);date.addEventListener('change',readFilters);
  function draw(){
    const rows=(STATE.tempReadings||[]).filter(r=>(!cdcHistoryFilters.unit||r.appId===cdcHistoryFilters.unit)&&(!cdcHistoryFilters.date||tempRecordLocalDay(r)===cdcHistoryFilters.date)).slice().sort((a,b)=>new Date(b.ts)-new Date(a.ts));
    const size=40,lastPage=Math.max(0,Math.ceil(rows.length/size)-1);cdcHistoryFilters.page=Math.max(0,Math.min(cdcHistoryFilters.page,lastPage));
    const first=cdcHistoryFilters.page*size;
    list.innerHTML='';foot.innerHTML='';
    if(!rows.length)list.append(el('div',{class:'card muted'},'No records match these filters.'));
    rows.slice(first,first+size).forEach(r=>{
      const a=appById(r.appId),st=a?tempRecordResult(a,r):'none';
      const result=st==='ok'?'In range':st==='warn'?'High':st==='danger'?'Breach':tempRecordStatusLabel(r)||'Status';
      const cls=st==='ok'?'cold':st==='warn'||st==='status'?'warn':st==='danger'?'danger':'dim';
      const card=el('div',{class:'card',style:'padding:12px 14px;min-width:0'});
      const top=el('div',{style:'display:flex;gap:9px;justify-content:space-between;align-items:flex-start;flex-wrap:wrap'});
      top.append(el('strong',{style:'font-size:15px'},a?a.name:'Unknown unit'),el('span',{class:'tag '+cls},tempReadingDisplay(r)));card.append(top);
      card.append(el('div',{class:'muted',style:'font-size:12px;margin-top:6px'},fmtDate(r.ts)+' '+fmtTime(r.ts)+' · '+result));
      if(String(r.notes||'').trim())card.append(el('div',{style:'font-size:12px;margin-top:6px;white-space:pre-wrap;overflow-wrap:anywhere'},'Note: '+r.notes));
      const bottom=el('div',{style:'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:4px;flex-wrap:wrap'});
      bottom.append(el('span',{class:'muted',style:'font-size:11px'},'By '+(r.by||'—')));
      if(isMgr())bottom.append(el('button',{class:'btn ghost sm',html:icon('edit')+'Edit',onclick:()=>cdcEditTemperature(r,()=>rerender())}));
      card.append(bottom);list.append(card);
    });
    const prev=el('button',{class:'btn ghost sm',html:'Previous',onclick:()=>{cdcHistoryFilters.page--;draw();root.scrollIntoView({block:'start'});}});prev.disabled=cdcHistoryFilters.page===0;
    const next=el('button',{class:'btn ghost sm',html:'Next',onclick:()=>{cdcHistoryFilters.page++;draw();root.scrollIntoView({block:'start'});}});next.disabled=cdcHistoryFilters.page===lastPage;
    foot.append(prev,el('span',{class:'muted',style:'font-size:12px'},rows.length?(first+1)+'–'+Math.min(first+size,rows.length)+' of '+rows.length:'0 records'),next);
  }
  draw();v.append(root);
}
'''
main.write_text(s[:start]+ui+s[end:],encoding="utf-8")
store=root/"temperature_store.py"
t=store.read_text(encoding="utf-8")
if "def edit_history_reading(" in t:raise SystemExit("Temperature edit handler already installed")

backend=r"""
def edit_history_reading(handler, payload):
    # Edit an existing record in place; retain its recording attribution and audit the change.
    import math
    from datetime import timedelta
    stored,user=handler.require_user()
    if not stored:return
    if user.get('role')!='manager':
        handler.send_json({'error':'Manager access required.'},403);return
    if not isinstance(payload,dict) or 'change' not in payload or not isinstance(payload.get('expected'),dict):
        handler.send_json({'error':'Invalid edit request.'},400);return
    rid=str(payload.get('id') or '').strip(); expected=payload['expected']; change=payload['change']
    if not rid or (change is not None and not isinstance(change,dict)):
        handler.send_json({'error':'Invalid saved record.'},400);return
    valid_apps={str(a.get('id')) for a in stored['state'].get('appliances',[]) if isinstance(a,dict) and a.get('id')}
    venue=user['tenantId']; actor=str(user.get('username') or '')
    with app.connect() as conn:
        with conn.cursor() as cur:
            cur.execute('''SELECT id,app_id,value,ts,period,recorded_by,source,payload
                           FROM tenant_temperature_readings WHERE venue_id=%s AND id=%s FOR UPDATE''',(venue,rid))
            old=cur.fetchone()
            if not old:
                handler.send_json({'error':'Record no longer exists. Refresh history.'},404);return
            previous=_public_row(old)
            def signature(r):
                return (str(r.get('appId') or ''),_parse_dt(r.get('ts')),str(r.get('period') or '').upper(),r.get('value'),str(r.get('equipmentStatus') or ''),str(r.get('notes') or ''),str(r.get('correctedAt') or ''))
            if signature(previous)!=signature(expected):
                handler.send_json({'error':'This record changed. Refresh history and try again.'},409);return
            old_slot=(old['app_id'],_slot_day(old['ts']),str(old['period']).upper())
            updated=None; removed=[]
            if change is None:
                cur.execute('''SELECT id FROM tenant_temperature_readings WHERE venue_id=%s AND app_id=%s
                               AND (ts AT TIME ZONE 'Europe/London')::date=%s::date AND upper(period)=%s AND id<>%s LIMIT 1''',(venue,*old_slot,rid))
                if cur.fetchone():
                    handler.send_json({'error':'This round contains another saved record. Review the round before removing it.'},409);return
                cur.execute('DELETE FROM tenant_temperature_readings WHERE venue_id=%s AND id=%s',(venue,rid)); removed=[rid]
            else:
                app_id=str(change.get('appId') or ''); status=str(change.get('equipmentStatus') or '').strip().lower()
                ts=_parse_dt(change.get('ts')); period=str(change.get('period') or '').upper()
                notes=str(change.get('notes') or '').strip()
                if app_id not in valid_apps or status not in VALID_EQUIPMENT_STATUSES or not ts or not ts.tzinfo or period not in ('AM','PM') or ts>datetime.now(_LONDON)+timedelta(minutes=5):
                    handler.send_json({'error':'Invalid equipment, date, time or status.'},400);return
                value=None
                if status=='reading':
                    try:value=float(change.get('value'))
                    except (TypeError,ValueError):value=None
                    if value is None or not math.isfinite(value) or not -60<=value<=120:
                        handler.send_json({'error':'Enter a valid temperature.'},400);return
                if status in ('out_of_order','awaiting_repair') and not notes:
                    handler.send_json({'error':'A fault/action note is required.'},400);return
                slot=(app_id,_slot_day(ts),period)
                if slot!=old_slot:
                    for check_slot in (old_slot,slot):
                        cur.execute('''SELECT id FROM tenant_temperature_readings WHERE venue_id=%s AND app_id=%s
                                       AND (ts AT TIME ZONE 'Europe/London')::date=%s::date AND upper(period)=%s AND id<>%s LIMIT 1''',(venue,*check_slot,rid))
                        if cur.fetchone():
                            handler.send_json({'error':'Another record already exists in the original or selected round. Review that round first.'},409);return
                now=datetime.now(_LONDON).isoformat()
                item=dict(previous)
                item.update({'appId':app_id,'ts':ts.isoformat(),'slotDate':_slot_day(ts),'period':period,'value':value,'equipmentStatus':status,'notes':notes,
                             'corrected':True,'correctedAt':now,'correctedBy':actor,'enteredAt':now})
                labels={'out_of_order':'Out of order','not_in_use':'Not in use','defrosting':'Defrosting','awaiting_repair':'Awaiting repair'}
                if status=='reading':item.pop('statusLabel',None)
                else:item['statusLabel']=labels[status]
                cur.execute('''UPDATE tenant_temperature_readings SET app_id=%s,value=%s,ts=%s,period=%s,payload=%s::jsonb WHERE venue_id=%s AND id=%s
                               RETURNING id,app_id,value,ts,period,recorded_by,source,payload''',
                            (app_id,value,ts,period,json.dumps(item,ensure_ascii=False,separators=(',',':')),venue,rid))
                updated=_public_row(cur.fetchone())
            cur.execute('INSERT INTO server_audit(username,action,revision,details) VALUES(%s,%s,%s,%s::jsonb)',
                        (actor,'remove_temperature_history_record' if change is None else 'edit_temperature_history_record',stored['revision'],
                         json.dumps({'venueId':venue,'previous':previous,'replacement':updated,'reason':str(payload.get('reason') or 'Manager correction')[:200]},ensure_ascii=False,separators=(',',':'))))
        conn.commit()
    handler.send_json({'ok':True,'reading':updated,'removedIds':removed})
"""
store.write_text(t+"\n"+backend,encoding="utf-8")
server=root/"server.py"
s=server.read_text(encoding="utf-8")
start=s.find("    def do_POST(self):")
marker="        if path == '/api/temperature-readings':"
idx=s.find(marker,start)
if start<0 or idx<0:raise SystemExit("Temperature POST route marker missing")
route="""        if path == '/api/temperature-history/edit':
            try:
                payload = self.read_json()
            except Exception as exc:
                self.send_json({'error': str(exc)}, 400)
                return
            temperature_store.edit_history_reading(self, payload)
            return
"""
server.write_text(s[:idx]+route+s[idx:],encoding="utf-8")
index=root/"index.html"
html=index.read_text(encoding="utf-8")
old='main_app.js?v=20261020-kitchen-stock1'
if html.count(old)!=1:raise SystemExit("Expected Stock patch cache marker missing")
index.write_text(html.replace(old,'main_app.js?v=20261020-stock-mobile1',1),encoding="utf-8")
print("PASS: temperature history filters, editable records and separate server audit")
