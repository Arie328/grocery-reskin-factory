// Requires @oai/artifact-tool from the Codex bundled dependency runtime.
import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const args=process.argv.slice(2);
function option(key, fallback){ const i=args.indexOf(key); return i>=0?args[i+1]:fallback; }
const baseline=option('--baseline',path.resolve(import.meta.dirname,'../assets/baseline.snapshot.json'));
const output=option('--out',path.resolve(import.meta.dirname,'../assets/数值与主题模板.xlsx'));
const previewDir=option('--previews',null);
const snapshot=JSON.parse(await fs.readFile(baseline,'utf8'));
const workbook=Workbook.create();
const names=['项目确认','武器数值','怪物数值','AI强度','AI成长','经济与规则','波次节奏','主题映射','素材清单','批次管理','START.HERE'];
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
 ['主题','游戏题材与名称',null,'医院为示例，尚未立项'],['母版','母版版本与差异',null,'记录commit与未提交差异清单'],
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
    row(sheet,n,[r.section,r.id,r.name,r.field,r.index,r.unit,r.min,r.max,r.integer?'是':'否',r.base,null,null,null,r.label]);
    sheet.getRange(`M${n}`).formulas=[[`=IF(L${n}="",K${n},L${n})`]];
    sheet.getRange(`N${n}`).formulas=[[`=IF(L${n}="","继承基准",IF(COUNT(L${n})<>1,"请输入数值",IF(OR(L${n}<H${n},L${n}>I${n}),"超出范围",IF(AND(J${n}="是",L${n}<>INT(L${n})),"需要整数","可导出"))))`]];
    sheet.getRange(`L${n}`).dataValidation={rule:{type:r.integer?'whole':'decimal',operator:'between',formula1:r.min,formula2:r.max}};
  });
  const table=sheet.tables.add(`B7:O${last}`,true,`Balance${tableIndex++}`);
  table.style='TableStyleLight1';
  table.showBandedRows=false;
  const widths=[13,10,23,48,12,26,14,16,9,16,16,16,17,42];
  widths.forEach((w,i)=>sheet.getRangeByIndexes(0,i+1,last,1).format.columnWidth=w);
  heading(sheet,'B7:O7');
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
 ['weapon','0','打价枪','脉冲消毒器','单体弹道与接触时刻','待用户确认'],
 ['weapon','2','电风扇','空气净化器','方向范围控制','待用户确认'],
 ['component','4','小电机','微型驱动模块','原配方关联','待用户确认'],
 ['monster','0/1','大爷/大妈','虚构污染团','共享基础移动曲线','待用户确认'],
 ['monster','2','购物车战神','故障运送机器人','护盾与破甲本体','待用户确认'],
 ['map','原地图ID','超市','医院科室','道路拓扑及部署合法性','待用户确认'],
 ['objective','原主体ID','保护主体','应急供能核心','终点扣血与胜负','待用户确认'],
 ['progress','原段位ID','超市段位','院内资历候选','原索引和解锁关系','待用户确认']
];
const theme=tableSheet('主题映射','超市改医院的主题映射示例',['分类','稳定ID','母版展示','目标展示候选','保留逻辑','确认状态'],themeRows,[18,18,24,30,46,24]);
theme.getRange('B5').values=[['概念示例，正式题材和身份表达由用户确认；完整资源另行盘点。']];
theme.getRange('E8:E15').format.fill='#FFF2CC';

const inventoryRows=[
 ['weapon/0/1/icon','武器','1级图标',null,'母版实测规格','不适用',null,'待制作'],
 ['weapon/0/1/attack','武器','1级攻击',null,'帧数/时长/pivot','保留发射命中',null,'待制作'],
 ['monster/2/armored','Boss','护盾阶段',null,'母版实测规格','保留破甲事件',null,'待制作'],
 ['monster/2/unarmored','Boss','本体阶段',null,'母版实测规格','保留本体机制',null,'待制作'],
 ['map/all','地图','全部开放地图',null,'原道路拓扑','保留终点',null,'待盘点'],
 ['ui/all','UI','所有可达页面',null,'各分辨率适配','含异常和离线',null,'待盘点'],
 ['vfx/all','特效','攻击受击等全部',null,'规格逐项填写','由逻辑事件驱动',null,'待盘点'],
 ['audio/all','音频','音乐与反馈',null,'格式/响度','暂停恢复和命中',null,'待盘点'],
 ['text/all','文案','教程图鉴名称提示',null,'语言与键','稳定ID',null,'待盘点'],
 ['brand/all','品牌','Logo启动图标商店',null,'按具体渠道','不适用',null,'待盘点'],
 ['font/all','字体','文字覆盖',null,'字形与授权','不适用',null,'待盘点']
];
const inv=tableSheet('素材清单','主题素材替换与验收清单',['资源槽位','分类','覆盖范围','新资源路径','规格','事件约束','授权来源','制作状态'],inventoryRows,[32,14,32,42,28,30,30,18]);
inv.getRange('B5').values=[['此表是盘点起点；按实际ID、等级、状态、语言拆分后才能计算覆盖率。']];
inv.getRange('E8:E18').format.fill='#FFF2CC';
inv.getRange('H8:I18').format.fill='#FFF2CC';
inv.getRange('I8:I18').dataValidation={rule:{type:'list',values:['待盘点','待制作','待导入','待验证','已验收','不适用']}};

