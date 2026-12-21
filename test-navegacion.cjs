
const fs=require('fs'), vm=require('vm'), assert=require('node:assert/strict');
const code=fs.readFileSync('movil/movil.js','utf8').split('setInterval(async () => {')[0];
const store=new Map(), nodes=new Map(), calls=[];
function node(s){if(!nodes.has(s)) nodes.set(s,{value:'',textContent:'',classList:{toggle(){}},insertAdjacentHTML(){},append(){},focus(){},close(){this.open=false},open:false}); return nodes.get(s)}
const project={id:'ensayo',revision:'r1',title:'Prueba',steps:[],catalog:'Ficticio',kind:'inventario'};
const box={project,products:4,qty:0,count:0,lines:0,rows:[],projects:[project],recent:[],movements:[]};
async function send(x){calls.push(x); if(x.op==='state')return box; if(x.op==='find'){return {matches:x.key==='motoneta'?[{code:'001',description:'Batería de motoneta'},{code:'003',description:'Espejo'}]:x.key==='bateria'?[{code:'001',description:'Batería'}]:[]};}
 if(x.op==='read'){return {code:'001',quantity:x.texts[0]==='12'?12:null,zone:'A-3',prior:null,revision:project.revision};}
 return {};}
const document={querySelector:node,querySelectorAll:()=>[],addEventListener(){}};const c=vm.createContext({console,document,window:{mesaSend:send,scrollTo(){}},localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)},clearTimeout(){},setTimeout(){},Map,Set});vm.runInContext(code,c);
async function run(s){return await vm.runInContext(s,c)}

c.box=box;
(async()=>{
 await run('p="ensayo"; D=box; view="count"; zone="A-3"; feedback=()=>{}');
 await run('put(key()+".pending",JSON.stringify({id:"folio-prueba",zone:"A-3"})); draw()');
 assert.match(node("#choices").innerHTML,/Recuperar folio/);
 node("#zone").value="B-4"; node("#zone").onchange();
 assert.match(node("#choices").innerHTML,/Recuperar folio/);
 assert.equal(await run('JSON.parse(get(key()+".pending")).zone'),"A-3");
 assert.equal(await run('zone'),"B-4");
 await run('put(key()+".pending",""); remote=true; workspace=false; peer="pc"; pending={code:"001",quantity:null}; put(key()+".zone","A-3")');
 node("#line").value="12";
 await run('go("home")'); assert.equal(await run('remote'),false); assert.equal(await run('parked.p'),"ensayo");
 const products=box.products; box.products=0;
 await assert.rejects(run('go("count","ensayo",false,true)'),/catálogo/);
 assert.equal(await run('remote'),false); assert.equal(await run('parked.p'),"ensayo");
 box.products=products;
 await run('backView()'); assert.equal(await run('remote'),true); assert.equal(await run('p'),"ensayo");
 assert.equal(await run('pending.code'),"001"); assert.equal(await run('zone'),"A-3");
 assert.equal(await run('drafts.get(key()).text'),"12");
 console.log("OK: recuperar folio tras cambiar ubicación y reanudar PC aun después de un fallo");
})().catch(e=>{console.error(e);process.exitCode=1});
