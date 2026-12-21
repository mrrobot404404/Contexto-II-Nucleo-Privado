
const assert=require('node:assert/strict');
const pause=(ms)=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 const [debugPort,appOrigin]=process.argv.slice(2);
 assert.match(debugPort||'',/^\d{1,5}$/);
 assert.match(appOrigin||'',/^http:\/\/127\.0\.0\.1:\d{1,5}$/);
 let tab;
 for(let i=0;i<30;i++){try{tab=(await (await fetch('http://127.0.0.1:'+debugPort+'/json')).json()).find(x=>x.type==='page'&&new URL(x.url).origin===appOrigin);if(tab) break;}catch{} await pause(200);}
 assert.ok(tab,'Chrome sin pestaña de laboratorio');
 const ws=new WebSocket(tab.webSocketDebuggerUrl);
 await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject});
 const pending=new Map();let id=0;
 ws.onmessage=e=>{const d=JSON.parse(e.data);if(d.id&&pending.has(d.id)){pending.get(d.id)(d);pending.delete(d.id)}};
 async function cdp(method,params){const n=++id; let d; const timed=setTimeout(()=>{ws.close();process.exit(2)},8000); try{d=await new Promise(resolve=>{pending.set(n,resolve);ws.send(JSON.stringify({id:n,method,params}))});}finally{clearTimeout(timed)} if(d.error||d.result.exceptionDetails)throw Error(JSON.stringify(d.error||d.result.exceptionDetails));return d.result;}
 async function eval_(expression){return (await cdp('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true})).result.value;}
 await cdp('Emulation.setDeviceMetricsOverride',{width:360,height:800,deviceScaleFactor:2,mobile:true});
 async function wait(expr){for(let i=0;i<30;i++){if(await eval_(expr)) return; await pause(150)}throw Error(expr);}
 await wait('!!document.querySelector("[data-id=ensayo]")');
 assert.ok(await eval_('document.body.textContent.includes("Nuevo proyecto")'));
 await eval_('document.querySelector("[data-id=ensayo]").click()');
 await wait('view==="count" && !!document.querySelector("#stats")');
 await eval_('document.querySelector("#zone").value="PASILLO 7"; document.querySelector("#zone").dispatchEvent(new Event("change")); document.querySelector("#line").value="12"; document.querySelector("#nav [data-a=home]").click()');
 await wait('view==="home" && !!document.querySelector("[data-a=resume]")');
 await eval_('document.querySelector("[data-a=resume]").click()');
 await wait('view==="count" && document.querySelector("#line").value==="12"');
 assert.equal(await eval_('document.querySelector("#zone").value'),'PASILLO 7');
 await eval_('document.querySelector("[data-a=aiFind]").click()');
 await wait('!!document.querySelector("#voiceFind")');
 await eval_('document.querySelector("#voiceFind input").value="LAB-001";document.querySelector("#voiceFind").requestSubmit()');
 await wait('navState?.candidate?.code==="LAB-001"');
 assert.equal(await eval_('D.qty'),0);
 assert.equal(await eval_('innerWidth'),360);
 assert.ok(await eval_('document.documentElement.scrollWidth<=innerWidth'),"desbordamiento horizontal a 360 px");
 await eval_('document.querySelector("[data-a=voiceConfirm]").click()');
 await wait('pending?.code==="LAB-001"');
 assert.equal(await eval_('pending.code'),'LAB-001');
 assert.equal(await eval_('D.qty'),0);
 await eval_('put("confirm","1"); processInput(["12"])');
 assert.equal(await eval_('pending.quantity'),12);
 assert.equal(await eval_('D.qty'),0);
 await eval_('document.querySelector("[data-a=yes]").click()');
 await wait('D.qty===12 && !!D.last');
 assert.equal(await eval_('D.last.code'),'LAB-001');
 assert.equal(await eval_('D.last.zone'),'PASILLO 7');
 console.log('Chromium móvil 360 px sin desbordamiento: Inicio, regreso, ubicacion y borrador conservados; busqueda sin escribir; cantidad confirmada = 12');
 ws.close();
})().catch(e=>{console.error(e);process.exit(1)});
