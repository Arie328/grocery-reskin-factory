// Requires @oai/artifact-tool from the Codex bundled dependency runtime.
import fs from 'node:fs/promises';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { Workbook, SpreadsheetFile, FileBlob } from '@oai/artifact-tool';

const args=process.argv.slice(2);
// Designer view is the default. Keep the former technical workbook explicitly available.
if(!args.includes('--technical')&&!args.includes('--input')){
  await import('./build_planning_workbook.mjs');
  process.exit(0);
}
function option(key, fallback){ const i=args.indexOf(key); return i>=0?args[i+1]:fallback; }
const baseline=option('--baseline',path.resolve(import.meta.dirname,'../assets/baseline.snapshot.json'));
const output=option('--out',path.resolve(import.meta.dirname,'../assets/数值技术明细.xlsx'));
const previewDir=option('--previews',null);
// Migrate the old template in place only at known example cells. Never rebuild user inputs.
const input=option('--input',null);
if(input){
  if(!args.includes('--out') || path.resolve(input)===path.resolve(output)) throw Error('Use --out with a separate new file to preserve the original workbook');
  try { await fs.access(output); throw Error('Output already exists; choose a new filename'); }
  catch(error) { if(error.code!=='ENOENT') throw error; }
  const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(input));
  const views=[['主题映射','B2:G15'],['项目确认','B2:E19'],['批次管理','B2:J10'],['使用说明','B2:E19']];
  async function renderViews(prefix){
    if(!previewDir)return;
    await fs.mkdir(previewDir,{recursive:true});
    for(const [sheetName,range] of views){
      const blob=await wb.render({sheetName,range,scale:1,format:'png'});
      await fs.writeFile(path.join(previewDir,`${prefix}-${sheetName}.png`),new Uint8Array(await blob.arrayBuffer()));
    }
  }
  await renderViews('before');
  const changes=[];
  function replace(sheet,address,oldValue,newValue){
    const range=wb.worksheets.getItem(sheet).getRange(address);
    if(range.values[0][0]!==oldValue)return; // Preserve any user replacement.
    if(newValue===null)range.clear({applyTo:'contents'});else range.values=[[newValue]];
    changes.push({sheet,address,oldValue,newValue});
  }
  const recordedTheme=wb.worksheets.getItem('项目确认').getRange('D14').values[0][0];
  if(recordedTheme==null || recordedTheme===''){
    ['脉冲消毒器','空气净化器','微型驱动模块','虚构污染团','故障运送机器人','医院科室','应急供能核心','院内资历候选'].forEach((v,i)=>{
      if(wb.worksheets.getItem('主题映射').getRange(`G${i+8}`).values[0][0]==='待用户确认')replace('主题映射',`E${i+8}`,v,null);
    });
  }
  replace('主题映射','B2','超市改医院的主题映射示例','主题映射与确认');
  replace('主题映射','E7','目标展示候选','目标展示名称');
  replace('主题映射','B5','概念示例，正式题材和身份表达由用户确认；完整资源另行盘点。','目标名称由用户确认后填写，未确认留空；完整资源另行盘点。');
  replace('项目确认','E14','医院为示例，尚未立项','由用户确定，未确认时留空');
  replace('批次管理','B8','example-unconfirmed',null);
  replace('批次管理','C8','医院示例',null);
  replace('批次管理','I8','主题示例待定','待确定主题');
  replace('使用说明','E11','示例不等于已确认；每个实际等级和状态须完整盘点','未确认的目标名称留空；每个实际等级和状态须完整盘点');
  wb.recalculate();
  await renderViews('after');
  await fs.mkdir(path.dirname(output),{recursive:true});
  const staged=`${output}.artifact-stage-${process.pid}.xlsx`;
  try{
    await (await SpreadsheetFile.exportXlsx(wb)).save(staged);
    // Preserve unsupported WPS/Excel styles and other native objects from the original.
    const preserved=spawnSync(option('--python','python'),[path.join(import.meta.dirname,'preserve_workbook_cells.py'),'--source',input,'--authored',staged],{input:JSON.stringify(changes),encoding:'utf8'});
    if(preserved.error || preserved.status!==0)throw Error(`Native feature preservation failed: ${preserved.error ?? preserved.stderr}`);
    await fs.rename(staged,output);
  }finally{await fs.rm(staged,{force:true});}
  if(previewDir)await fs.writeFile(path.join(previewDir,'changes.json'),JSON.stringify(changes,null,2));
  console.log(JSON.stringify({input,output,changes}));
  process.exit(0);
}
const snapshot=JSON.parse(await fs.readFile(baseline,'utf8'));
const assetDir=path.resolve(import.meta.dirname,'../assets');
const labels=JSON.parse(await fs.readFile(option('--labels',path.join(assetDir,'balance-labels.zh.json')),'utf8'));
const inventory=JSON.parse(await fs.readFile(option('--inventory',path.join(assetDir,'asset-inventory.snapshot.json')),'utf8'));
const sectionLabels={weapons:'武器与组件',monsters:'怪物与首领',ai:'电脑对手强度',aiProgression:'电脑对手成长',rules:'全局规则',waves:'波次配置'};
for(const r of snapshot.rows) if(!labels[r.field]) throw Error(`Missing Chinese description: ${r.field}`);
const workbook=Workbook.create();
const names=['项目确认','武器数值','怪物数值','AI强度','AI成长','经济与规则','波次节奏','主题映射','素材清单','素材补查','批次管理','使用说明'];
const sheets=Object.fromEntries(names.map(n=>[n,workbook.worksheets.add(n)]));
const font='Helvetica Neue';
const headers=['分类','固定ID','名称','字段','数组下标','单位','最小值','最大值','整数','包内基准','手填覆盖','有效值','输入检查','说明'];
const extents={};
function setup(name,title,lastCol,lastRow){
  const sheet=sheets[name];
  extents[name]=`${lastCol}${lastRow}`;
  const used=sheet.getRange(`B2:${lastCol}${lastRow}`);
  used.format.font={name:font,size:10,color:'#202C35'};
  used.format.verticalAlignment='center';
  used.format.rowHeight=14;
  sheet.showGridLines=false;
  sheet.getRange(`A1:A${lastRow}`).format.columnWidth=2.83203125;
  sheet.getRange('B2').values=[[title]];
  sheet.getRange(`B2:${lastCol}2`).format.borders={bottom:{style:'thin',color:'#B9CDD9'}};
  sheet.getRange('B2').format.font={name:font,size:14,color:'#233B50'};
  sheet.getRange('B2').format.rowHeight=23;
  sheet.getRange('B3').values=[[name]];
  sheet.getRange('B3').format.font.color='#66757F';
  sheet.getRange('A7').values=[['x']];
  sheet.getRange('A7').format.font={name:font,size:10,color:'#CDD6DB'};
  return sheet;
}
function row(sheet,r,values){sheet.getRangeByIndexes(r-1,1,1,values.length).values=[values];}
function heading(sheet,range){
  sheet.getRange(range).format.fill='#F2F2F2';
  sheet.getRange(range).format.font.bold=true;
  sheet.getRange(range).format.horizontalAlignment='center';
}
function tableSheet(name,title,columns,records,widths){
  const lastCol=String.fromCharCode(65+columns.length);
  const sheet=setup(name,title,lastCol,Math.max(10,records.length+7));
  sheet.getRange(`B5:${lastCol}5`).format.rowHeight=22;
  row(sheet,7,columns);
  records.forEach((r,i)=>row(sheet,i+8,r));
  sheet.getRange(`B7:${lastCol}${records.length+7}`).format.wrapText=true;
  for(let i=0;i<columns.length;i++) sheet.getRangeByIndexes(0,i+1,records.length+7,1).format.columnWidth=widths[i]??22;
  heading(sheet,`B7:${lastCol}7`);
  sheet.getRange(`B7:${lastCol}7`).format.rowHeight=28;
  sheet.freezePanes.freezeRows(7);
  return sheet;
}

