// Synthetic source reports and a stub host only. Run with local Playwright and Chrome.
const {chromium}=require('playwright');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const template=fs.readFileSync(path.join(__dirname,'../setup/shortlist.html'),'utf8');
assert.equal(template.split('__CC_REPORT__').length,2);
const id='1234567890abcdef', revision='abcdef9876543210';
const source=(title,n)=>({
  title,creator:'@demo'+n,url:'https://www.youtube.com/watch?v=democlip00'+n,
  format:'long',published:'2025-03-01',views:n*1200,subscribers:230,multiple:n*2,method:'Median of six comparable uploads'
});
const a={
  key:'A',name:'Garden rescue',angle:'Save a struggling plant in a single weekend.',format:'short',
  fit:'A phone and a windowsill are enough.',risk:'Recovery may take weeks.',pilot:'Will a bent tomato seedling recover?',
  recent_creators:1,breakouts:0,signal:'Exploratory',caveats:['Only one creator.'],
  evidence:[{...source('A </script><img src=x> test',1),format:'short',views:null,subscribers:null,multiple:90,
    url:'javascript:alert(1)',thumbnail:'https://example.invalid/image.jpg'}]
};
const b={
  key:'B',name:'Tiny balcony trials',angle:'Test one gardening tip on two identical balconies.',format:'long',
  fit:'You already grow herbs and can film them after work.',risk:'Seasonal changes can skew the results.',
  pilot:'Can one clay pot keep basil alive on holiday?',recent_creators:3,breakouts:2,
  signal:'Repeated coverage',caveats:['One season only.'],competition:'Several other small channels.',
  evidence:[source('The two-pot experiment',3),source('Do jars work?',4),source('Basil in the shade',2)]
};
const c={...a,key:'C',name:'Five-minute seed swaps',evidence:[],recent_creators:0,caveats:[]};
function fragment(existing,thumbnail){
  const withImage={...b,evidence:[{...b.evidence[0],thumbnail},...b.evidence.slice(1)]};
  const options=existing?[a,withImage,c,{...c,key:'D',name:'x'.repeat(320)},{...c,key:'E',name:'Old pots'}]:[a,b,c];
  const data={id,revision,request:{route:existing?'existing':'discover'},options,as_of:'2025-03-29',
    recommendation:'B',reason:'One side-by-side test can answer a question your neighbors already ask.'};
  return template.replace('__CC_REPORT__',()=>JSON.stringify(data).replaceAll('<','\\u003c'));
}
function simulate(mode){
  window.requests=[];window.states=[];
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async value=>{
    if(window.deny)throw Error('Denied');
    window.copied=value;
  }}});
  if(mode==='absent')return;
  window.openai={
    setWidgetState:async state=>window.states.push(state),
    sendFollowUpMessage:async message=>{
      window.requests.push(message);
      if(window.reply==='cancel')return {status:'cancelled'};
      if(window.reply==='fail')throw Error('Offline');
      return new Promise(resolve=>{window.finish=resolve});
    }
  };
}
async function verify(browser,width,mode){
  const page=await browser.newPage({viewport:{width,height:960},colorScheme:width===320?'dark':'light'});
  page.setDefaultTimeout(5000);
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route(/^https?:/,route=>{errors.push('Unexpected request');return route.abort()});
  await page.evaluate(simulate,mode);
  const start='<!doctype html><html'+(mode==='local'?' data-channelcraft-local':'')+'><meta name="color-scheme" content="light dark"><style>body{margin:0}</style>';
  const initial=width===736&&mode!=='absent',dedicated=width===320;
  const card=fragment(mode==='local',await page.evaluate(()=>document.createElement('canvas').toDataURL('image/jpeg')));
  const html=start+(initial?card.replace('id="cc-shortlist"','id="cc-shortlist" data-cc-chats="dedicated"'):card);
  await page.setContent(html);
  const get=s=>page.locator('#cc-'+s);
  const chats=get('dedicated');
  const checkIntent=async on=>{
    assert.equal(await chats.isChecked(),on);
    const prompt=await get('prompt').textContent();
    assert.match(prompt,/Keep autopilot off\./);
    assert.match(prompt,on?/dedicated Codex chats.*this chat as HQ.*Operations chat after channel setup.*fresh Production chat for each video I select later/:
      /one chat, even if I previously asked for separate chats/);
  };
  const select=key=>page.locator('[data-pick="'+key+'"]').click();
  const within=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const shot=async suffix=>{
    if(process.env.CC_SCREENSHOTS&&mode==='host')await get('shortlist').screenshot({
      path:path.join(process.env.CC_SCREENSHOTS,'shortlist-'+width+suffix+'.png')
    });
  };
  assert.equal(await get('name').textContent(),b.name);
  await checkIntent(initial);
  assert.match(await get('heading').innerText(),mode==='local'?/angle/:/niche/);
  assert.equal(await page.evaluate(()=>window.states.length+window.requests.length),0);
  await within();await shot('');
  await chats.setChecked(!initial);
  await checkIntent(!initial);
  await chats.setChecked(dedicated);
  await checkIntent(dedicated);
  await within();await shot('-choice');
  await get('count').click();
  assert.match(await get('evidence').innerText(),/3,600 views/);
  assert.match(await get('evidence').innerText(),/1 Mar 2025/);
  if(mode==='local')assert(await get('evidence').locator('img').evaluate(img=>img.naturalWidth>0));
  assert.equal(await get('evidence').locator('a').first().getAttribute('href'),b.evidence[0].url);
  await within();await shot('-evidence');
  await select('C');
  assert.match(await get('evidence').innerText(),/No videos/);
  await select('A');
  assert.match(await get('evidence').innerText(),/Views unknown/);
  assert.doesNotMatch(await get('evidence').innerText(),/90×/);
  assert.match(await page.locator('[data-pick="A"]').innerText(),/—/);
  assert.equal(await get('evidence').locator('a,img').count(),0);
  assert.match(await get('evidence').innerText(),/<img src=x>/);
  assert.equal(await page.evaluate(()=>window.requests.length),0);
  await checkIntent(dedicated);
  const message=await get('prompt').textContent();
  assert.match(message,/^ChannelCraft choice · /);
  assert.deepEqual(JSON.parse(message.trim().split('\n').at(-1)),{schema:1,route:'choose',id,revision,pick:'A'});
  assert(!message.includes(a.name));
  const choose=get('choose');
  if(mode==='host'){
    await page.evaluate(()=>{window.reply='cancel'});
    await choose.click();
    assert.match(await get('status').innerText(),/Canceled/);
    await page.evaluate(()=>{window.reply='wait'});
    await choose.click();
    assert(await choose.isDisabled());
    assert(await chats.isDisabled());
    await choose.evaluate(el=>el.click());
    assert(await page.locator('[data-pick="C"]').isDisabled());
    await page.evaluate(()=>window.finish({status:'sent'}));
    assert(await choose.isDisabled());
    assert.equal(await page.evaluate(()=>window.requests.length),2);
    assert.equal(await page.evaluate(()=>window.requests.at(-1).prompt),message);
    assert.equal(await page.evaluate(()=>window.requests.at(-1).title.includes('dedicated Codex chats')),dedicated);
    const state=await page.evaluate(()=>window.states.at(-1));
    assert.equal(state.modelContent,null);
    assert.equal(state.privateContent.dedicated,dedicated);
    await page.evaluate(s=>{window.openai.widgetState=s},state);
    await page.setContent(html);
    assert(await choose.isDisabled());
    await checkIntent(dedicated);
    assert.equal(await get('prompt').textContent(),message);
    await page.evaluate(s=>{
      s.privateContent.dedicated='true';
      s.privateContent.submitted='';
      window.dispatchEvent(new CustomEvent('openai:set_globals',{detail:{globals:{widgetState:s}}}));
    },state);
    assert(await choose.isDisabled());
    await chats.setChecked(!dedicated);
    assert(await choose.isEnabled());
    await chats.setChecked(dedicated);
    assert(await choose.isDisabled());
    assert.equal(await get('name').innerText(),a.name);
    await select('B');
    await page.evaluate(s=>{
      s.privateContent.revision='other';
      window.dispatchEvent(new CustomEvent('openai:set_globals',{detail:{globals:{widgetState:s}}}));
      window.reply='fail';
    },state);
    assert.equal(await get('name').innerText(),b.name);
    await choose.click();
    assert.match(await choose.innerText(),/Copy/);
    assert.equal(await page.evaluate(()=>window.requests.length),3);
    await choose.click();
    assert.equal(await page.evaluate(()=>window.copied),await get('prompt').textContent());
    assert.equal(await page.evaluate(()=>window.requests.length),3);
  }else{
    assert.match(await choose.innerText(),/Copy/);
    await choose.click();
    assert.equal(await page.evaluate(()=>window.copied),message);
    await page.evaluate(()=>{window.deny=true});
    await choose.click();
    assert(await get('prompt').isVisible());
    assert.equal(await page.evaluate(()=>getSelection().toString().trim()),message);
    if(mode==='local'){await select('D');await within()}
    assert.equal(await page.evaluate(()=>window.requests.length+window.states.length),0);
  }
  await within();assert.deepEqual(errors,[]);
  await page.close();
  console.log('shortlist',mode,width,'passed');
}
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    for(const mode of ['host','local','absent'])await Promise.all([320,736].map(w=>verify(browser,w,mode)));
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
