"""Read-only inventory of theme asset candidates. No Unity or source mutations."""
import argparse
import collections
import csv
import hashlib
import json
import re
import struct
import subprocess
from datetime import date
from pathlib import Path

CATEGORIES={'Weapons':'武器与组件','Monsters':'怪物与首领','Equipment':'装备','Maps':'地图与地块',
            'Objectives':'保护主体','Interface':'界面与品牌','VFX':'特效','Audio':'音频','Fonts':'字体','ContentStaging':'内容暂存'}
EXTENSIONS={'.png','.jpg','.jpeg','.tga','.psd','.svg','.wav','.mp3','.ogg','.ttf','.otf','.asset','.prefab','.mat','.anim','.controller','.shader','.json','.csv'}
WORDS={'icon':'图标','attack':'攻击','idle':'待机','walk':'行走','hit':'受击或命中','death':'死亡','impact':'命中效果','beam':'光束',
       'projectile':'弹体','sweep':'挥扫','rest':'休息','poses':'动作姿态','body':'本体','portrait':'头像','shield':'护盾','armored':'护甲阶段',
       'unarmored':'破甲阶段','spawn':'登场','summon':'召唤','trail':'拖尾','background':'背景','backdrop':'背景','tile':'地块',
       'button':'按钮','logo':'标志','splash':'启动图','font':'字体','music':'音乐','loop':'循环','victory':'胜利','defeat':'失败'}
WORDS.update({'mechanism':'攻击机构','cast':'施法','reaction':'反应动作','armor':'护甲','break':'破裂','crack':'裂纹','scan':'扫描','discharge':'放电',
              'coin':'金币','gem':'宝石','purchase':'购买','refresh':'刷新','merge':'合成','recycle':'回收','placement':'放置','error':'错误',
              'danger':'危险','warning':'预警','draw':'平局','reward':'奖励','click':'点击','back':'返回','wave':'波次','promotion':'晋升',
              'swallow':'吞入','digest':'消化','release':'释放','motion':'动作','beam':'光束','charge':'蓄能','fissure':'裂隙'})
# These aliases identify existing content, never rename Unity files or gameplay IDs.
ITEM_ALIASES={'hydraulic':31,'hydraulicbastion':31,'sorter':32,'PriceGun':0,'megaphone':1,'fan':2,'broom':3,'battery':5,'ice_pack':6,
              'burst_label_machine':7,'broadcast_station':8,'sweeper':9,'cooling_fan':10,'CoinThrower':11,'ArmorCoinGun':12,
              'CleaningSprayer':13,'PressureFoamer':14,'CoinRoll':15,'PressurePump':16,'LaserCheckout':17,'DeepFreezer':18,
              'TomatoThrower':19,'ChainScanner':20,'PressureTomatoCannon':21,'LuckyCat':22}