const confirmationRows=[
 ['固定继承','目标人群','沿用Grocery Brawl','用户已确定，不再询问'],['固定继承','地区与语言','沿用Grocery Brawl','读取母版策略，不另猜测'],
 ['固定继承','玩法与产品系统','沿用Grocery Brawl','保持既定交互与机制'],['固定继承','平台类型','Android手机游戏','用户已确定，不再选平台'],
 ['固定继承','发行渠道','Google Play','沿用母版上架流程'],['固定继承','屏幕与输入','沿用母版','不重新选择方向和输入'],
 ['主题','游戏题材与名称',null,'由用户确定，未确认时留空'],['母版','母版版本与差异',null,'记录commit与未提交差异清单'],
 ['固定继承','商业化与服务','沿用Grocery Brawl','不重新设计广告账号等系统'],['交付记录','应用身份与服务绑定',null,'沿用接入方式，每款记录对应身份'],
 ['进度','首个完整样局日期',null,'按实际资源估算'],['差异确认','主题/素材/数值记录',null,'只记录本次换皮差异']
];
const confirm=tableSheet('项目确认','固定继承与换皮差异',['类别','确认项','继承值/差异填写','说明'],confirmationRows,[16,34,42,62]);
confirm.getRange('D14:D15').format.fill='#FFF2CC';
confirm.getRange('D17:D19').format.fill='#FFF2CC';
confirm.getRange('B5').values=[['固定沿用Grocery Brawl及Google Play，仅填写主题、素材和数值差异。']];
confirm.tabColor='#233B50';

