"""Capture a compact designer workbook schema from a verified Grocery baseline and PM notes."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from export_balance import read_xlsx

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def capture(project,baseline,pm,out):
    project=Path(project);baseline=Path(baseline);out=Path(out)
    if out.exists():raise ValueError('Output exists; choose a new snapshot path')
    snap=json.loads(baseline.read_text(encoding='utf-8-sig'))
    for entry in snap['files'].values():
        if sha(project/entry['path'])!=entry['sha256']:raise ValueError('Source drift: '+entry['path'])
    # These display conversions are intentionally tied to the inspected runtime family.
    # Refuse a changed implementation instead of recapturing a plausible but wrong rate.
    contracts={
      'Assets/Grocery/Domain/Catalog.cs':['(d.Rate+d.RatePerLevel*(p.Level-1))*CombatTempo','if(p.Id==9)rate*=SweeperSlash.RateMultiplier','MoveSpeed=(e.Value<float?>("speedTilesPerSecond")'],
      'Assets/Grocery/Domain/AttackTiming.cs':['RateMultiplier=5f/6f'],
      'Assets/Grocery/Domain/Session.cs':['s.Stock-(e.IsBoss?2:1)'],
      'Assets/Grocery/Domain/Session.MonsterContent.cs':['kind == 2 || kind == 4 || kind >= Tramp && kind <= BatteryRecycler']}
    for file,markers in contracts.items():
        code=(project/file).read_text(encoding='utf-8-sig')
        if any(marker not in code for marker in markers):raise ValueError('Runtime conversion changed; inspect and update planner: '+file)
    book=read_xlsx(pm);data=snap['data'];rules=data['rules'];tempo=rules['combat']['tempo']
    weapons={w['id']:w for w in data['weapons']}
    def text(c,col):return str(c.get(col,('',))[0] or '').strip()
    def idnotes(sheet,col):
        result={}
        for n,c in book[sheet].items():
            val=c.get(col,(None,))[0]
            if n>1 and isinstance(val,(int,float)) and int(val)==val:result.setdefault(int(val),(n,c))
        return result
    weapon_notes=idnotes('攻击物件','N');monster_notes=idnotes('怪物设计','K')
    sections=[]
    def section(name,title,headers,widths,note):
        s={'name':name,'title':title,'headers':headers,'widths':widths,'note':note,'rows':[]};sections.append(s);return s
    def row(s,key,values,bindings=None,editable=()):
        s['rows'].append({'key':str(key),'values':values,'bindings':bindings or {},'editable':list(editable)})
    specs={(r['section'],r['id'],r['field']):r for r in snap['rows'] if r['index']==-1}
    def binding(section,record,field,scale=1):
        return {'section':section,'id':str(record),'field':field,'scale':scale} if (section,str(record),field) in specs else None
    def binding_map(pairs):return {k:v for k,v in pairs.items() if v}
    basic=rules['upgrade']['basicQualityUnits'];copies=[basic[i+1]//basic[i] for i in range(4)]
    thresholds=rules['upgrade']['fusedExperienceThresholds']
    upgrade_text={'basic':'同名同品质累积材料，最高5品质；见升级规则',
      'advanced':'击杀/助攻累计经验；同名合并经验，最高Lv5',
      'ultimate':'同名同级2合1升级，最高Lv5','component':'局外升级沿用母版','support':'沿用母版辅助规则'}
    wsh=section('武器设计','武器数值与机制',['编号','母版名称','新名称','攻击方式','1级伤害','1级攻速\n次/秒','金币','射程\n格','机制说明','升级规则','特效参考与修改需求'],[8,23,22,27,13,14,10,11,62,40,48],
      '直接改数值；新名称未定留空。攻速为Catalog基础频率，连发/持续伤害见机制，升级方式继承。')
    for wid,w in sorted(weapons.items()):
        n,c=weapon_notes.get(wid,(None,{}))
        factor=tempo*(5/6 if wid==9 else 1)
        rate=(w.get('attacksPerSecond') or 0)*factor
        mech='；'.join(x for x in [text(c,'G'),text(c,'M')] if x)
        if not mech:mech=w.get('role','沿用母版对应逻辑')
        if w.get('burst'):
            burst=w['burst'];mech+=f"；每轮{burst.get('shots',1)}发，攻速按发数计；配置发间隔{burst.get('shotGapSeconds',0):g}秒，随战斗节奏换算"
        if wid==9:mech+='；每轮2次接触，各为面板伤害60%；攻速按轮计'
        if wid==27:mech+='；普通怪秒杀，Boss按血条比例及等级追加伤害；Lv2起频率另乘30/28，实际触发由源码核对'
        if w['kind'] not in ['component','support']:
            mech+=f"；每级伤害+{w.get('damagePerLevel',2):g}，配置频率每级+{w.get('ratePerLevel',0):g}"
        bindings=binding_map({'F':binding('weapons',wid,'damage'),'G':binding('weapons',wid,'attacksPerSecond',factor),
          'H':binding('weapons',wid,'price'),'I':binding('weapons',wid,'rangeTiles')})
        effect=text(c,'J')
        effect={'shock wave':'声波扩散','dash wind':'定向风效'}.get(effect,effect)
        values=[wid+1,w['txt'],None,w.get('role','组件/辅助'),(w.get('damage') or 0),round(rate,10),w.get('price',0),(w.get('rangeTiles') or 0),mech,upgrade_text[w['kind']],effect or None]
        row(wsh,wid,values,bindings,['D','J','L'])
    msh=section('怪物设计','怪物数值与机制',['编号','母版名称','新名称','基础生命','基础移速\n格/秒','基础护盾','击败金币','终点扣血','机制说明','成长规则','素材与特效需求'],[8,24,22,14,15,14,13,13,70,42,45],
      '填写基础值，波次/段位成长继承。普通怪移速共享；购物车护盾随本体生命联动，不独立调护盾。')
    for m in data['monsters']:
        mid=m['id'];n,c=monster_notes.get(mid,(None,{}));factor=tempo if mid<2 else 1
        shield=m.get('shieldHp',0);ratio=m.get('shieldToBodyHealthRatio',0)
        bindings=binding_map({'E':binding('monsters',mid,'maxHp'),'F':binding('monsters',mid,'speedTilesPerSecond',factor),
          'G':None if ratio else binding('monsters',mid,'shieldHp'),'H':binding('monsters',mid,'killGold')})
        mech=text(c,'G') or m.get('kind','沿用母版')
        growth='按母版波次、段位与累计压力增长'
        if ratio:growth+=f'；护盾=本体生命×{ratio:g}'
        goal_damage=2 if mid==2 or mid>=4 else 1 # Session + MonsterContent.IsBossKind.
        row(msh,mid,[mid+1,m['txt'],None,m['maxHp'],round(m.get('speedTilesPerSecond',0)*factor,10),shield,m.get('killGold',0),goal_damage,mech,growth,None],bindings,['D','J','L'])
    ash=section('AI强度','电脑对手强度',['大段编号','母版段位','操作间隔\n秒','伤害倍率','收入倍率','武器名额','高级名额','高级等级','经验需求倍率','继承的成长与机制'],[11,28,14,13,13,13,13,13,17,67],
      '一大段一行，直接填倍率或间隔。小段插值、组件/卡槽成长和疲劳规则继承，不重新设计。')
    for i,a in enumerate(rules['opponentAi']['majorRanks']):
        p=rules['opponentAi']['componentProgression'][i]
        fields=['thinkSeconds','damageMultiplier','incomeMultiplier','maxWeapons','maxAdvancedWeapons','maxAdvancedLevel','experienceRequirementMultiplier']
        binds={};vals=[]
        for j,f in enumerate(fields):
            source='aiProgression' if f in p else 'ai';vals.append(p.get(f,a[f]));binds[chr(68+j)]=binding(source,i,f)
        row(ash,i,[i+1,f'第{i+1}大段',*vals,f"组件Lv{p.get('componentUpgradeLevel',1)}；卡槽{a.get('skillCardSlots',0)}；首次延迟{a.get('firstActionDelaySeconds',0):g}秒；疲劳节点{a['resistanceSeconds']:g}秒"],binding_map(binds))
    rsh=section('合成配方','合成配方调整',['配方编号','母版成品','现有配方','新配方（留空沿用）','实施说明'],[12,27,66,66,50],
      '只在需要时填写新配方。可写本表名称；Agent核对ID、材料等级与引用后实施，改表不自动改游戏。')
    recipe_results=set()
    for i,r in enumerate(data['recipes']):
        name=lambda k:weapons[r[k]]['txt']
        row(rsh,f'json-{i}',[i+1,name('resultItemId'),name('baseItemId')+' + '+name('componentItemId'),None,'组件合成；等级与经验继承逻辑不变'],editable=['E'])
        recipe_results.add(r['resultItemId'])
    for wid,w in sorted(weapons.items()):
        if w['kind']=='ultimate' or wid==25:
            _,c=weapon_notes.get(wid,(None,{}));current=text(c,'H')
            if not current:current='按母版代码配方，Agent接入时定位材料'
            row(rsh,f'code-{wid}',[len(rsh['rows'])+1,w['txt'],current,None,'代码合成；指定材料等级与经验规则沿用，变更另做源码适配'],editable=['E'])
    ush=section('升级规则','升级与品质默认继承',['规则','沿用Grocery Brawl的内容','处理方式'],[26,112,51],
      '升级体系默认不改；合成材料关系在“合成配方”调整。此页无需手动重填。')
    inherited=[
      ('基础品质','普通、银、铁、金、钻石；同名同品质累积材料，余量保留。','固定继承'),
      ('品质材料门槛','当前包内累计单位：'+ '/'.join(map(str,basic))+'；相邻品质份数：'+'/'.join(map(str,copies))+'。','源码优先，旧PM的2/3/4/5不作当前事实'),
      ('高级武器升级','击杀/助攻每次经验沿用；Lv1→5所需经验：'+'/'.join(map(str,thresholds))+'。','固定继承'),
      ('高级同名合并',f"累计双方经验及余量，额外+{rules['upgrade']['fusedMergeBonusExperience']}经验；材料折扣沿用。",'固定继承'),
      ('基础合成高级','等级由基础品质及投入金币占比换算经验；不统一强制重置Lv1。','仅材料对应关系可调整'),
      ('神器获得与升级','指定两件Lv5高级武器合成神器Lv1；同名同级2合1，最高Lv5。','合成配方可改；升级方式继承'),
      ('每件武器成长','各武器damagePerLevel/ratePerLevel和特殊成长分支保留。','默认只调1级值'),
      ('攻速口径',f'表内攻速=配置频率×{tempo:g}；旋转扫地机另乘5/6。连发发数、持续跳伤和动画帧不当同一指标。','导出器换算；不改变全局节奏'),
      ('普通怪移速','大爷/大妈共享基础速度与波次曲线；两行改值须一致。','保留段位/波次修正'),
      ('经济与波次','开局金币、刷新、奖励、体力、波次与Boss节奏沿用。','普通表不展开；需要时Agent定位技术明细'),
      ('升级与特效时序','升级、品质标识、命中时刻、过热/休息、暂停与存档逻辑保持。','特效只换表现，逻辑不变'),
      ('来源','数值来自所选包内快照；机制文字参考PM，实际行为由源码/新局核对，未核对线上。','非线上或设备验收')]
    for i,v in enumerate(inherited):row(ush,i,list(v))
    tsh=section('主题素材','主题与素材填写',['项目','母版内容','新名称/主题','新素材路径','特效/风格要求','进度与备注'],[22,34,32,53,55,40],
      '未确认的新主题和名称留空。武器/怪物名称在各自页填写；全量文件清单另见素材替换清单.csv。')
    for i,(a,b) in enumerate([('游戏主题','Grocery Brawl 母版'),('游戏名称','Grocery Brawl'),('地图背景','现有地图及道路部署格'),('保护主体','现有终点保护目标'),('UI与按钮','现有页面与状态'),('图标与品牌','应用图标、Logo、启动与商店图'),('音效','发射、命中、升级、合成、胜负'),('背景音乐','现有场景音乐'),('字体与文案','母版全部语言及字体覆盖'),('通用特效','升级、合成、奖励、受击与死亡'),('美术风格','沿用玩法的视角与辨识要求'),('素材授权','逐项核对免费商用许可')]):
        row(tsh,i,[a,b,None,None,None,None],editable=['D','E','F','G'])
    files=['Assets/Grocery/Domain/Catalog.cs','Assets/Grocery/Domain/AttackTiming.cs','Assets/Grocery/Domain/QualityRules.cs','Assets/Grocery/Domain/EquipmentRules.cs','Assets/Grocery/Domain/Session.cs','Assets/Grocery/Domain/Session.MonsterContent.cs']
    result={'schema':1,'baselineSha256':sha(baseline),'authority':'bundled-not-live','sourceFiles':[{ 'path':p,'sha256':sha(project/p)} for p in files],
      'pm':{'path':str(Path(pm).name),'sha256':sha(pm),'authority':'design-notes-not-numeric-authority'},'sections':sections}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'out':str(out),'sheets':{s['name']:len(s['rows']) for s in sections}},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['project','baseline','pm','out']:p.add_argument('--'+k,required=True)
    a=p.parse_args()
    try:capture(a.project,a.baseline,a.pm,a.out)
    except (ValueError,OSError,KeyError) as e:p.exit(2,f'REJECTED: {e}\n')
