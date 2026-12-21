
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const code=fs.readFileSync('movil/movil.js','utf8').split('setInterval(async () => {')[0];
const replies=[],calls=[],nodes=new Map(),values=new Map();
function node(s){if(!nodes.has(s))nodes.set(s,{value:'',textContent:'',classList:{toggle(){}},append(){},focus(){},close(){this.open=false},open:false});return nodes.get(s);}
const project={id:'ensayo',revision:'test',title:'Prueba',steps:[],catalog:'Ficticio',kind:'inventario'};
const box={project,products:2,count:0,qty:0,lines:0,rows:[],projects:[project],recent:[],movements:[]};
const m1={code:'LAB-BAT-65',description:'Acumulador 12N6.5-BS'};
const m2={code:'LAB-BAT-70',description:'Batería 12N7-BS'};
async function send(x){
 calls.push(x);
 if(x.op==='state')return box;
 if(x.op==='find'){
   assert.equal(x.voice,true);
   if(x.key==='baterías de motoneta')return {context:true,family:'bateria',quantity:null,revision:'test',engine:'ollama',total:8,matches:[m1,m2]};
   assert.equal(x.family,'bateria');assert.equal(x.key,'12 de la 12N6.5');
   return {context:true,family:'bateria',quantity:12,revision:'test',engine:'catalogo',total:1,matches:[m1]};
 }
 if(x.op==='read'){
   assert.equal(x.awaiting,m1.code);assert.deepEqual(Array.from(x.texts),['12']);
   return {code:m1.code,description:m1.description,quantity:12,zone:'A-03',prior:null,revision:'test'};
 }
 throw Error('No se autorizó ningún guardado en esta prueba: '+x.op);
}
const c=vm.createContext({console,box,replies,document:{querySelector:node,querySelectorAll:()=>[],addEventListener(){}},window:{mesaSend:send,scrollTo(){}},localStorage:{getItem:k=>values.get(k),setItem:(k,v)=>values.set(k,v)},clearTimeout(){},setTimeout,Map,Set});
vm.runInContext(code,c);const run=s=>vm.runInContext(s,c);
(async()=>{
 run('p="ensayo";D=box;view="count";zone="A-03";remote=true;peer="pc";say=async t=>replies.push(t)');
 assert.match(run('count()'),/Buscar con IA/);
 await run('openAiSearch()');assert.match(node('#choices').innerHTML,/Hablar con IA/);
 await run('routeDictation("nav",["baterías de motoneta"])');assert.match(node('#choices').innerHTML,/Qwen local/);
 assert.match(node('#choices').innerHTML,/Mostrando 2 de 8/);
 assert.match(node('#family-chip').innerHTML,/Baterías y acumuladores/);
 await run('routeDictation("nav",["12 de la 12N6.5"])');assert.match(node('#choices').innerHTML,/12 piezas/);
 assert.equal(calls.filter(x=>x.op==='read').length,0);
 await run('routeDictation("nav",["Confirmar"])');
 assert.match(node('#choices').innerHTML,/Guardar 12 piezas/);
 assert.equal(run('pending.code'),'LAB-BAT-65');
 assert.equal(calls.filter(x=>x.op==='save').length,0);
 const before=calls.length;
 await run('openAiSearch()');assert.equal(calls.length,before);assert.match(replies.at(-1),/pendiente/);
 console.log('OK: un solo buscador, voz/texto, motor indicado, familia persistente, coincidencia y guardado explícito.');
})().catch(e=>{console.error(e);process.exitCode=1});