let tableIndex=0;
for(const name of names.filter(n=>snapshot.rows.some(r=>r.sheet===n))){
  const records=snapshot.rows.filter(r=>r.sheet===name);
  const last=7+records.length;
  const sheet=setup(name,`${name}配置与覆盖`,'O',last);
  sheet.getRange('B5').values=[[`包内快照 ${snapshot.captured_at}；未核对线上。配置值不等同实战换算值。`]];
  sheet.getRange('B5:O5').format.rowHeight=20;
  sheet.getRange('B6').values=[['来源：随附 baseline.snapshot.json；原文件路径与SHA256见快照 files。']];
  row(sheet,7,headers);
  records.forEach((r,i)=>{
    const n=i+8;
    const [label,unit,advice]=labels[r.field];
    const indexNote=r.index<0?'':r.field.endsWith('ByMajorRank')?`对应第${r.index+1}个大段位（索引${r.index}）。`:`对应数组第${r.index+1}项（索引${r.index}）。`;
    const objectName=['ai','aiProgression'].includes(r.section)?`第${Number(r.id)+1}个大段位（索引${r.id}）`:r.section==='waves'?`配置第${Number(r.id)+1}波（索引${r.id}）`:r.name;
    row(sheet,n,[sectionLabels[r.section],r.id,objectName,label,r.index,unit,r.min,r.max,r.integer?'是':'否',r.base,null,null,null,indexNote+advice]);
    sheet.getRange(`M${n}`).formulas=[[`=IF(L${n}="",K${n},L${n})`]];
    sheet.getRange(`N${n}`).formulas=[[`=IF(L${n}="","继承基准",IF(COUNT(L${n})<>1,"请输入数值",IF(OR(L${n}<H${n},L${n}>I${n}),"超出范围",IF(AND(J${n}="是",L${n}<>INT(L${n})),"需要整数","可导出"))))`]];
    sheet.getRange(`L${n}`).dataValidation={rule:{type:r.integer?'whole':'decimal',operator:'between',formula1:r.min,formula2:r.max}};
  });
  const table=sheet.tables.add(`B7:O${last}`,true,`Balance${tableIndex++}`);
  table.style='TableStyleLight1';
  table.showBandedRows=false;
  const widths=[17,10,27,36,12,23,13,13,9,15,15,15,17,62];
  widths.forEach((w,i)=>sheet.getRangeByIndexes(0,i+1,last,1).format.columnWidth=w);
  heading(sheet,'B7:O7');
  sheet.getRange('B7:O7').format.rowHeight=28;
  sheet.getRange(`B8:O${last}`).format.wrapText=true;
  sheet.getRange(`B8:O${last}`).format.rowHeight=42;
  sheet.getRange(`F8:F${last}`).format.numberFormat='[<0]"不适用";0';
  sheet.getRange(`L8:L${last}`).format.fill='#FFF2CC';
  sheet.getRange(`L8:L${last}`).format.font.color='#1E4B8F';
  sheet.getRange(`M8:M${last}`).format.fill='#EDF3F6';
  sheet.getRange(`H8:M${last}`).format.numberFormat='0.00######';
  sheet.getRange(`H8:M${last}`).format.horizontalAlignment='right';
  sheet.getRange(`C8:C${last}`).format.numberFormat='@';
  sheet.getRange(`N8:N${last}`).conditionalFormats.addCustom('=AND($L8<>"",$N8<>"可导出")',{fill:'#FCE4D6',font:{color:'#A51C30',bold:true}});
  sheet.freezePanes.freezeRows(7);
  sheet.freezePanes.freezeColumns(4);
}

