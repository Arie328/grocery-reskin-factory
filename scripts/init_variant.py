"""Create a planning folder from the skill assets. Does not clone or modify the game."""
import argparse
import json
import re
import shutil
from pathlib import Path

def initialize(out,variant_id):
    if not re.fullmatch('[a-z0-9][a-z0-9-]{0,62}',variant_id): raise ValueError('variant-id must be lowercase letters, digits or hyphens')
    out=Path(out).resolve()
    if out.exists(): raise ValueError('Choose a new output folder; existing folders are preserved')
    source=Path(__file__).resolve().parents[1]/'assets'
    required=['项目确认单.md','PRD模板.md','验收与防复发清单.md','素材授权与来源记录.md','应用身份与服务绑定清单.md','美术与成品质量验收.md','手动修改导航.md','新电脑环境验收.md','数值与主题模板.xlsx','baseline.snapshot.json',
              'theme-pack.template.json','variant-manifest.template.json','素材替换清单.csv','批次开发清单.csv',
              'balance-labels.zh.json','asset-inventory.snapshot.json','planning.snapshot.json','数值技术明细.xlsx']
    for name in required:
        if not (source/name).is_file(): raise ValueError(f'Missing asset: {name}')
    out.mkdir(parents=True)
    for name in required:
        target={'PRD模板.md':'PRD.md','theme-pack.template.json':'theme-pack.json',
                'variant-manifest.template.json':'variant-manifest.json'}.get(name,name)
        shutil.copy2(source/name,out/target)
    manifest=json.loads((out/'variant-manifest.json').read_text(encoding='utf-8'))
    manifest['variantId']=variant_id
    manifest['status']='fixed-grocery-product-awaiting-theme-assets-balance'
    (out/'variant-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'planning_folder':str(out),'variant_id':variant_id,'game_project_created':False},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--variant-id',required=True)
    a=p.parse_args()
    try: initialize(a.out,a.variant_id)
    except (ValueError,OSError) as e: p.exit(2,f'REJECTED: {e}\n')
