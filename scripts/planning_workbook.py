"""Map the designer workbook to the existing numeric validator without writing another XLSX."""
import json
import math
from pathlib import Path

def adapt(sheets,snapshot,baseline,planning=None,project=None):
    from export_balance import HEADERS,sha
    planning=Path(planning) if planning else Path(baseline).parent/'planning.snapshot.json'
    if not planning.is_file():raise ValueError('Missing matching planning.snapshot.json beside baseline; copy both with the workbook')
    plan=json.loads(planning.read_text(encoding='utf-8-sig'))
    if plan['baselineSha256']!=sha(baseline):raise ValueError('Planning snapshot and baseline differ; reconcile before export')
    if project:
        for f in plan['sourceFiles']:
            p=Path(project)/f['path']
            if not p.is_file() or sha(p)!=f['sha256']:raise ValueError(f'Planning runtime source changed: {p}')
    virtual={};lookup={};overrides={};locations={};pending=[]
    for r in snapshot['rows']:
        sheet=virtual.setdefault(r['sheet'],{7:{chr(66+i):(h,False) for i,h in enumerate(HEADERS)}})
        n=max(sheet)+1
        sheet[n]={'B':(r['section'],False),'C':(r['id'],False),'D':(r['name'],False),
          'E':(r['field'],False),'F':(r['index'],False),'H':(r['min'],False),'I':(r['max'],False),
          'J':('是' if r['integer'] else '否',False),'K':(r['base'],False)}
        lookup[(r['section'],r['id'],r['field'],r['index'])]=(sheet[n],r)
    if set(sheets)!=set(s['name'] for s in plan['sections']):raise ValueError('Planning worksheet set changed; preserve all six tabs')
    for s in plan['sections']:
        name=s['name'];actual=sheets[name]
        for j,h in enumerate(s['headers']):
            if actual.get(7,{}).get(chr(66+j),(None,))[0]!=h:raise ValueError(f'{name}: header changed; edit values under the header')
        expected={r['values'][0]:r for r in s['rows']};seen=set()
        for n,cells in actual.items():
            if n<8:continue
            if all(v[0] in (None,'') for v in cells.values()):continue
            serial=cells.get('B',(None,))[0]
            if isinstance(serial,bool) or serial not in expected:raise ValueError(f'{name}!B{n}: unknown record; keep the original number')
            if serial in seen:raise ValueError(f'{name}!B{n}: duplicate record number')
            seen.add(serial);r=expected[serial]
            validcols={chr(66+j) for j in range(len(r['values']))}
            if any(c not in validcols and val[0] not in (None,'') for c,val in cells.items()):raise ValueError(f'{name}!{n}: values outside supported columns')
            for j,base in enumerate(r['values']):
                col=chr(66+j);value,formula=cells.get(col,(None,False));where=f'{name}!{col}{n}'
                if formula:raise ValueError(f'{where}: enter a literal value, not a formula')
                bind=r['bindings'].get(col)
                if bind:
                    if value in (None,'') and not isinstance(value,bool):continue
                    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError(f'{where}: expected a finite number')
                    if value==base or value==float(format(base,'.15g')):continue
                    key=(bind['section'],bind['id'],bind['field'],-1)
                    target,spec=lookup[key];number=value/bind['scale']
                    if spec['integer'] and not number.is_integer():raise ValueError(f'{where}: expected a whole number')
                    if number<spec['min'] or number>spec['max']:raise ValueError(f'{where}: unsupported value {value}; Agent must check the underlying parameter')
                    target['L']=(number,False);locations[key]={'sheet':name,'cell':f'{col}{n}','display_value':value,'scale':bind['scale']}
                    overrides[key]=number
                elif col in r['editable']:
                    if value!=base and not (value in (None,'') and base in (None,'')):
                        if value is not None and not isinstance(value,str):raise ValueError(f'{where}: enter text, or leave blank')
                        pending.append({'sheet':name,'cell':f'{col}{n}','record':r['key'],'field':s['headers'][j],
                          'before':base,'after':value,'status':'requires-agent-implementation-not-in-numeric-json'})
                elif value!=base and not (value in (None,'') and base in (None,'')):
                    raise ValueError(f'{where}: inherited/reference value changed; tell Agent if this is an intentional rule change')
        if seen!=set(expected):raise ValueError(f'{name}: missing {len(set(expected)-seen)} rows; keep complete records')
    # Ordinary species share one speed. Two prefilled rows must not conceal a stale row.
    speedkeys=[('monsters',str(i),'speedTilesPerSecond',-1) for i in [0,1]]
    if any(k in overrides for k in speedkeys):
        vals=[overrides.get(k,lookup[k][1]['base']) for k in speedkeys]
        if abs(vals[0]-vals[1])>1e-6:raise ValueError('怪物设计: 大爷/大妈共享移速，请同时填相同速度，或同时留空继承')
    # Body and linked shield stay consistent when body HP changes.
    for m in snapshot['data']['monsters']:
        key=('monsters',str(m['id']),'maxHp',-1);ratio=m.get('shieldToBodyHealthRatio',0)
        shieldkey=('monsters',str(m['id']),'shieldHp',-1)
        if key in overrides and ratio and shieldkey in lookup:
            lookup[shieldkey][0]['L']=(overrides[key]*ratio,False)
            locations[shieldkey]={**locations[key],'reason':'linked shield follows body HP'}
    return virtual,{'schema':'designer-v1','planning_snapshot_sha256':sha(planning),'pending_implementation':pending,
      'numericLocations':locations,'upgradePolicy':'inherit-core-except-explicit-recipe-changes'}
