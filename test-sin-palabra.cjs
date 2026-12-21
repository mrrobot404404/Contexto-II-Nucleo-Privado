
const fs = require('fs'), vm = require('vm'), assert = require('node:assert/strict');
const code = fs.readFileSync('movil/movil.js','utf8').split('setInterval(async () => {')[0];
const calls=[], nodes=new Map(), prefs=new Map(), spoken=[];
function node(s){if(!nodes.has(s)) nodes.set(s,{value:'',textContent:'',classList:{toggle(){}},insertAdjacentHTML(){},append(){},focus(){},close(){this.open=false},open:false});return nodes.get(s);}
const project={id:'ensayo',revision:'r1',title:'Prueba',steps:[],catalog:'Ficticio',kind:'inventario'};
const box={project,products:2,qty:0,count:0,lines:0,rows:[],projects:[project],recent:[],movements:[]};
async function send(x) {
 calls.push(x);
 if(x.op==='state')return box;
 if(x.op==='find')return {context:true,revision:project.revision,engine:'catalogo',family:'',quantity:null,total:x.key==='motoneta'?2:0,matches:x.key==='motoneta'?[{code:'001',description:'Batería de motoneta'},{code:'002',description:'Asiento de motoneta'}]:[]};
 if(x.op==='read')return {code:'001',quantity:x.texts?.[0]==='12'?12:null,zone:'A-03',prior:null,revision:project.revision};
 if(x.op==='stop')return {};
 throw new Error('Unexpected RPC '+x.op);
}
const c=vm.createContext({console,box,testSpoken:spoken,document:{querySelector:node,querySelectorAll:()=>[],addEventListener(){}},window:{mesaSend:send,scrollTo(){}},localStorage:{getItem:k=>prefs.get(k),setItem:(k,v)=>prefs.set(k,v)},clearTimeout(){},setTimeout,Map,Set});
vm.runInContext(code,c);
const run=s=>vm.runInContext(s,c);
(async()=>{
 await run('p="ensayo"; D=box; view="count"; zone="A-03"; put("confirm","1"); say=async t=>testSpoken.push(t)');
 assert.match(run('count()'),/Dictar conteo/);assert.match(run('count()'),/Buscar con IA/);
 await run('listen=async()=>({texts:["Abrir buscar"],confidence:0.95});toggleMic("nav")');
 assert.match(node('#choices').innerHTML,/Buscar con IA/);
 assert.equal(node('#heard').textContent,'Entendí: «Abrir buscar»');
 assert.equal(run('live'),false);
 await run('routeDictation("nav",["motoneta"])');
 assert.equal(run('navState.rows.length'),2);
 const before=calls.length;
 await run('routeDictation("count",["12"])');
 assert.equal(calls.length,before);
 assert.match(spoken.at(-1),/confirma o cancela/i);
 await run('routeDictation("nav",["Elegir dos"])');
 assert.equal(run('navState.candidate.code'),'002');
 await run('routeDictation("nav",["Elegir uno"])');
 assert.equal(run('navState.candidate.code'),'001');
 await run('routeDictation("nav",["Confirmar"])');
 assert.equal(run('pending.code'),'001');
 assert.equal(run('pending.quantity'),null);
 assert.equal(calls.filter(x=>x.op==='read').length,1);
 assert.equal(calls.find(x=>x.op==='read').photo[0],'001');
 await run('routeDictation("count",["12"])');
 assert.equal(run('pending.quantity'),12);
 assert.equal(calls.at(-1).awaiting,'001');
 await run('routeDictation("nav",["sin resultados"])');
 assert.equal(run('navState.rows.length'),0);
 await run('routeDictation("nav",["Cancelar"])');
 assert.equal(run('navState'),null);
 assert.ok(calls.every(x=>['state','find','read','stop'].includes(x.op)));
 console.log('OK: controles separados, activación sin frase, transcripción, búsqueda, selección, cero escrituras y cantidad solo por Conteo.');
})().catch(e=>{console.error(e);process.exitCode=1});
