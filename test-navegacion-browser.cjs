
const assert=require('node:assert/strict');
const pause=(ms)=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 let tab;
 for(let i=0;i<30;i++){try{tab=(await (await fetch('http://127.0.0.1:9227/json')).json()).find(x=>x.type==='page'&&x.url.includes('18928'));if(tab) break;}catch{} await pause(200);}
 assert.ok(tab,'Chrome sin pestaña de laboratorio');
 const ws=new WebSocket(tab.webSocketDebuggerUrl);
 await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject});
 const pending=new Map();let id=0;
 ws.onmessage=e=>{const d=JSON.parse(e.data);if(d.id&&pending.has(d.id)){pending.get(d.id)(d);pending.delete(d.id)}};
 async function eval_(expression){const n=++id; let d; const timed=setTimeout(()=>{ws.close();process.exit(2)},8000); try{d=await new Promise(resolve=>{pending.set(n,resolve);ws.send(JSON.stringify({id:n,method:'Runtime.evaluate',params:{expression,awaitPromise:true,returnByValue:true}}))});}finally{clearTimeout(timed)} if(d.error||d.result.exceptionDetails)throw Error(JSON.stringify(d.error||d.result.exceptionDetails));return d.result.result.value;}
 async function wait(expr){for(let i=0;i<30;i++){if(await eval_(expr)) return; await pause(150)}throw Error(expr);}
 await wait('!!document.querySelector("[data-id=ensayo]")');
 assert.ok(await eval_('document.body.textContent.includes("Nuevo proyecto")'));
 await eval_('document.querySelector("[data-id=ensayo]").click()');
 await wait('view==="count" && !!document.querySelector("#stats")');
 await eval_('document.querySelector("#zone").value="PASILLO 7"; document.querySelector("#zone").dispatchEvent(new Event("change")); document.querySelector("#line").value="12"; document.querySelector("main [data-a=home]").click()');
 await wait('view==="home" && !!document.querySelector("[data-a=resume]")');
 await eval_('document.querySelector("[data-a=resume]").click()');
 await wait('view==="count" && document.querySelector("#line").value==="12"');
 assert.equal(await eval_('document.querySelector("#zone").value'),'PASILLO 7');
 await eval_('put("activation","Modo consulta"); processInput(["Modo consulta busca prueba"])');
 assert.equal(await eval_('navState.candidate.code'),'LAB-001');
 assert.equal(await eval_('D.qty'),0);
 await eval_('processInput(["Modo consulta confirmar"])');
 assert.equal(await eval_('pending.code'),'LAB-001');
 assert.equal(await eval_('D.qty'),0);
 await eval_('put("confirm","1"); processInput(["12"])');
 assert.equal(await eval_('pending.quantity'),12);
 assert.equal(await eval_('D.qty'),0);
 await eval_('document.querySelector("[data-a=yes]").click()');
 await wait('D.qty===12 && !!D.last');
 assert.equal(await eval_('D.last.code'),'LAB-001');
 assert.equal(await eval_('D.last.zone'),'PASILLO 7');
 console.log('Chromium movil: Inicio, regreso, ubicacion y borrador conservados; busqueda sin escribir; cantidad confirmada = 12');
 ws.close();
})().catch(e=>{console.error(e);process.exit(1)});
