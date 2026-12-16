const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../web/public/app.js'), 'utf8');
async function check(skills) {
  const elements = new Map();
  const select = id => {
    if (!elements.has(id)) elements.set(id, {
      value:'p001',style:{},classList:{add(){},remove(){}},addEventListener(){},
      getContext(){return {};},width:900,height:230
    });
    return elements.get(id);
  };
  const original = JSON.stringify([{label:'안녕하세요',participantId:'p001'}]);
  const storage = new Map([['aihandglove_upload_queue_v1',original]]);
  if (!skills) storage.set('aihandglove_upload_queue_v1','[]');
  const calls=[];
  const context={window:{COLLECTION_KIND:skills?'skills':undefined},document:{querySelector:select},
    navigator:{},localStorage:{getItem:key=>storage.get(key)||null,setItem:(key,v)=>storage.set(key,v)},
    setTimeout(){},clearTimeout(){},setInterval(){},requestAnimationFrame(){},TextDecoder,TextEncoder,console,location:{},
    fetch:async (url,options={})=>{
      calls.push({url,options});
      return {ok:true,status:200,json:async()=>url.endsWith('/labels')?{labels:skills?['올리기','내리기','찌르기','베기','none']:['안녕하세요']}:url.endsWith('/sample-counts')?{counts:{},total:0}:url.endsWith('/status')?{configured:false}:{id:'test'}};
    }
  };
  vm.createContext(context);vm.runInContext(source,context);
  await new Promise(resolve=>setImmediate(resolve));
  if (skills) assert.equal(storage.get('aihandglove_upload_queue_v1'),original);
  const frame=context.parseSensorLine('raw_thumb:1 raw_index:2 raw_middle:3 raw_ring:4 raw_little:5 raw_accX:6 raw_accY:7 raw_accZ:8 raw_gyroX:9 raw_gyroY:10 raw_gyroZ:11');
  assert.deepEqual(Array.from(frame),[1,2,3,4,5,6,7,8,9,10,11]);
  assert.equal(context.parseSensorLine('raw_thumb:NaN'),null);
  vm.runInContext(`uploadQueue.push({participantId:'p001',label:'${skills?'올리기':'안녕하세요'}',sequence:Array.from({length:40},()=>Array(11).fill(0))});persistUploadQueue();`,context);
  await vm.runInContext('flushUploadQueue()',context);
  const posts=calls.filter(c=>c.options.method==='POST');
  assert.equal(posts.length,1);
  assert.equal(posts[0].url,skills?'/api/skills/samples':'/api/samples');
  if (skills) assert.equal(storage.get('aihandglove_upload_queue_v1'),original);
  assert(calls.some(c=>c.url===(skills?'/api/skills/labels':'/api/labels')));
  // A frame split across USB reads is reconstructed; a stream error enables reconnect.
  vm.runInContext(`
    drawGraph = () => {};
    window.testReads = 0; window.testClosed = false; window.testReleased = false;
    port = {readable:{getReader(){return {
      async read(){
        window.testReads++;
        if(window.testReads===1)return {done:false,value:new TextEncoder().encode('thumb:1 index:2 middle:3 ring:4 little:5 accX:6 ')};
        if(window.testReads===2)return {done:false,value:new TextEncoder().encode('accY:7 accZ:8 gyroX:9 gyroY:10 gyroZ:11\\n')};
        throw new Error('device disconnected');
      },releaseLock(){window.testReleased=true;}
    }}},async close(){window.testClosed=true;}};
    connected=true;
  `,context);
  await vm.runInContext('readSerial()',context);
  assert.equal(vm.runInContext('graph.length',context),1);
  assert.equal(select('#connectButton').disabled,false);
  assert.equal(select('#recordButton').disabled,true);
  assert.match(select('#message').textContent,/device disconnected/);
  assert.equal(context.window.testClosed,true);
  assert.equal(context.window.testReleased,true);

}
(async()=>{await check(true);await check(false);console.log('PASS: separate queues/endpoints, saved upload, raw sensor format and invalid input');})().catch(error=>{console.error(error);process.exitCode=1});