const themeRows=[
 ['武器','0','打价枪',null,'单体弹道与接触时刻','待用户确认'],
 ['武器','2','电风扇',null,'方向范围控制','待用户确认'],
 ['组件','4','小电机',null,'原配方关联','待用户确认'],
 ['怪物','0/1','大爷/大妈',null,'共享基础移动曲线','待用户确认'],
 ['首领','2','购物车战神',null,'护盾与破甲本体','待用户确认'],
 ['地图','原地图ID','超市',null,'道路拓扑及部署合法性','待用户确认'],
 ['保护主体','原主体ID','保护主体',null,'终点扣血与胜负','待用户确认'],
 ['段位','原段位ID','超市段位',null,'原索引和解锁关系','待用户确认']
];
const theme=tableSheet('主题映射','主题映射与确认',['分类','稳定ID','母版展示','目标展示名称','保留逻辑','确认状态'],themeRows,[18,18,24,30,46,24]);
theme.getRange('B5').values=[['目标名称由用户确认后填写，未确认留空；完整资源另行盘点。']];
theme.getRange('E8:E15').format.fill='#FFF2CC';

const categoryOrder=['武器与组件','怪物与首领','地图与地块','保护主体','界面与品牌','特效','音频','字体','本地化文案'];
const assetRows=[...inventory.rows].sort((a,b)=>categoryOrder.indexOf(a.category)-categoryOrder.indexOf(b.category)||a.source.localeCompare(b.source));
const inventoryRows=assetRows.map(r=>[r.category,r.name,r.source,r.replacement,r.spec,r.constraint,r.license,r.status,r.runtime,
  r.serializedRefCount?`查到${r.serializedRefCount}处引用。首处：${r.evidence.split('；')[0].replace('序列化引用：','')}。完整引用另查源码。`:r.evidence,r.slot]);
