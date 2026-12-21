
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
 const callsBefore=calls.length;
 await run('showHeard("ele a be 001 doce")');
 assert.equal(node("#heard").textContent,"Entendí: «ele a be 001 doce»");
 assert.equal(calls.length,callsBefore);
 await run('showHeard("")');
 assert.match(node("#heard").textContent,/dictado/);
 console.log("OK: mostrar o limpiar transcripción no llama al servidor");
})().catch(e=>{console.error(e);process.exitCode=1});