CSV_HEADERS=['资源槽位','分类','中文名称与用途','原资源路径','原规格','引用证据','替换约束','新资源路径','授权来源','制作状态','运行验收','原资源SHA256']

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def capture(project, baseline, out, csv_out=None, replace=False):
    project=Path(project).resolve()
    if not (project/'Assets/UI').is_dir(): raise ValueError('Expected Assets/UI under the selected Unity project')
    out=Path(out).resolve()
    targets=[out]+([Path(csv_out).resolve()] if csv_out else [])
    if len(set(targets))!=len(targets) or Path(baseline).resolve() in targets: raise ValueError('Outputs must differ from each other and the baseline input')
    if not replace and any(p.exists() for p in targets): raise ValueError('Choose new output paths; existing inventory and manual progress are preserved. Use --replace only for explicitly disposable results.')
    if out.is_relative_to(project): raise ValueError('Write inventory outside the source project')
    if csv_out and Path(csv_out).resolve().is_relative_to(project): raise ValueError('Write CSV outside the source project')
    data=json.loads(Path(baseline).read_text(encoding='utf-8-sig'))
    item_names={int(x['id']):x.get('txt','道具') for x in data['data']['weapons']}
    monster_names={x['key']:x.get('txt','怪物') for x in data['data']['monsters']}
    refs=collections.defaultdict(set)
    hints=collections.defaultdict(set)
    # Serialized references prove a binding exists; they do not prove build or screen reachability.
    reference_roots=[project/'Assets/Grocery',project/'Assets/UI',project/'Assets/Scenes']
    for root in reference_roots:
        if not root.exists(): continue
        for p in sorted(root.rglob('*')):
            if not p.is_file() or p.suffix not in {'.asset','.prefab','.unity','.mat','.anim','.controller'}: continue
            if any(x in p.parts for x in ['Editor','DesignSources~','Retired']): continue
            txt=p.read_text(encoding='utf-8-sig',errors='replace')
            rel=p.relative_to(project).as_posix()
            for g in set(re.findall(r'guid: ([0-9a-f]{32})',txt)): refs[g].add(rel)
            current_item=None;level=None
            for line in txt.splitlines():
                m=re.search(r'\bItemId: (\d+)',line)
                if m: current_item=int(m[1]);level=None
                m=re.search(r'\bLevel: (\d+)',line)
                if m: level=int(m[1])
                g=re.search(r'guid: ([0-9a-f]{32})',line)
                if g and current_item in item_names:
                    hints[g[1]].add(item_names[current_item]+(f'，{level}级' if level else ''))
    rows=[];excluded=collections.Counter()
    roots=[project/'Assets/UI',project/'Assets/Settings/Resources/Localization']
    for root in roots:
        if not root.exists(): continue
        for p in sorted(root.rglob('*')):
            if not p.is_file() or p.suffix.lower() not in EXTENSIONS: continue
            rel=p.relative_to(project).as_posix()
            if any(x in p.parts for x in ['Editor','DesignSources~','Retired']):
                excluded['制作源稿或编辑器及退役目录']+=1;continue
            if 'ContentStaging' in p.parts: excluded['内容暂存']+=1;continue
            if '/Localization/' in rel: category='本地化文案'
            else: category=CATEGORIES.get(p.relative_to(project/'Assets/UI').parts[0],'其他资源')
            meta=Path(str(p)+'.meta')
            mt=meta.read_text(encoding='utf-8-sig',errors='replace') if meta.exists() else ''
            g=re.search(r'^guid: ([0-9a-f]{32})',mt,re.M)
            guid=g[1] if g else None
            raw=p.read_bytes(); lfs=raw.startswith(b'version https://git-lfs.github.com/spec/v1')
            spec='需在Unity核对导入规格'
            if p.suffix.lower()=='.png' and raw[:8]==b'\x89PNG\r\n\x1a\n':
                width,height=struct.unpack('>II',raw[16:24]); spec=f'{width}×{height} 像素'
                sprite_sheet=mt.split('  spriteSheet:',1)[-1] if '  spriteSheet:' in mt else ''
                sprites=len(re.findall(r'^      name:',sprite_sheet,re.M))
                if sprites: spec+=f'，切片项 {sprites}（以导入器为准）'
                ppu=re.search(r'^  spritePixelsToUnits: (.+)$',mt,re.M)
                pivot=re.search(r'^  spritePivot: (.+)$',mt,re.M)
                if ppu:spec+='，每单位像素 '+ppu[1]
                if pivot:spec+='，锚点 '+pivot[1]
            elif lfs: spec='Git LFS指针，需拉取真实文件后测量'
            elif p.suffix.lower() in {'.wav','.mp3','.ogg'}:spec='核对时长、声道、响度、循环点'
            elif p.suffix.lower() in {'.anim','.controller'}:spec='核对动画帧、持续时间、事件和状态转换'
            elif p.suffix.lower()=='.asset':spec='资源库或字体等配置，保留序列化关联'
            name=p.stem
            tokens=re.sub(r'([a-z])([A-Z])',r'\1_\2',name)
            terms=[v for k,v in WORDS.items() if re.search(r'(?:^|[_\-])'+k+r'(?:$|[_\-\d])',tokens,re.I)]
            item=re.search(r'item[_-](\d+)',name,re.I)
            label=item_names.get(int(item[1])) if item else None
            level=re.search(r'(?:^|[_\-])L(\d+)(?:$|[_\-])',name,re.I)
            if label: label+=f'，{level[1]}级' if level else ''
            elif guid and hints[guid]:label=' / '.join(sorted(hints[guid]))
            if not label and category=='怪物与首领':
                label=next((v for k,v in monster_names.items() if name.lower().startswith(k.lower())),None)
            if not label and category=='武器与组件':
                item_id=next((v for k,v in sorted(ITEM_ALIASES.items(),key=lambda kv:-len(kv[0])) if name.lower().startswith(k.lower())),None)
                label=item_names.get(item_id)
            if not label: label=category
            label+='：'+('、'.join(dict.fromkeys(terms)) if terms else {'.anim':'动画片段','.controller':'动画状态机','.asset':'资源配置','.prefab':'预制体','.mat':'材质','.shader':'着色器','.json':'数据或文案','.csv':'文案表'}.get(p.suffix.lower(),'外观资源（具体对象待核对）'))
            bindings=sorted(refs.get(guid,set())) if guid else []
            evidence='序列化引用：'+'；'.join(bindings[:3]) if bindings else ('动态加载候选，需查调用键' if '/Resources/' in rel else '目录候选，是否使用待确认')
            if len(bindings)>3:evidence+=f'；另有{len(bindings)-3}处'
            constraint='保留GUID、切片、锚点和引用，确认本变体需替换后制作'
            if category=='武器与组件' or category=='特效':constraint='保留逻辑命中、发射、持续时间及各等级状态；不从图片推断伤害'
            if category=='地图与地块':constraint='保留道路拓扑、格位、终点和部署合法性'
            if category=='怪物与首领':constraint='核对行走、受击、死亡、护盾破甲及技能阶段'
            if category=='音频':constraint='核对循环、暂停恢复、音量和实际触发事件'
            rows.append({'slot':'asset/'+rel,'category':category,'name':label,'source':rel,'spec':spec,'evidence':evidence,
                         'constraint':constraint,'replacement':None,'license':None,'status':'待确认是否替换','runtime':'未验证',
                         'sha256':sha(p),'metaSha256':sha(meta) if meta.exists() else None,'guid':guid,'serializedRefCount':len(bindings),'lfsPointer':lfs})
    git=lambda *a:subprocess.run(['git','-C',str(project),*a],capture_output=True,text=True,encoding='utf-8',errors='replace').stdout.strip()
    result={'schema':1,'capturedAt':date.today().isoformat(),'authority':'local-worktree-static-inventory-not-runtime-proof',
            'sourceCommit':git('rev-parse','HEAD'),'sourceWorktreeDirty':bool(git('status','--porcelain','--untracked-files=no')),
            'scanRoots':['Assets/UI','Assets/Settings/Resources/Localization'],
            'referenceRoots':['Assets/Grocery','Assets/UI','Assets/Scenes'],'excluded':dict(excluded),
            'counts':dict(collections.Counter(r['category'] for r in rows)), 'rows':rows,
            'limitations':['一个文件可能含多张切片或被多个槽位复用，文件数不是替换完成率分母。',
                          '目录、序列化引用和Resources位置均不证明运行可达，仍需核对代码动态加载及真机画面。',
                          '程序绘制界面、代码特效、商店后台图和源目录之外的资源需另行补查。原素材授权不在此次扫描中判定。']}
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    if csv_out:
        with Path(csv_out).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(CSV_HEADERS)
            for r in rows:w.writerow([r[k] for k in ['slot','category','name','source','spec','evidence','constraint','replacement','license','status','runtime','sha256']])
    print(json.dumps({'files':len(rows),'counts':result['counts'],'excluded':result['excluded'],'output':str(out)},ensure_ascii=False))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project',required=True);p.add_argument('--baseline',required=True);p.add_argument('--out',required=True);p.add_argument('--csv')
    p.add_argument('--replace',action='store_true')
    a=p.parse_args()
    try:capture(a.project,a.baseline,a.out,a.csv,a.replace)
    except (OSError,ValueError) as e:p.exit(2,f'REJECTED: {e}\n')