const inv=tableSheet('素材清单','素材替换清单（按实际资源文件）',['分类','中文名称与用途','原资源路径','新资源路径','原规格','替换约束','授权来源','制作状态','运行验收','引用证据','固定槽位'],inventoryRows,[17,34,56,36,34,48,28,22,18,62,58]);
inv.getRange('B5').values=[[`已定位 ${assetRows.length} 个候选文件。可筛选分类和状态，每个文件单独填写新路径。文件数不是替换完成率。`]];
inv.getRange('B6').values=[[`来源：asset-inventory.snapshot.json，${inventory.capturedAt}本地静态扫描。制作源稿、编辑器和暂存目录另计。`]];
const invLast=inventoryRows.length+7;
inv.getRange(`E8:E${invLast}`).format.fill='#FFF2CC';
inv.getRange(`H8:J${invLast}`).format.fill='#FFF2CC';
inv.getRange(`I8:I${invLast}`).dataValidation={rule:{type:'list',values:['待确认是否替换','沿用待核权','待制作','待导入','待验证','已验收','不适用']}};
inv.getRange(`J8:J${invLast}`).dataValidation={rule:{type:'list',values:['未验证','通过','失败','不适用']}};
const invTable=inv.tables.add(`B7:L${invLast}`,true,'AssetInventory');invTable.style='TableStyleLight1';invTable.showBandedRows=false;
inv.freezePanes.freezeColumns(3);

const supplementRows=[
 ['武器','每个道具ID及1至最高等级','图标、棋盘主体、攻击姿态、弹体、命中、过热休息','GameAssets.Item / AttackFrame及各分库','一个贴图可能有多张切片或被多个等级复用'],
 ['怪物','每种怪物及首领阶段','头像、行走、受击、死亡、护盾、破甲、召唤、技能','GameAssets.Shopper / BattleMonsterArt','逐技能核对，不能只换头像'],
 ['地图','每张开放地图及保护主体','背景、道路、部署格、未开格、终点、受击与死亡','MapThemeArt及地图配置','保留拓扑和合法格位'],
 ['界面','登录、首页、段位、准备、战斗、结算','背景、按钮、边框、道具格、图标及反馈','相关场景、预制体及C#绘制入口','同时检查低分辨率、安全区和长文字'],
 ['界面','商店、图鉴、合成、装备、任务与成就','锁定、空态、已领取、不可购买等状态','运行页面与Resources加载键','实际页面存在性和触达路径由Agent查源确认'],
 ['异常状态','加载、离线、失败、重试、弹窗','进度、断网、取消返回、广告等待失败','启动及各业务异常入口','缺页不能由主页面截图代替'],
 ['代码绘制','程序UI、代码特效、材质参数','颜色、形状、线条、文字、镜头与震动','相关C#、Shader与组件参数','不一定有独立图片，须记录具体代码字段'],
 ['音频','音乐和所有交互反馈','购买、合成、升级、发射、命中、胜负、奖励','音频路由、事件与混音器','文件存在不等于事件已触发'],
 ['文案与字体','全部继承语言及字符覆盖','名称、教程、提示、错误、图鉴与字体回退','本地化键、硬编码检索与运行画面','保持语言策略，逐语言检查溢出和缺字'],
 ['品牌与商店','启动、应用图标和渠道素材','自适应图标各层、Logo、商店截图、主图、说明','PlayerSettings及商店后台素材清单','不复用母版品牌；后台图不一定在源码Assets里'],
 ['共享素材','多处复用的同一资源','各引用位置是否都要变化','素材清单的引用证据及调用链','避免改一处导致其他主题入口误变'],
 ['源目录之外','插件内资源、场景、远程或其他目录','用户指定来源及运行时拉取的主题内容','按实际工程扩展扫描根目录','默认扫描目录之外不宣称覆盖完成']
].map(r=>[...r,'待补查',null]);
const supplement=tableSheet('素材补查','需按运行入口补查的逻辑槽位',['分类','对象范围','必须核对的表现','定位入口','验收要求','状态','本款路径与证据'],supplementRows,[17,34,58,48,60,18,55]);
supplement.getRange('B5').values=[['文件清单之外的补查任务。拆成实际ID、等级、状态、页面和语言后，才建立本款验收分母。']];
supplement.getRange('G8:H19').format.fill='#FFF2CC';

