"""Capture local bundled balance inputs and C# numeric allowlists; never edits Unity."""
import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path

SECTIONS = {"WeaponFields": ("weapons", "武器数值"), "MonsterFields": ("monsters", "怪物数值"),
            "AiFields": ("ai", "AI强度"), "AiProgressionFields": ("aiProgression", "AI成长"),
            "RuleFields": ("rules", "经济与规则"), "WaveFields": ("waves", "波次节奏")}
RETIRED = {"rankCombat.baseHealthMultiplierByMajorRank", "rankCombat.bossHealthMultiplierByMajorRank",
           "trialMatch.bossHealthGrowth.accelerateAfterDisplayedWave", "trialMatch.bossHealthGrowth.baseHealthRatioPerWaveStep"}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def get_path(obj, key):
    for part in key.split('.'):
        if not isinstance(obj, dict) or part not in obj:
            return None
        obj = obj[part]
    return obj

LABELS = {"damage":"伤害", "attacksPerSecond":"配置攻击频率", "price":"价格", "damagePerLevel":"每级伤害增量",
          "ratePerLevel":"每级频率增量", "rangeTiles":"射程", "maxTargets":"最大目标数", "maxHp":"基础生命",
          "speedTilesPerSecond":"配置移速", "shieldHp":"护盾生命", "killGold":"击败金币", "thinkSeconds":"思考间隔",
          "firstActionDelaySeconds":"首次行动延迟", "damageMultiplier":"伤害倍率", "incomeMultiplier":"收入倍率",
          "experienceRequirementMultiplier":"经验需求倍率", "maxWeapons":"总武器上限", "maxAdvancedWeapons":"高级武器名额",
          "maxAdvancedLevel":"高级武器等级上限", "resistanceSeconds":"抵抗时长", "componentUpgradeLevel":"组件等级",
          "skillCardSlots":"技能卡槽", "mechanicsAware":"机制感知开关", "count":"生成数量", "spawnIntervalSeconds":"生成间隔"}

def unit(field):
    low = field.lower()
    if 'tilespersecond' in low: return '格/秒（配置）'
    if 'seconds' in low or field == 'thinkSeconds': return '秒'
    if 'tiles' in low: return '格'
    if 'attackspersecond' in low or field == 'ratePerLevel': return '次/秒（配置）'
    if any(x in low for x in ['ratio','multiplier','chance','rate']): return '比例/倍率，见字段说明'
    return '数值，见字段说明'

def capture(project, out):
    project = Path(project).resolve()
    files = {"weapons":"Assets/Grocery/Data/weapon.json", "monsters":"Assets/Grocery/Data/enemy.json",
             "rules":"Assets/Grocery/Data/game_rules.json", "recipes":"Assets/Grocery/Data/recipe.json",
             "parser":"Assets/Grocery/Domain/BattleBalanceConfig.cs", "ai_code":"Assets/Grocery/Domain/AiDifficulty.cs",
             "rank_code":"Assets/Grocery/Domain/RankCombatRules.cs",
             "asset":"Assets/Grocery/Settings/GameAssets.asset"}
    asset = (project / files['asset']).read_text(encoding='utf-8-sig')
    for name, asset_key in [('weapons','weapons'),('monsters','enemies'),('rules','rules'),('recipes','recipes')]:
        meta = Path(str(project / files[name]) + '.meta').read_text(encoding='utf-8-sig')
        guid = re.search(r'^guid: ([0-9a-f]+)', meta, re.M).group(1)
        if not re.search(rf'^  {asset_key}: .*guid: {guid}', asset, re.M):
            raise ValueError(f'GameAssets reference changed: {name}; inspect actual binding before capture')
    data = {k:json.loads((project/files[k]).read_text(encoding='utf-8-sig')) for k in ['weapons','monsters','rules','recipes']}
    code = (project/files['parser']).read_text(encoding='utf-8-sig')
    specs, rows, missing = {}, [], []
    for dictionary, (section, sheet) in SECTIONS.items():
        match = re.search(rf'\b{dictionary}=.*?\{{(.*?)\n        \}};', code, re.S)
        if not match: raise ValueError(f'Unsupported parser layout: {dictionary}')
        entries = re.findall(r'\{"([^"]+)",new Field\(([^)]+)\)\}', match.group(1))
        if not entries: raise ValueError(f'No supported fields: {dictionary}')
        specs[section] = {}
        for field, args in entries:
            if field in RETIRED: continue
            parts = [x.strip() for x in args.split(',')]
            def number(x):
                if x == 'int.MaxValue': return 2147483647
                if x == 'RankCombatRules.EarliestBossWave':
                    return int(re.search(r'const int EarliestBossWave=(\d+)',(project/files['rank_code']).read_text(encoding='utf-8-sig')).group(1))
                return float(x)
            spec = {'min':number(parts[0]),'max':number(parts[1]),'integer':len(parts)>2 and parts[2]=='true',
                    'length':int(parts[3]) if len(parts)>3 else 0}
            specs[section][field] = spec
        if section in ['weapons','monsters']: records = [(str(x['id']),x,x.get('txt','')) for x in data[section]]
        elif section == 'rules': records = [('global',data['rules'],'全局规则')]
        else:
            path = {'ai':'opponentAi.majorRanks','aiProgression':'opponentAi.componentProgression','waves':'trialMatch.waves'}[section]
            array = get_path(data['rules'],path)
            if not isinstance(array,list): raise ValueError(f'Missing baseline array: {path}')
            records = [(str(i),x,('大段位 '+str(i)) if section!='waves' else ('配置波次索引 '+str(i))) for i,x in enumerate(array)]
        for record_id, record, name in records:
            for field, spec in specs[section].items():
                value = get_path(record,field)
                if value is None:
                    missing.append(f'{section}/{record_id}/{field}')
                    continue
                values = value if spec['length'] else [value]
                if spec['length'] and (not isinstance(values,list) or len(values)!=spec['length']):
                    raise ValueError(f'Unexpected array length: {section}/{record_id}/{field}')
                for i,v in enumerate(values):
                    if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f'Non-numeric baseline: {field}')
                    index = i if spec['length'] else -1
                    rows.append({'section':section,'sheet':sheet,'id':record_id,'name':name,'field':field,'index':index,
                                 'label':LABELS.get(field,field),'unit':unit(field),'base':v,**spec})
    result = {'schema':1,'captured_at':date.today().isoformat(),'source_project':str(project),'authority':'bundled-local-not-live',
              'files':{k:{'path':v,'sha256':digest(project/v)} for k,v in files.items()},
              'data':data,'specs':specs,'rows':rows,'missing_optional_fields':missing,
              'notes':['PM Excel is design intent; this snapshot is locally bundled data, not PM reconciliation or live configuration.',
                       'Missing optional fields are not invented. Recapture after adding supported client fields.']}
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'snapshot':str(out),'numeric_rows':len(rows),'weapons':len(data['weapons']),'monsters':len(data['monsters']),
                      'ai':len(get_path(data['rules'],'opponentAi.majorRanks'))},ensure_ascii=False))

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',required=True)
    p.add_argument('--out',required=True)
    a=p.parse_args()
    capture(a.project,a.out)
