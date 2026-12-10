"""Read manual XLSX overrides and export a local Grocery balance candidate. No Unity/backend writes."""
import argparse
import copy
import hashlib
import json
import math
import posixpath
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
    'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
HEADERS=['分类','固定ID','名称','字段','数组下标','单位','最小值','最大值','整数','包内基准','手填覆盖','有效值','输入检查','说明']
SECTION_LABELS={'weapons':'武器与组件','monsters':'怪物与首领','ai':'电脑对手强度','aiProgression':'电脑对手成长','rules':'全局规则','waves':'波次配置'}

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_xlsx(path):
    """Return {sheet:{row:{column:(typed_value,has_formula)}}}; ignore cached formula values."""
    result={}
    with zipfile.ZipFile(path) as z:
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            root=ET.fromstring(z.read('xl/sharedStrings.xml'))
            shared=[''.join(n.itertext()) if n.tag.endswith('}t') else ''.join(t.text or '' for t in n.findall('.//s:t',NS)) for n in root]
        rels={x.attrib['Id']:x.attrib['Target'] for x in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('s:sheets/s:sheet',NS):
            target=rels[sheet.attrib['{'+NS['r']+'}id']]
            part=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
            rows={}
            for row in ET.fromstring(z.read(part)).findall('s:sheetData/s:row',NS):
                cells={}
                for cell in row.findall('s:c',NS):
                    col=''.join(c for c in cell.attrib['r'] if c.isalpha())
                    typ=cell.attrib.get('t')
                    raw=cell.find('s:v',NS)
                    value=raw.text if raw is not None else None
                    if typ=='s' and value is not None: value=shared[int(value)]
                    elif typ=='inlineStr': value=''.join(t.text or '' for t in cell.findall('.//s:t',NS))
                    elif typ=='b': value=value=='1'
                    elif value is not None and typ not in ['str','e']:
                        value=float(value)
                        if math.isfinite(value) and value.is_integer(): value=int(value)
                    cells[col]=(value,cell.find('s:f',NS) is not None)
                rows[int(row.attrib['r'])]=cells
            result[sheet.attrib['name']]=rows
    return result

def get(obj,path):
    for key in path.split('.'):
        if not isinstance(obj,dict) or key not in obj: return None
        obj=obj[key]
    return obj

def put(obj,path,value):
    keys=path.split('.')
    for key in keys[:-1]: obj=obj.setdefault(key,{})
    obj[keys[-1]]=value

def numeric(value,where):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ValueError(f'{where}: expected a finite numeric input, not formula/text/boolean')
    return value

def export(workbook,baseline,revision,out,project=None,replace=False,planning=None):
    snapshot=json.loads(Path(baseline).read_text(encoding='utf-8-sig'))
    # Accept both legacy machine labels and the Chinese display workbook. IDs and
    # array indices remain stable; localized labels never become payload keys.
    labels=json.loads((Path(__file__).resolve().parents[1]/'assets/balance-labels.zh.json').read_text(encoding='utf-8-sig'))
    section_aliases={v:k for k,v in SECTION_LABELS.items()}
    field_aliases={}
    for spec in snapshot['rows']:
        field=spec['field']
        if field not in labels: raise ValueError(f'Missing Chinese field definition: {field}')
        alias=(spec['section'],labels[field][0])
        if alias in field_aliases and field_aliases[alias]!=field: raise ValueError(f'Ambiguous Chinese field: {alias}')
        field_aliases[alias]=field
    if not 1<=revision<=2147483647: raise ValueError('revision outside client integer range')
    if project:
        for item in snapshot['files'].values():
            source=Path(project)/item['path']
            if not source.is_file() or sha(source)!=item['sha256']:
                raise ValueError(f'Baseline source changed: {source}; reconcile and regenerate snapshot/workbook')
    out=Path(out)
    report_path=out.with_suffix('.report.json')
    protected={Path(workbook).resolve(),Path(baseline).resolve()}
    protected.add((Path(planning) if planning else Path(baseline).parent/'planning.snapshot.json').resolve())
    if out.resolve() in protected or report_path.resolve() in protected:
        raise ValueError('Output must not overwrite workbook or baseline input')
    if not replace and (out.exists() or report_path.exists()): raise ValueError('Output already exists; choose new path or --replace')
    sheets=read_xlsx(workbook)
    planning_info=None
    if '武器设计' in sheets:
        from planning_workbook import adapt
        sheets,planning_info=adapt(sheets,snapshot,baseline,planning,project)
    expected={(r['section'],r['id'],r['field'],r['index']):r for r in snapshot['rows']}
    seen=set(); changes=[]; overrides={}
    for sheet_name in dict.fromkeys(r['sheet'] for r in snapshot['rows']):
        if sheet_name not in sheets: raise ValueError(f'Missing numeric worksheet: {sheet_name}')
        rows=sheets[sheet_name]
        for i,label in enumerate(HEADERS,2):
            col=chr(64+i)
            if rows.get(7,{}).get(col,(None,))[0]!=label: raise ValueError(f'{sheet_name}!{col}7: table header changed')
        for number,cells in rows.items():
            if number<8: continue
            def val(col): return cells.get(col,(None,False))[0]
            if all(val(c) in [None,''] for c in ['B','C','E','F','K','L']): continue
            where=f'{sheet_name}!L{number}'
            for c in ['B','C','E','F','H','I','J','K','L']:
                if cells.get(c,(None,False))[1]: raise ValueError(f'{sheet_name}!{c}{number}: formulas not allowed in source/input fields')
            index=numeric(val('F'),where)
            if index!=int(index): raise ValueError(f'{where}: invalid array index')
            section=section_aliases.get(str(val('B')),str(val('B')))
            field=field_aliases.get((section,str(val('E'))),str(val('E')))
            key=(section,str(val('C')),field,int(index))
            if key not in expected or expected[key]['sheet']!=sheet_name: raise ValueError(f'{where}: unknown content key {key}')
            if key in seen: raise ValueError(f'{where}: duplicate content key {key}')
            seen.add(key); spec=expected[key]
            for col,field in [('H','min'),('I','max'),('K','base')]:
                stored=numeric(val(col),where)
                # Excel/WPS save numeric cells with 15 significant decimal digits.
                # Accept only that exact serialization of K; snapshot stays authoritative.
                rounded_base=field=='base' and stored==float(format(spec[field],'.15g'))
                if stored!=spec[field] and not rounded_base: raise ValueError(f'{where}: immutable {field} changed; edit L only')
            if val('J')!=('是' if spec['integer'] else '否'): raise ValueError(f'{where}: integer definition changed')
            override=val('L')
            if override in [None,''] and not isinstance(override,bool): continue
            value=numeric(override,where)
            if value<spec['min'] or value>spec['max']: raise ValueError(f'{where}: {value} outside [{spec["min"]},{spec["max"]}]')
            if spec['integer'] and value!=int(value): raise ValueError(f'{where}: expected integer')
            if spec['integer']: value=int(value)
            if value!=spec['base']:
                overrides[key]=value
                changes.append({'sheet':sheet_name,'cell':f'L{number}','section':key[0],'id':key[1],
                                'field':key[2],'index':key[3],'before':spec['base'],'after':value})
    if seen!=set(expected): raise ValueError(f'Missing {len(set(expected)-seen)} baseline rows; regenerate rather than delete')
    candidate={'schema':1,'revision':revision,'contentVersion':1,'enabled':True,
               **{k:{} for k in ['weapons','monsters','rules','ai','aiProgression','waves']}}
    groups={}
    for (section,record_id,field,index),value in overrides.items():
        if index<0: final=value
        else:
            group=(section,record_id,field)
            if group not in groups:
                groups[group]=[r['base'] for r in sorted(snapshot['rows'],key=lambda r:r['index'])
                               if (r['section'],r['id'],r['field'])==group]
            groups[group][index]=value
            final=groups[group]
        target=candidate[section] if section=='rules' else candidate[section].setdefault(record_id,{})
        target[field]=final
    dependencies=[]
    pressure_keys=['rankCombat.pressureStartDisplayedWave','rankCombat.pressureInitialRate','rankCombat.pressureRateStep']
    gate='rankCombat.pressureAccelerationStartDisplayedWave'
    if any(k in candidate['rules'] for k in pressure_keys) and gate not in candidate['rules']:
        value=get(snapshot['data']['rules'],gate)
        if value is not None:
            candidate['rules'][gate]=value
            dependencies.append({'field':gate,'value':value,'reason':'Preserve staged pressure compatibility semantics'})
    effective=copy.deepcopy(snapshot['data'])
    for section in ['weapons','monsters','ai','aiProgression','rules','waves']:
        for record_id,patch in ( [('global',candidate[section])] if section=='rules' else candidate[section].items() ):
            if section in ['weapons','monsters']: row=next(r for r in effective[section] if str(r['id'])==record_id)
            elif section=='rules': row=effective['rules']
            else: row=get(effective['rules'],{'ai':'opponentAi.majorRanks','aiProgression':'opponentAi.componentProgression','waves':'trialMatch.waves'}[section])[int(record_id)]
            for field,value in patch.items(): put(row,field,value)
    warnings=[]
    speeds=[candidate['monsters'].get(str(i),{}).get('speedTilesPerSecond') for i in [0,1]]
    if all(x is not None for x in speeds) and abs(speeds[0]-speeds[1])>1e-6: raise ValueError('Ordinary monster 0/1 share one speed; overrides conflict')
    if any(x is not None for x in speeds): warnings.append('Ordinary monster speed override applies to both IDs 0 and 1 in the client.')
    for monster in effective['monsters']:
        patch=candidate['monsters'].get(str(monster['id']),{})
        ratio=monster.get('shieldToBodyHealthRatio',0)
        if ratio>0 and any(k in patch for k in ['maxHp','shieldHp','shieldToBodyHealthRatio']):
            if 'shieldHp' in patch and abs(patch['shieldHp']-monster['maxHp']*ratio)>1e-6:
                raise ValueError(f'Monster {monster["id"]}: explicit shield conflicts with body HP * ratio')
    ai=effective['rules']['opponentAi']; profiles=ai['majorRanks']; progression=ai.get('componentProgression')
    previous=None
    for rank in range(45):
        major=rank//5; row=profiles[major]; nxt=profiles[min(8,major+1)]; fraction=(rank%5)/5
        def blend(key,default=0):
            start=row.get(key,default)
            return start+(nxt.get(key,start)-start)*fraction
        p=progression[major] if progression else {}
        current={'think':blend('thinkSeconds'),'delay':blend('firstActionDelaySeconds',ai['firstActionDelaySeconds']),
                 'damage':blend('damageMultiplier'),'income':blend('incomeMultiplier'),
                 'experience':p.get('experienceRequirementMultiplier',blend('experienceRequirementMultiplier')),
                 'weapons':math.floor(blend('maxWeapons')+0.0001),
                 'advanced':p.get('maxAdvancedWeapons',math.floor(blend('maxAdvancedWeapons')+0.0001)),
                 'level':p.get('maxAdvancedLevel',math.floor(blend('maxAdvancedLevel')+0.0001)),
                 'component':p.get('componentUpgradeLevel',1),
                 'resistance':row['resistanceSeconds']+(rank%5)*ai['subrankExtraSeconds']}
        if not (current['think']>=1 and current['delay']>=0 and 0<current['damage']<=1 and 0<current['income']<=1 and current['experience']>=1
                and 1<=current['weapons']<=20 and 0<=current['advanced']<=current['weapons'] and 1<=current['level']<=5
                and current['resistance']>=ai['fatigueWindowSeconds']):
            raise ValueError(f'AI rank {rank}: effective limits/fatigue window invalid')
        if previous:
            if any(current[k]>previous[k]+1e-6 for k in ['think','delay','experience']) or any(current[k]<previous[k]-1e-6 for k in ['damage','income','weapons','advanced','level','component','resistance']):
                raise ValueError(f'AI rank {rank}: strength decreases across rank interpolation')
        previous=current
    for change in changes:
        if change['section']=='ai' and progression and change['field'] in progression[int(change['id'])]:
            warnings.append(f'AI {change["id"]}/{change["field"]} is masked by aiProgression; edit AI成长 for the effective setting.')
    canonical=json.dumps(candidate,ensure_ascii=False,indent=2,allow_nan=False)
    if len(canonical)>120000: raise ValueError('Candidate exceeds client maximum characters')
    report={'status':'offline-validated-not-unity-or-live','workbook_sha256':sha(workbook),'snapshot_sha256':sha(baseline),
            'source_hashes_checked':bool(project),'revision':revision,'changed_cells':len(changes),'changes':changes,
            'compatibility_dependencies':dependencies,'warnings':warnings,
            'remaining_checks':['BattleBalanceConfig.Parse and complete Catalog for all 45 ranks and maps',
                                'Unity new-match effective values and target-device play', 'Live environment readback only if publishing is authorized']}
    if planning_info:
        locations=planning_info.pop('numericLocations')
        for change in changes:
            origin=locations.get((change['section'],change['id'],change['field'],change['index']))
            if origin:change.update(origin)
        report['planning']=planning_info
        if planning_info['pending_implementation']:
            report['status']='numeric-validated-design-changes-pending-implementation'
            warnings.append(f"{len(planning_info['pending_implementation'])} 项名称/机制/配方/素材修改已记入报告，未进入数值JSON，需Agent实施与运行验证。")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(canonical,encoding='utf-8')
    report['candidate_sha256']=sha(out)
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'candidate':str(out),'report':str(report_path),'changed_cells':len(changes),'warnings':warnings},ensure_ascii=False))
    return candidate,report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbook'); parser.add_argument('--baseline',required=True)
    parser.add_argument('--revision',required=True,type=int); parser.add_argument('--out',required=True)
    parser.add_argument('--project'); parser.add_argument('--replace',action='store_true')
    parser.add_argument('--planning',help='Matching planning snapshot; defaults beside baseline')
    a=parser.parse_args()
    try: export(a.workbook,a.baseline,a.revision,a.out,a.project,a.replace,a.planning)
    except (ValueError,KeyError,OSError,zipfile.BadZipFile,ET.ParseError) as e:
        print(f'REJECTED: {e}',file=sys.stderr); sys.exit(2)
