// Optional development test. Requires local Playwright and Chrome. No live chat is contacted.
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');
const kit = path.resolve(__dirname, '..');
const fragment = fs.readFileSync(path.join(kit, 'setup/onboarding.html'), 'utf8');
const layouts = [[320, 'dark'], [736, 'light']];
const example = 'Cozy corners & music “tests” 🧵 <b>one lamp</b>';
const lastLine = text => JSON.parse(text.trim().split('\n').pop());

async function verify(browser, [width, theme], mode) {
  // A host may reflect a prior explicit request. Exercise overriding it in both directions.
  const initial=mode==='host'&&width===736, dedicated=width===320;
  const card=initial?fragment.replace('id="cc-first-idea"','id="cc-first-idea" data-cc-chats="dedicated"'):fragment;
  const page = await browser.newPage({viewport: {width, height: 1024}, colorScheme:theme});
  page.setDefaultTimeout(4500);
  const errors = [];
  page.on('pageerror', err => errors.push(err.message));
  page.on('request', req => { if (/^https?:/.test(req.url())) errors.push('Unexpected network request'); });
  // Use a test stub in the page. It records arguments only and cannot reach a live session.
  function mock(mockType){
    window.requests = [];
    window.saved = [];
    Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{
      writeText: async text=>{ if(window.denyCopy) throw Error('clipboard denied'); window.copied=text; }
    }});
    if(mockType==='absent') return;
    window.openai = {
      setWidgetState: async value => { window.saved.push(value); },
      sendFollowUpMessage: async msg => {
        window.requests.push(msg);
        if(window.reply==='cancel') return {status:'cancelled'};
        if(window.reply==='fail') throw Error('unavailable');
        if(window.reply==='wait') return new Promise(resolve => { window.finish = resolve; });
        return {status:'sent'};
      }
    };
  }
  if(mode==='browser'){
    await page.addInitScript(mock,mode);
    await page.goto(pathToFileURL(path.join(kit,'setup/start.html')).href);
  }else{
    await page.evaluate(mock, mode);
    await page.setContent('<!doctype html><meta name="color-scheme" content="light dark"><style>body{margin:0}</style>'+card);
  }
  const button = id => page.locator('#cc-'+id);
  const chats=button('dedicated');
  const checkIntent=async (on,discovery)=>{
    assert.equal(await chats.isChecked(),on);
    const message=await button('prompt').textContent();
    assert.match(message,/Keep autopilot off\./);
    if(!on){
      assert.match(message,/one chat, even if I previously asked for separate chats/);
    }else if(discovery){
      assert.match(message,/dedicated Codex chats after I confirm a direction.*shortlist.*Do not create any chats yet/);
      assert.doesNotMatch(message,/create an Operations chat/);
    }else{
      assert.match(message,/dedicated Codex chats.*this chat as HQ.*Operations chat after channel setup.*fresh Production chat for each video I select later/);
    }
  };
  const count = () => page.evaluate(()=>window.requests.length);
  const within = async () => {
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
    assert.equal(await page.locator('[data-pane]:visible').count(),1);
  };
  await within();
  if(process.env.CC_SCREENSHOTS && mode==='host'){
    await page.locator('#cc-first-idea').screenshot({path:path.join(process.env.CC_SCREENSHOTS,'step1-'+width+'.png')});
  }
  const lane = name => page.locator('[data-route="'+name+'"]');
  const answer = async () => lastLine(await button('prompt').textContent());
  const back = async name => page.locator('[data-prev="'+name+'"]').click();
  await lane('discover').click();
  await within();
  assert.equal(await button('story-seed').inputValue(),'');
  await button('surprise').click();
  await page.locator('[data-kind="decide"]').click();
  const openBrief={schema:1,route:'discover',interests:'',style:'decide',format:'decide',time:'decide',budget:'free'};
  assert.deepEqual(await answer(),openBrief);
  await checkIntent(initial,true);
  await chats.setChecked(!initial);
  await checkIntent(!initial,true);
  await chats.setChecked(dedicated);
  await checkIntent(dedicated,true);
  assert.deepEqual(await answer(),openBrief);
  await within();
  await button('time').selectOption('light');
  await button('budget').selectOption('flexible');
  await page.locator('[data-format="long"]').click();
  if(process.env.CC_SCREENSHOTS && mode==='host'){
    await page.locator('#cc-first-idea').screenshot({path:path.join(process.env.CC_SCREENSHOTS,'discover-'+width+'.png')});
  }
  assert.deepEqual(await answer(),{...openBrief,time:'light',budget:'flexible',format:'long'});
  assert.equal(await count(),0);
  if(mode==='host'){
    await page.evaluate(()=>{window.reply='cancel'});
    await button('go').click();
    assert.equal(await count(),1);
    assert.match(await button('status').innerText(),/Canceled/);
    await page.evaluate(()=>{window.reply='ok'});
    await button('go').click();
    assert.equal(await count(),2);
    assert.equal(await page.evaluate(()=>window.requests.at(-1).prompt),await button('prompt').textContent());
    assert(await button('go').isDisabled());
    await chats.setChecked(!dedicated);
    assert(await button('go').isEnabled());
    await chats.setChecked(dedicated);
    assert(await button('go').isDisabled());
    await page.evaluate(()=>{window.requests.length=0});
  }else{
    await button('go').click();
    assert.equal(await page.evaluate(()=>window.copied),await button('prompt').textContent());
  }
  await back('1');await back('0');
  await button('story-seed').fill(example);
  await button('forward').click();
  await page.locator('[data-kind="faceless"]').click();
  assert.equal((await answer()).interests,example);
  await back('1');await back('0');await back('start');
  await lane('existing').click();
  assert.equal(await button('story-seed').inputValue(),'');
  await button('forward').click();
  assert(await button('starter-error').innerText());
  await button('story-seed').fill('@publicDemo');
  await button('forward').click();
  await page.locator('[data-kind="host"]').click();
  await checkIntent(dedicated,true);
  assert.deepEqual(await answer(),{...openBrief,route:'existing',interests:'@publicDemo',style:'host'});
  await within();
  assert.equal(await count(),0);
  await back('1');await back('0');await back('start');
  await lane('idea').click();
  await button('forward').click();
  assert(await button('starter-error').innerText());
  await button('example').click();
  await button('story-seed').fill(example);
  await button('story-seed').press('Enter');
  await within();
  for(const style of ['host','faceless','screen','hybrid','decide']){
    await page.locator('[data-kind="'+style+'"]').click();
    assert.equal(await button('summary').textContent(), example);
    assert.equal(await page.locator('#cc-summary b').count(),0);
    for(const format of ['short','long','decide']){
      await page.locator('[data-format="'+format+'"]').click();
      assert.deepEqual(lastLine(await button('prompt').textContent()),{schema:1,idea:example,style,format});
      await within();
    }
    await page.locator('[data-prev="1"]').click();
  }
  assert.equal(await count(),0);
  await page.locator('[data-prev="0"]').click();
  assert.equal(await button('story-seed').inputValue(),example);
  await button('forward').click();
  if(process.env.CC_SCREENSHOTS && mode==='host'){
    await page.locator('#cc-first-idea').screenshot({path:path.join(process.env.CC_SCREENSHOTS,'step2-'+width+'.png')});
  }
  await page.locator('[data-kind="faceless"]').click();
  await page.locator('[data-format="short"]').click();
  await chats.setChecked(!dedicated);
  await checkIntent(!dedicated,false);
  await chats.setChecked(dedicated);
  await checkIntent(dedicated,false);
  assert.deepEqual(await answer(),{schema:1,idea:example,style:'faceless',format:'short'});
  await within();
  const expected = await button('prompt').textContent();
  if(mode==='host'){
    assert.match(await button('go').innerText(),/build it/i);
    if(process.env.CC_SCREENSHOTS){
      await page.locator('#cc-first-idea').screenshot({path:path.join(process.env.CC_SCREENSHOTS,'step3-'+width+'.png')});
    }
    await page.evaluate(()=>{window.reply='cancel'});
    await button('go').click();
    assert.match(await button('status').innerText(), /Canceled/);
    assert.equal(await count(),1);
    await page.evaluate(()=>{window.reply='wait'});
    await button('go').click();
    assert(await button('go').isDisabled());
    assert(await chats.isDisabled());
    await button('go').evaluate(el=>el.click());
    assert.equal(await count(),2);
    await page.evaluate(()=>window.finish({status:'sent'}));
    assert(await button('go').isDisabled());
    const last = await page.evaluate(()=>window.requests.at(-1));
    assert.equal(last.prompt,expected);
    assert(last.title);
    assert.equal(last.title.includes('dedicated Codex chats'),dedicated);
    const state = await page.evaluate(()=>window.saved.at(-1));
    assert.equal(state.modelContent,null);
    assert.equal(state.privateContent.dedicated,dedicated);
    const restored = await browser.newPage({viewport:{width,height:1024},colorScheme:theme});
    await restored.evaluate(mock,mode);
    await restored.evaluate(s=>{window.openai.widgetState=s},state);
    await restored.setContent(card);
    assert.equal(await restored.locator('#cc-dedicated').isChecked(),dedicated);
    assert.equal(await restored.locator('#cc-prompt').textContent(),expected);
    assert(await restored.locator('#cc-go').isDisabled());
    assert.equal(await restored.evaluate(()=>window.requests.length+window.saved.length),0);
    if(!initial){
      await restored.evaluate(s=>{
        delete s.privateContent.dedicated;
        s.privateContent.submitted=s.privateContent.submitted.split('\n').filter(line=>!line.includes('Keep autopilot off.')).join('\n');
        window.dispatchEvent(new CustomEvent('openai:set_globals',{detail:{globals:{widgetState:s}}}));
      },state);
      assert.equal(await restored.locator('#cc-dedicated').isChecked(),false);
      assert(await restored.locator('#cc-go').isDisabled());
    }
    await restored.close();
    await page.evaluate(s=>window.dispatchEvent(new CustomEvent('openai:set_globals',{detail:{globals:{widgetState:s}}})),state);
    await page.evaluate(s=>{
      s.privateContent.dedicated='true';
      s.privateContent.submitted='';
      window.dispatchEvent(new CustomEvent('openai:set_globals',{detail:{globals:{widgetState:s}}}));
    },state);
    assert(await button('go').isDisabled());
    await checkIntent(dedicated,false);
    assert.equal(await count(),2);
    await page.locator('[data-format="long"]').click();
    await page.evaluate(()=>{window.reply='fail'});
    await button('go').click();
    assert.match(await button('go').innerText(),/Copy/);
    assert.equal(await count(),3);
    assert.match(await button('status').innerText(),/nothing appeared/);
    await button('go').click();
    assert.equal(await page.evaluate(()=>window.copied),await button('prompt').textContent());
    assert.equal(await count(),3);
  }else{
    assert.match(await button('go').innerText(),/Copy/);
    await button('go').click();
    assert.equal(await page.evaluate(()=>window.copied),expected);
    await page.evaluate(()=>{window.denyCopy=true});
    await button('go').click();
    assert(await button('prompt').isVisible());
    assert.equal(await page.evaluate(()=>window.getSelection().toString().trim()), expected);
    await within();
    if(mode==='browser'){
      const [file]=await Promise.all([page.waitForEvent('download'),button('save').click()]);
      assert.equal(fs.readFileSync(await file.path(),'utf8'), expected);
      assert.deepEqual(await page.evaluate(()=>window.saved),[]);
    }
    assert.equal(await count(),0);
  }
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(mode, width, theme, 'passed');
}

(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    for(const mode of ['host','browser','absent']){
      await Promise.all(layouts.map(view=>verify(browser,view,mode)));
    }
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