const batch=tableSheet('批次管理','批次交付组合',['变体ID','主题','具体平台','母版版本','数值revision','主题版本','负责人','状态','产物与证据'],[
 ['example-unconfirmed','医院示例','Android / Google Play',null,null,null,null,'主题示例待定',null]
],[28,22,26,28,20,20,20,28,50]);
batch.getRange('B5').values=[['同一Android与Google Play方案，各主题独立记录版本和证据。']];
batch.getRange('E8:J8').format.fill='#FFF2CC';

const guideRows=[
 ['1','换皮定义','项目确认的差异项','人群及Google Play已固定，仅填主题、素材和数值'],
 ['2','手动调数值','六个数值页的L列','筛选固定ID和字段。空白继承K，合法0保留'],
 ['3','检查有效值','六个数值页的M/N列','M为有效值，N显示类型/范围；联动由导出器与母版校验'],
 ['4','主题替换','主题映射/素材清单','示例不等于已确认；每个实际等级和状态须完整盘点'],
 ['5','导出候选','scripts/export_balance.py','只写本地候选及差异，不修改游戏或发布后台'],
 ['6','运行验收','PRD模板第11节','用母版完整解析与Catalog，再测开发包和目标设备'],
 ['7','批次与回退','批次管理/variant-manifest','记录组合哈希、独立身份、测试证据和上一有效版本'],
 ['来源','包内本地快照',snapshot.captured_at,'47个道具、17个怪物条目、9大段AI；完整哈希见快照'],
 ['边界','覆盖范围','现有可覆盖字段','体力/局外等未接入项需另做映射；纸面DPS非实测'],
 ['边界','当前交付','skill/PRD/表格/离线导出','ThemePack运行加载和批量构建系统仍需实现']
];
const guide=tableSheet('START.HERE','Start here | For your agent (and you)',['步骤','操作','入口','完成条件'],guideRows,[16,26,40,86]);
guide.getRange('B5').values=[['Grocery Brawl 固定玩法批量换皮开发模板']];
guide.tabColor='#77939F';
for(const name of ['项目确认','主题映射','素材清单','批次管理','START.HERE']){
  const sheet=sheets[name];
  const last=Number(extents[name].replace(/\D/g,''));
  sheet.getRange(`B8:${extents[name]}`).format.rowHeight=28;
}
workbook.recalculate();
const weaponSheet=sheets['武器数值'];
const input='L8', actual='M8';
const original=weaponSheet.getRange(actual).values[0][0];
weaponSheet.getRange(input).values=[[original+1]];
if(weaponSheet.getRange(actual).values[0][0]!==original+1) throw Error('Live override formula failed');
weaponSheet.getRange(input).clear({applyTo:'contents'});
workbook.recalculate();
if(weaponSheet.getRange(actual).values[0][0]!==original) throw Error('Blank inheritance formula failed');
const errors=await workbook.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:20},maxChars:2000});
console.log(errors.ndjson);
if(previewDir){
  await fs.mkdir(previewDir,{recursive:true});
  for(const name of names){
    const range=snapshot.rows.some(r=>r.sheet===name)?'B2:N15':`B2:${extents[name]}`;
    const preview=await workbook.render({sheetName:name,range,scale:1,format:'png'});
    await fs.writeFile(path.join(previewDir,`${name}.png`),new Uint8Array(await preview.arrayBuffer()));
  }
}
await fs.mkdir(path.dirname(output),{recursive:true});
await (await SpreadsheetFile.exportXlsx(workbook)).save(output);
console.log(JSON.stringify({output,sheets:names,numericRows:snapshot.rows.length,liveFormulaCheck:'passed'}));
