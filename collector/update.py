"""No dependencies. Collect only public ESI / zKillboard records."""
from __future__ import annotations
import datetime as dt, email.utils, gzip, json, math, os, pathlib, time
import urllib.request, urllib.error
UTC = dt.timezone.utc
ROOT = pathlib.Path(__file__).resolve().parents[1]
TOPOLOGY = json.loads((ROOT/'collector/topology.json').read_text())
IDS = {d['id'] for d in TOPOLOGY['systems'].values()}
ALLIANCE, REGION = 99010468, 10000050
HOUR, DAY = 3600, 86400
UA = 'Querious-Intel/2.0 (+https://github.com/'+os.environ.get('GITHUB_REPOSITORY','local/querious-intel')+')'
FIELDS = {'jumps': ('ship_jumps',), 'kills': ('npc_kills','ship_kills','pod_kills')}
PALADIN = 28659
MARAUDERS = {28661:'Kronos',28665:'Vargur',28710:'Golem'}
PODS = {670,33328}
NAMES = {PALADIN:'Paladin', **MARAUDERS, 670:'Capsule',33328:'Genolution capsule'}
def iso(t): return dt.datetime.fromtimestamp(t, UTC).isoformat(timespec='seconds').replace('+00:00','Z')
def timestamp(s): return int(dt.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp())
def read(path, default):
    return json.loads(path.read_text()) if path.exists() else default
def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, separators=(',',':'), sort_keys=True)+'\n')
    tmp.replace(path)
def request(url, headers=None):
    hdr = {'User-Agent':UA,'Accept':'application/json','Accept-Encoding':'gzip',**(headers or {})}
    req = urllib.request.Request(url, headers=hdr)
    with urllib.request.urlopen(req,timeout=30) as r:
        raw = r.read(30_000_001)
        if len(raw)>30_000_000: raise ValueError('Response size limit exceeded')
        if r.headers.get('Content-Encoding')=='gzip': raw=gzip.decompress(raw)
        if len(raw)>60_000_000: raise ValueError('Decoded response size limit exceeded')
        return json.loads(raw), r.headers
def ingest_hour(state, kind, payload, last_modified, now):
    if not isinstance(payload,list) or not payload: raise ValueError('Invalid or empty ESI response')
    end=int(email.utils.parsedate_to_datetime(last_modified).timestamp())
    if end>now+300 or end<now-7*DAY: raise ValueError('Unreasonable ESI timestamp')
    bucket=end//HOUR
    data={}
    for row in payload:
        ident=row['system_id']
        vals=[row[f] for f in FIELDS[kind]]
        if type(ident)!=int or any(type(v)!=int or v<0 for v in vals):
            raise ValueError('Invalid ESI row')
        if ident in IDS: data[str(ident)]=vals
    # Deduplicate cached responses; omitted systems are zero only in a successful hour.
    buckets=state.setdefault('hourly',{}).setdefault(kind,{})
    previous=buckets.get(str(bucket))
    if previous is None or end>=previous['end']:
        buckets[str(bucket)]={'end':end,'data':data}
    for key in list(buckets):
        if int(key)<now//HOUR-96: del buckets[key]
def fetch_esi(state,kind,now,get=request):
    data,headers=get('https://esi.evetech.net/universe/system_'+kind,
                     {'X-Compatibility-Date':'2025-12-16'})
    ingest_hour(state,kind,data,headers['Last-Modified'],now)
