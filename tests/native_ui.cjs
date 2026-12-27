const assert=require('node:assert/strict'),fs=require('node:fs'),http=require('node:http'),path=require('node:path');
const {chromium}=require('../.ci-tools/node_modules/playwright');
const base=path.resolve('evidence/native'),env=JSON.parse(fs.readFileSync(base+'/env.json'));
// Test-only HTTP bridge emulates fnOS forwarding to app.sock. No desktop/VNC/container involved.
const server=http.createServer((req,res)=>{
  if(req.url==='/test-desktop'){
    res.writeHead(200,{'content-type':'text/html'});
    return res.end('<iframe src="/app/stratanas/"></iframe>');
  }
  const r=http.request({socketPath:env.TRIM_APPDEST+'/app.sock',path:req.url,method:req.method,headers:{...req.headers,host:'gateway.internal','x-trim-userid':'1000','x-trim-isadmin':'true','sec-fetch-site':''}},up=>{res.writeHead(up.statusCode,up.headers);up.pipe(res);});
  req.pipe(r);r.on('error',e=>{res.writeHead(502);res.end(String(e));});res.on('close',()=>r.destroy());
});
(async()=>{
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const url=`http://127.0.0.1:${server.address().port}/app/stratanas/`;
  const browser=await chromium.launch({headless:true,args:[
    '--no-proxy-server','--host-resolver-rules=MAP strata-nas.test 127.0.0.1',
  ]});
  try{
    const context=await browser.newContext({viewport:{width:1920,height:1080},locale:'zh-CN'}),page=await context.newPage();
    const httpPage=await context.newPage();
    const httpRoot=`http://strata-nas.test:${server.address().port}`;
    await httpPage.goto(httpRoot+'/test-desktop');
    const httpFrame=httpPage.frame({url:httpRoot+'/app/stratanas/'});
    assert.ok(httpFrame);
    assert.equal(await httpFrame.evaluate(()=>isSecureContext),false);
    assert.match(await httpFrame.evaluate(()=>crypto.randomUUID()),/^[\da-f]{8}-[\da-f]{4}-4[\da-f]{3}-[89ab][\da-f]{3}-[\da-f]{12}$/);
    assert.equal(await httpPage.evaluate(()=>typeof crypto.randomUUID),'undefined');
    const photo='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+XK9sAAAAASUVORK5CYII=';
    const uploaded=await httpFrame.evaluate(async base64=>{
      const bytes=Uint8Array.from(atob(base64),ch=>ch.charCodeAt(0));
      const token=document.querySelector('meta[name="strata-token"]').content;
      const response=await fetch('/api/chat/upload?sessionId=fnos-picture-test&name=photo.png',{
        method:'POST',headers:{'content-type':'image/png','x-strata-token':token},body:bytes,
      });
      if(!response.ok)throw Error(`${response.status} ${await response.text()}`);
      const {files}=await response.json();
      const picture=await fetch(files[0].url);
      if(!picture.ok)throw Error(`Picture retrieval returned ${picture.status}`);
      return btoa(String.fromCharCode(...new Uint8Array(await picture.arrayBuffer())));
    },photo);
    assert.equal(uploaded,photo);
    const photoSource=require('node:module').stripTypeScriptTypes(fs.readFileSync('ui/NasChatPhoto.ts','utf8'));
    const normalized=await httpFrame.evaluate(async ({source,base64})=>{
      const {prepareNasChatPhoto}=await import('data:text/javascript,'+encodeURIComponent(source));
      const bytes=Uint8Array.from(atob(base64),char=>char.charCodeAt(0));
      const original=await prepareNasChatPhoto(new File([bytes],'手机照片.png',{type:''}));
      const padded=new Uint8Array(2*1024*1024+1);padded.set(bytes);
      const large=await prepareNasChatPhoto(new File([padded],'截图.png',{type:'image/png'}));
      return {original:original.type,large:large.type,size:large.size};
    },{source:photoSource,base64:photo});
    assert.equal(normalized.original,'image/png');assert.equal(normalized.large,'image/jpeg');
    assert.ok(normalized.size>0&&normalized.size<=2*1024*1024);
    await httpPage.close();
    const errors=[];page.on('pageerror',e=>errors.push(e.message));
    await page.goto(url,{waitUntil:'domcontentloaded'});
    assert.equal(await page.evaluate(()=>globalThis.__STRATA_HOST__),'/app/stratanas','Native API prefix did not load');
    const setup=await page.evaluate(async()=>{const r=await fetch('/api/setup');return {status:r.status,body:await r.json()};});
    assert.equal(setup.status,200);assert.equal(setup.body.app.version,'0.2.44');
    const first=page.locator('.fnos-first-visit');await first.waitFor();
    await first.getByRole('heading',{name:'欢迎使用 Strata'}).waitFor();
    await first.locator('img').evaluate(i=>i.decode());
    await first.getByRole('button',{name:'跳过教程'}).click();
    await page.reload();await first.waitFor({state:'detached'});
    for(let i=0;i<4;i++){
      const skip=page.getByRole('button',{name:/Go straight to the app|直接进入应用|Continue without an engine|不安装引擎[，,]?继续|不使用引擎继续/}).first();
      try{await skip.waitFor({state:'visible',timeout:15000});}catch{break;}
      await skip.click();await page.waitForTimeout(600);
      if(!await page.locator('.setupmodal').isVisible())break;
    }
    await page.locator('.setupmodal').waitFor({state:'hidden',timeout:30000});
    await page.goto(url+'#/skills');
    await page.getByRole('button',{name:/^(添加技能|Add skill)$/}).first().click();
    const picker=page.getByRole('dialog',{name:'选择 NAS 文件或文件夹'});
    await picker.waitFor();
    await picker.getByRole('button',{name:'📁 '+path.join(base,'models'),exact:true}).click();
    await picker.getByRole('button',{name:'📁 ui-skill',exact:true}).click();
    await picker.getByRole('button',{name:'使用所选路径',exact:true}).click();
    await page.getByRole('heading',{name:'Ui skill',exact:true}).waitFor();
    assert.ok(fs.existsSync(path.join(base,'data/workspace/skills/ui-skill/SKILL.md')));
    await page.goto(url+'#/models/local');
    await page.getByRole('button',{name:/^(选择文件夹|Choose folder)$/}).click();
    await picker.waitFor();
    await picker.getByRole('button',{name:'📁 '+path.join(base,'models'),exact:true}).click();
    await picker.getByRole('button',{name:'使用所选路径',exact:true}).click();
    await picker.waitFor({state:'hidden'});
    await assert.doesNotReject(()=>page.locator('.use-files input').first().waitFor());
    await page.waitForFunction(expected=>document.querySelector('.use-files input')?.value===expected,path.join(base,'models'));
    await page.goto(url+'#/chat');
    await page.route('**/native/ads', route=>route.fulfill({json:{slides:[]}}));
    await page.reload();
    const carousel=page.locator('.nav .fnos-carousel');
    await carousel.locator('.fnos-carousel__slide[aria-hidden="false"] img').waitFor();
    await carousel.locator('.fnos-carousel__slide[aria-hidden="false"]').getByAltText('Basalt 飞牛版介绍').waitFor({timeout:4500});
    assert.equal(await carousel.locator('.fnos-carousel__slide[aria-hidden="false"] a').count(),0);
    await carousel.getByRole('button',{name:'Basalt 飞牛版介绍'}).click();
    await carousel.locator('.fnos-carousel__slide[aria-hidden="false"]').getByAltText('Basalt 飞牛版介绍').evaluate(img=>img.decode());
    await page.unroute('**/native/ads');
    await page.route('**/native/ads', route=>route.fulfill({json:{slides:[
      {image:'/app/stratanas/fnos/promos/basalt.jpg',href:'https://example.org/',alt:'广告链接'},
      {image:'/app/stratanas/fnos/promos/radiance.jpg',href:null,alt:'无链接广告'}
    ]}}));
    await page.reload();
    const ad=carousel.getByRole('link',{name:'广告链接'});
    assert.equal(await ad.getAttribute('target'),'_blank');
    assert.equal(await ad.getAttribute('href'),'https://example.org/');
    await carousel.getByRole('button',{name:'无链接广告'}).click();
    await carousel.locator('.fnos-carousel__slide[aria-hidden="false"]').getByAltText('无链接广告').waitFor();
    assert.equal(await carousel.locator('.fnos-carousel__slide[aria-hidden="false"] a').count(),0);
    await page.unroute('**/native/ads');
    await page.route('**/native/ads', route=>route.fulfill({json:{slides:[]}}));
    const icon=page.locator('svg.st-icon use').first();await icon.waitFor({state:'attached'});
    const href=await icon.getAttribute('href');assert.ok(href.startsWith('/app/stratanas/icons/'),href);
    const sprite=await page.request.get(new URL(href.split('#')[0],url).href);assert.equal(sprite.status(),200);assert.ok((await sprite.text()).includes('<symbol'));
    fs.mkdirSync('evidence/native-ui',{recursive:true});
    for(const route of ['chat','models','serving','monitor','settings']){
      await page.goto(url+'#/'+route);await page.waitForTimeout(1500);
      if(route==='models'){
        const engines=page.getByRole('region',{name:'推理引擎更新'});
        await engines.getByLabel('选择已下载的引擎包').waitFor();
        await page.route('**/api/updates/check',r=>r.fulfill({json:{engine:{status:'available',canInstall:true,latestVersion:'0.1.96',message:'Official signed test offer'}}}));
        await engines.getByRole('button',{name:'检查官方引擎更新'}).click();
        await engines.getByText(/Official signed test offer/).waitFor();
        assert.equal(await engines.getByRole('button',{name:'在线下载并更新引擎'}).isEnabled(),true);
        await page.unroute('**/api/updates/check');
        const panel=page.locator('.fnos-mirrors:visible').first();
        await panel.locator('summary').click({timeout:10000});
        await panel.getByText(/HF 镜像仅用于模型下载/).waitFor();
        await panel.locator('input').fill('https://mirror.example.com/hf/');
        await panel.getByText('添加并选用').click();
        await panel.getByText(/已保存/).waitFor({timeout:5000});
        assert.equal(await panel.locator('select').inputValue(),'https://mirror.example.com/hf');
        await panel.getByText('移除所选源').click();
        await panel.locator('option[value="https://mirror.example.com/hf"]').waitFor({state:'detached'});
        await panel.locator('summary').click();
      }
      await page.screenshot({path:`evidence/native-ui/${route}.jpg`,type:'jpeg',quality:92});
    }
    await page.goto(url+'#/chat');
    const supportLink=page.locator('.fnos-support-link');
    await supportLink.waitFor({timeout:10000});
    assert.ok(await supportLink.evaluate(el=>el.nextElementSibling?.querySelector('.nav__more')!==null));
    const more=page.locator('.nav__more');
    await more.click();
    const menu=page.getByRole('menu');
    await menu.getByRole('menuitem',{name:/监控|Monitor/}).waitFor();
    await menu.getByRole('menuitem',{name:/下载|Downloads/}).click();
    const downloads=page.getByRole('dialog',{name:/下载|Downloads/});
    await downloads.waitFor();
    await downloads.getByRole('button',{name:/关闭|Close/}).last().click();
    await supportLink.click();
    await page.locator('.fnos-settings-index .fnos-carousel').waitFor();
    await page.getByRole('tab',{name:/^(外观|Appearance)$/}).click();
    await page.getByText('页面缩放',{exact:true}).waitFor();
    await page.getByText('阅读字号',{exact:true}).waitFor();
    const interfaceFont=page.getByRole('combobox',{name:'界面字号',exact:true});
    await interfaceFont.selectOption('1.2');
    assert.equal(await page.evaluate(()=>document.documentElement.style.getPropertyValue('--fnos-font-scale')),'1.2');
    assert.equal(await page.evaluate(()=>localStorage.getItem('fnos.interface-font.v1')),'1.2');
    await interfaceFont.selectOption('1');
    assert.equal(await page.getByText(/自动检查更新|Check for updates automatically/).count(),0);
    await page.getByRole('tab',{name:'赞赏支持',exact:true}).click();
    await page.locator('.fnos-support-card').first().waitFor({timeout:10000});
    await page.getByRole('tab',{name:'使用教程',exact:true}).click();
    const guide=page.locator('.fnos-guide');await guide.getByRole('heading',{name:'欢迎使用 Strata'}).waitFor();
    await guide.getByRole('button',{name:'下一步',exact:true}).click();await guide.getByRole('heading',{name:'先授权模型文件夹'}).waitFor();
    await page.getByRole('tab',{name:'赞赏支持',exact:true}).click();
    await page.getByText('你的一份肯定是我不断更新的动力',{exact:true}).waitFor();
    const sizes=await page.locator('.fnos-support-card img').evaluateAll(async a=>{await Promise.all(a.map(i=>i.decode()));return a.map(i=>[i.naturalWidth,i.getBoundingClientRect().height]);});
    assert.equal(sizes.length,3);assert.ok(sizes.every(s=>s[0]>0&&Math.abs(s[1]-sizes[0][1])<1));
    await page.setViewportSize({width:390,height:844});await page.goto(url+'#/chat');await page.waitForTimeout(1500);
    await page.screenshot({path:'evidence/native-ui/mobile.jpg'});
    assert.equal(errors.length,0,errors.join('\n'));
    console.log('PASS: native original React UI, prefix assets/API/token, tutorial persistence, settings, QR alignment, desktop and phone viewport');
  }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);server.close();process.exitCode=1;});