const batch=tableSheet('批次管理','批次交付组合',['变体ID','主题','具体平台','母版版本','数值revision','主题版本','负责人','状态','产物与证据'],[
 [null,null,'Android / Google Play',null,null,null,null,'待确定主题',null]
],[28,22,26,28,20,20,20,28,50]);
batch.getRange('B5').values=[['同一Android与Google Play方案，各主题独立记录版本和证据。']];
batch.getRange('E8:J8').format.fill='#FFF2CC';

const guideRows=[
 ['1','换皮定义','项目确认的差异项','人群及Google Play已固定，仅填主题、素材和数值'],
 ['2','手动调数值','六个数值页的L列','筛选固定ID和字段。空白继承K，合法0保留'],
 ['3','检查有效值','六个数值页的M/N列','M为有效值，N显示类型/范围；联动由导出器与母版校验'],
 ['4','主题替换','主题映射/素材清单','未确认的目标名称留空；每个实际等级和状态须完整盘点'],
 ['5','导出候选','scripts/export_balance.py','只写本地候选及差异，不修改游戏或发布后台'],
 ['6','运行验收','PRD模板第11节','用母版完整解析与Catalog，再测开发包和目标设备'],
 ['7','批次与回退','批次管理/variant-manifest','记录组合哈希、独立身份、测试证据和上一有效版本'],
 ['来源','包内本地快照',snapshot.captured_at,'47个道具、17个怪物条目、9大段AI；完整哈希见快照'],
 ['素材','文件盘点与逻辑补查',`${assetRows.length}个候选文件，12类补查任务`,'素材清单填写新路径、来源和状态。素材补查补齐每个等级、状态、页面与语言。'],
 ['素材','分类数量','按文件计数',categoryOrder.map(c=>`${c}${inventory.counts[c]??0}`).join('，')],
 ['边界','覆盖范围','现有可覆盖字段','体力/局外等未接入项需另做映射；纸面DPS非实测'],
 ['边界','当前交付','skill/PRD/表格/离线导出','ThemePack运行加载和批量构建系统仍需实现']
];
const guide=tableSheet('使用说明','从这里开始：修改数值和替换素材',['步骤','操作','入口','完成条件'],guideRows,[16,26,40,86]);
guide.getRange('B5').values=[['Grocery Brawl 固定玩法批量换皮开发模板']];
guide.tabColor='#77939F';
for(const name of ['项目确认','主题映射','素材清单','素材补查','批次管理','使用说明']){
  const sheet=sheets[name];
  const last=Number(extents[name].replace(/\D/g,''));
  sheet.getRange(`B8:${extents[name]}`).format.rowHeight=['素材清单','素材补查'].includes(name)?56:28;
}
workbook.recalculate();
const weaponSheet=sheets['武器数值'];
const inputCell='L8', actual='M8';
const original=weaponSheet.getRange(actual).values[0][0];
weaponSheet.getRange(inputCell).values=[[original+1]];
if(weaponSheet.getRange(actual).values[0][0]!==original+1) throw Error('Live override formula failed');
weaponSheet.getRange(inputCell).clear({applyTo:'contents'});
workbook.recalculate();
if(weaponSheet.getRange(actual).values[0][0]!==original) throw Error('Blank inheritance formula failed');
const errors=await workbook.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:20},maxChars:2000});
console.log(errors.ndjson);
if(previewDir){
  await fs.mkdir(previewDir,{recursive:true});
  for(const name of names){
    const range=snapshot.rows.some(r=>r.sheet===name)?'B2:O15':name==='素材清单'?'B2:L15':`B2:${extents[name]}`;
    const preview=await workbook.render({sheetName:name,range,scale:1,format:'png'});
    await fs.writeFile(path.join(previewDir,`${name}.png`),new Uint8Array(await preview.arrayBuffer()));
  }
}
await fs.mkdir(path.dirname(output),{recursive:true});
await (await SpreadsheetFile.exportXlsx(workbook)).save(output);
console.log(JSON.stringify({output,sheets:names,numericRows:snapshot.rows.length,liveFormulaCheck:'passed'}));