def rollup(state, now):
    hours=state.get('hourly',{})
    sets={k:set(map(int,hours.get(k,{}))) for k in FIELDS}
    latest={k:max(v) if v else None for k,v in sets.items()}
    reference=min(latest.values()) if all(v is not None for v in latest.values()) else max((v for v in latest.values() if v is not None),default=now//HOUR)
    # Anchor the coverage display to a recent common endpoint; never mask missed hours.
    reference=max(reference,now//HOUR-2)
    expected=set(range(reference-23,reference+1))
    coverage={k:len(expected & v) for k,v in sets.items()}
    if all(n==24 for n in coverage.values()):
        out={str(i):{'jumps':0,'npc':0,'ships':0,'pods':0} for i in IDS}
        for kind,keys in [('jumps',['jumps']),('kills',['npc','ships','pods'])]:
            for bucket in expected:
                for ident,vals in hours[kind][str(bucket)]['data'].items():
                    for key,value in zip(keys,vals): out[ident][key]+=value
        state['last_traffic']={'end':min(hours[k][str(reference)]['end'] for k in FIELDS),
                               'start':min(hours[k][str(reference-23)]['end'] for k in FIELDS)-HOUR,
                               'systems':out}
    return {'hours':coverage,'latest':{k:(hours[k][str(v)]['end'] if v is not None else None) for k,v in latest.items()},
            'last_complete':state.get('last_traffic')}
def months(start,end):
    d=dt.datetime.fromtimestamp(start,UTC)
    y,m=d.year,d.month
    e=dt.datetime.fromtimestamp(end-1,UTC)
    result=[]
    while (y,m)<=(e.year,e.month):
        result.append((y,m))
        y,m=(y+1,1) if m==12 else (y,m+1)
    return result
def parse_kill(k,start,end):
    # Validate schema even for nonmatching records; never convert malformed responses into zero.
    ident=k['killmail_id']; system=k['solar_system_id']; victim=k['victim']
    t=timestamp(k['killmail_time']); typ=victim['ship_type_id']; zkb=k['zkb']
    if not all(type(x)==int for x in [ident,system,typ]) or not isinstance(zkb,dict):
        raise ValueError('Invalid killmail schema')
    if type(zkb.get('npc'))!=bool: raise ValueError('Missing NPC classification')
    if victim.get('alliance_id')!=ALLIANCE or system not in IDS or not start<=t<end: return None
    val=zkb.get('totalValue')
    isk=round(val) if type(val) in (int,float) and math.isfinite(val) and val>=0 else None
    return ident,{'system':system,'time':t,'type':typ,'npc':zkb['npc'],'isk':isk}
def collect_month(now,get=request,sleep=time.sleep):
    # API withholds the newest five minutes; explicitly end the window before that.
    now-=300
    start=now-30*DAY; records={}
    for year,month in months(start,now):
        for page in range(1,101):
            url=f'https://zkillboard.com/api/losses/allianceID/{ALLIANCE}/regionID/{REGION}/year/{year}/month/{month}/page/{page}/'
            batch,_=get(url)
            if not isinstance(batch,list) or len(batch)>200: raise ValueError('Unexpected zKillboard response')
            for row in batch:
                item=parse_kill(row,start,now)
                if item: records[item[0]]=item[1]
            sleep(1.5)
            if len(batch)<200: break
        else: raise ValueError('zKillboard page limit reached; monthly scan incomplete')
    systems={str(i):{'month':0,'paladin':0,'marauder':0,'npcOnly':0,'pressure':0,'isk':0,'unknownValue':0,'examples':[]} for i in IDS}
    for ident,k in sorted(records.items(),key=lambda pair:(pair[1]['time'],pair[0]),reverse=True):
        s=systems[str(k['system'])]; typ=k['type']; npc=k['npc']
        s['month']+=1; s['paladin']+=typ==PALADIN; s['marauder']+=typ in MARAUDERS; s['npcOnly']+=npc
        s['pressure']+=(5 if typ==PALADIN else 4 if typ in MARAUDERS else .15 if typ in PODS else 1)*(.5 if npc else 1)
        s['isk']+=k['isk'] or 0; s['unknownValue']+=k['isk'] is None
        # Keep recent examples per system, prioritizing Paladins / marauders.
        s['examples'].append({'id':ident,'time':k['time'],'type':typ,'name':NAMES.get(typ,f'Type {typ}'),'npc':npc,'isk':k['isk']})
    for s in systems.values():
        s['pressure']=round(s['pressure'],4)
        s['examples'].sort(key=lambda k:(k['type']==PALADIN,k['type'] in MARAUDERS,k['time']),reverse=True)
        s['examples']=s['examples'][:8]
    return {'start':start,'end':now,'count':len(records),'systems':systems}
def set_retry(state,key,error,now):
    if not isinstance(error,urllib.error.HTTPError): return
    header=error.headers.get('Retry-After')
    if error.code not in (420,429,503) and not header: return
    wait=HOUR if key=='month' else 900
    if header:
        try: wait=max(wait,int(header))
        except ValueError:
            try: wait=max(wait,int(email.utils.parsedate_to_datetime(header).timestamp())-now)
            except (ValueError,TypeError): pass
    state.setdefault('retry_after',{})[key]=now+wait
def main():
    now=int(time.time())
    state=read(ROOT/'state/collector.json',{})
    errors=state.setdefault('errors',{})
    for kind in FIELDS:
        if now<state.get('retry_after',{}).get(kind,0): continue
        try: fetch_esi(state,kind,now); errors.pop(kind,None)
        except Exception as e:
            errors[kind]=f'{type(e).__name__}: {str(e)[:180]}'
            set_retry(state,kind,e,now)
    traffic=rollup(state,now)
    # Respect the query cache; a failed scan does not replace the previous completed scan.
    if now-state.get('last_month_attempt',0)>=HOUR and now>=state.get('retry_after',{}).get('month',0):
        state['last_month_attempt']=now
        try:
            state['month']=collect_month(now); errors.pop('month',None)
        except Exception as e:
            errors['month']=f'{type(e).__name__}: {str(e)[:180]}'
            set_retry(state,'month',e,now)
    for key,msg in errors.items(): print(f'{key}: {msg}')
    save(ROOT/'state/collector.json',state)
    save(ROOT/'public/live.json',{'version':2,'generated':now,'traffic':traffic,'month':state.get('month'),'errors':errors})
    print('ESI coverage:',traffic['hours'],'monthly reports:',(state.get('month') or {}).get('count','not yet available'))
if __name__=='__main__': main()
