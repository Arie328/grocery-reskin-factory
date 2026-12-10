// Compact designer-facing workbook; technical bounds stay in the baseline/exporter.
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const args=process.argv.slice(2);
const option=(key,fallback)=>args.includes(key)?args[args.indexOf(key)+1]:fallback;
const schemaPath=option('--planning',path.resolve(import.meta.dirname,'../assets/planning.snapshot.json'));
const output=option('--out',path.resolve(import.meta.dirname,'../assets/数值与主题模板.xlsx'));
try{await fs.access(output);throw Error('Output exists; choose a new filename to preserve user inputs');}catch(e){if(e.code!=='ENOENT')throw e;}
const schema=JSON.parse(await fs.readFile(schemaPath,'utf8'));
const previews=option('--previews',null);
const workbook=Workbook.create();
const font='Microsoft YaHei';
for(const s of schema.sections){
  const sheet=workbook.worksheets.add(s.name);
  const last=s.rows.length+7,lastCol=String.fromCharCode(65+s.headers.length);
  sheet.showGridLines=false;
  const used=sheet.getRange(`B2:${lastCol}${last}`);
  used.format.font={name:font,size:10,color:'#202C35'};
  used.format.verticalAlignment='center';
  used.format.rowHeight=14;
  used.format.wrapText=true;
  sheet.getRange(`A1:A${last}`).format.columnWidth=2.5546875;
  s.widths.forEach((width,i)=>sheet.getRangeByIndexes(0,i+1,last,1).format.columnWidth=width);
  sheet.getRange('B2').values=[[s.title]];
  sheet.getRange('B2').format.font={name:font,size:14,color:'#233B50'};
  sheet.getRange(`B2:${lastCol}2`).format.borders={bottom:{style:'thin',color:'#B9CDD9'}};
  sheet.getRange('B2').format.rowHeight=26;
  sheet.getRange('B2').format.wrapText=false;
  sheet.getRange('B3').values=[[s.name]];
  sheet.getRange('B3').format.wrapText=false;
  sheet.getRange('B3').format.font.color='#66757F';
  sheet.getRange('B5').values=[[s.note]];
  sheet.getRange('B5').format.wrapText=false;
  sheet.getRange('B5').format.rowHeight=23;
  sheet.getRange('B6').values=[['来源：随附包内快照与策划备注。改表后告诉Agent检查、接入，再开新局验证。']];
  sheet.getRange('B6').format.wrapText=false;
  sheet.getRange('B6').format.font.color='#66757F';
  sheet.getRangeByIndexes(6,1,1,s.headers.length).values=[s.headers];
  const header=sheet.getRange(`B7:${lastCol}7`);
  header.format.fill='#F2F2F2';header.format.font.bold=true;
  header.format.horizontalAlignment='center';header.format.rowHeight=44;
  for(let i=0;i<s.rows.length;i++){
    const r=s.rows[i],n=i+8;
    sheet.getRangeByIndexes(n-1,1,1,r.values.length).values=[r.values];
    for(let j=0;j<r.values.length;j++){
      const col=String.fromCharCode(66+j),cell=sheet.getRange(`${col}${n}`),value=r.values[j];
      if(typeof value==='number'){cell.format.numberFormat=Number.isInteger(value)?'0':'0.####';cell.format.horizontalAlignment='right';}
      if(r.bindings[col] || r.editable.includes(col))cell.format.fill='#FFF2CC';
    }
    // Fit at final column widths. Retain a compact minimum only where text fits.
    sheet.getRange(`B${n}:${lastCol}${n}`).format.autofitRows();
    const maxLines=Math.max(...r.values.map((v,j)=>String(v??'').split('\n').reduce((a,line)=>a+Math.max(1,Math.ceil([...line].reduce((k,ch)=>k+(ch.charCodeAt(0)>255?2:1),0)/Math.max(5,s.widths[j]-2))),0)));
    sheet.getRange(`B${n}:${lastCol}${n}`).format.rowHeight=Math.max(28,14*maxLines+12);
    if(i%2===1)sheet.getRange(`B${n}:C${n}`).format.fill='#F6F8FA';
  }
  if(s.name!=='升级规则')sheet.getRange(`B8:B${last}`).format.horizontalAlignment='center';
  if(!['升级规则','主题素材'].includes(s.name)){
    const table=sheet.tables.add(`B7:${lastCol}${last}`,true,`Planner${schema.sections.indexOf(s)+1}`);
    table.style='TableStyleLight1';table.showBandedRows=false;
  }
  sheet.freezePanes.freezeRows(7);
  if(['武器设计','怪物设计'].includes(s.name))sheet.freezePanes.freezeColumns(3);
  sheet.tabColor=s.name==='武器设计'?'#233B50':s.name==='升级规则'?'#ABB6BE':'#77939F';
}
workbook.recalculate();
const errors=await workbook.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:10},maxChars:1000});
if(previews){
  await fs.mkdir(previews,{recursive:true});
  for(const s of schema.sections){
    const lastCol=String.fromCharCode(65+s.headers.length);
    for(const [label,start,end] of [['top',2,Math.min(12,s.rows.length+7)],['bottom',Math.max(8,s.rows.length+3),s.rows.length+7]]){
      const blob=await workbook.render({sheetName:s.name,range:`B${start}:${lastCol}${end}`,scale:1,format:'png'});
      await fs.writeFile(path.join(previews,`${s.name}-${label}.png`),new Uint8Array(await blob.arrayBuffer()));
    }
  }
}
await fs.mkdir(path.dirname(output),{recursive:true});
await (await SpreadsheetFile.exportXlsx(workbook)).save(output);
console.log(JSON.stringify({output,sheets:schema.sections.map(s=>s.name),formulaErrors:errors.ndjson}));
