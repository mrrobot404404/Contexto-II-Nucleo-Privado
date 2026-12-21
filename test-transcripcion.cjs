
const fs=require('fs'), vm=require('vm'), assert=require('node:assert/strict');
const code=fs.readFileSync('movil/movil.js','utf8').split('setInterval(async () => {')[0];
const store=new Map(), nodes=new Map(), calls=[];
function node(s){if(!nodes.has(s)) nodes.set(s,{value:'',textContent:'',classList:{toggle(){}},insertAdjacentHTML(){},append(){},focus(){},close(){this.open=false},open:false}); return nodes.get(s)}
const project={id:'ensayo',revision:'r1',title:'Prueba',steps:[],catalog:'Ficticio',kind:'inventario'};
const box={project,products:4,qty:0,count:0,rows:[],projects:[project],recent:[],movements:[]};
async function send(x){calls.push(x); if(x.op==='state')return box; if(x.op==='find'){return {matches:x.key==='motoneta'?[{code:'001',description:'Batería de motoneta'},{code:'003',description:'Espejo'}]:x.key==='bateria'?[{code:'001',description:'Batería'}]:[]};}
 if(x.op==='read'){return {code:'001',quantity:x.texts[0]==='12'?12:null,zone:'A-3',prior:null,revision:project.revision};}
 return {};}
const document={querySelector:node,addEventListener(){}};const c=vm.createContext({console,document,window:{mesaSend:send,scrollTo(){}},localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)},clearTimeout(){},setTimeout(){},Map,Set});vm.runInContext(code,c);
async function run(s){return await vm.runInContext(s,c)}

c.box=box;
(async()=>{
 await run('p="ensayo"; D=box; view="count"; zone="A-3"; put("activation","Oye claro"); put("confirm","1")');
 assert.equal(await run('activation("... ¡OYÉ, CLARO! busca motoneta")'),"busca motoneta");
 assert.equal(await run('activation("001 oye claro")'),null);
 const callsBefore=calls.length;
 await run('showHeard("ele a be 001 doce")');
 assert.equal(node("#heard").textContent,"Entendí: «ele a be 001 doce»");
 assert.equal(calls.length,callsBefore);
 await run('showHeard("")');
 assert.match(node("#heard").textContent,/dictado/);
 await run('processInput(["oye claro busca motoneta"])');
 assert.equal(await run('navState.rows.length'),2);
 const before=calls.length;
 await run('processInput(["2"])'); assert.equal(calls.length,before);
 await run('processInput(["oye claro elegir cinco"])'); assert.equal(await run('navState.candidate'),undefined);
 await run('processInput(["oye claro elegir uno"])'); assert.equal(await run('navState.candidate.code'),"001");
 await run('processInput(["oye claro confirmar"])'); assert.equal(await run('pending.code'),"001");
 await run('processInput(["12"])'); assert.equal(await run('pending.quantity'),12);
 await run('processInput(["oye claro guarda 12"])');
 await run('processInput(["oye claro busca ninguno"])'); assert.equal(await run('navState.rows.length'),0);
 await run('processInput(["oye claro confirmar"])'); assert.equal(await run('pending.quantity'),12);
 await run('processInput(["oye claro cancelar"])'); assert.equal(await run('navState'),null);
 const at=calls.length;
 await run('processInput(["001 doce","oye claro busca motoneta"])'); assert.equal(calls.length,at);
 await run('processInput(["oye claro busca bateria"])'); assert.equal(await run('navState.candidate.code'),"001");
 project.revision="r2"; await run('processInput(["oye claro confirmar"])'); assert.equal(await run('navState'),null);
 assert.ok(calls.every(x=>!["save","add","undo","write","record"].includes(x.op)));
 await run('draw=()=>{}; returnBar=()=>{}; activeCount="ensayo"; remote=true; workspace=false; peer="pc"; pending={code:"001",quantity:null}; put(key()+".zone","A-3")');
 node("#line").value="12";
 await run('go("home")'); assert.equal(await run('remote'),false); assert.equal(await run('parked.p'),"ensayo");
 await run('backView()'); assert.equal(await run('remote'),true); assert.equal(await run('p'),"ensayo");
 assert.equal(await run('pending.code'),"001"); assert.equal(await run('zone'),"A-3");
 assert.equal(await run('drafts.get(key()).text'),"12");
 assert.ok(calls.some(x=>x.op==="state" && x.remote===false && x.p==="inventario-2026"));
 console.log("OK: 15 comprobaciones de órdenes, consulta sin escritura, revisión y navegación con sesión/dictado pendiente");
})().catch(e=>{console.error(e);process.exitCode=1});
