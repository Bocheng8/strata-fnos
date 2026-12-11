/* Isolated application test, never attaches to the user's existing browser/profile. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {execFileSync}=require('node:child_process');
const playwright=require(process.env.STRATA_PLAYWRIGHT || '../.ci-tools/node_modules/playwright');

(async()=>{
  let host=process.env.STRATA_TEST_HOST_URL, viewer=process.env.STRATA_TEST_VIEWER_URL, httpCredentials;
  if(!host){
    const ports=JSON.parse(execFileSync('docker',['exec','strata-test','cat','/data/runtime/ports.json'],{encoding:'utf8'}));
    host=`http://127.0.0.1:${ports.host}`;
    viewer=`http://127.0.0.1:${ports.ui}/app/stratanas/`;
    const access=execFileSync('docker',['exec','strata-test','cat','/data/access.txt'],{encoding:'utf8'});
    httpCredentials={username:'strata',password:access.match(/Desktop password: (.+)/)[1]};
  }
  const output=process.env.STRATA_SCREENSHOT_DIR || 'evidence/ui';fs.mkdirSync(output,{recursive:true});
  const browser=await playwright.chromium.launch({headless:true,...(process.env.STRATA_TEST_BROWSER?{executablePath:process.env.STRATA_TEST_BROWSER}:{})});
  try{
    const context=await browser.newContext({viewport:{width:1920,height:1080},deviceScaleFactor:1,locale:'zh-CN',httpCredentials});
    const page=await context.newPage();
    await page.goto(viewer,{waitUntil:'domcontentloaded'});
    await page.locator('#nas-tutorial-dialog').waitFor();
    const guide=page.frameLocator('#nas-tutorial-dialog iframe');
    await guide.locator('#title').filter({hasText:'欢迎使用 Strata'}).waitFor();
    await guide.locator('#shot').evaluate(img=>img.decode());
    await page.screenshot({path:path.join(output,'tutorial.jpg'),type:'jpeg',quality:92});
    // Closing through Escape records dismissal too.
    await page.keyboard.press('Escape');await page.locator('#nas-tutorial-dialog').waitFor({state:'detached'});
    await page.reload();assert.equal(await page.locator('#nas-tutorial-dialog').count(),0,'Tutorial reopened after closing');
    if(await page.getByRole('button',{name:'授权模型文件夹'}).isVisible())
      await page.screenshot({path:path.join(output,'authorization.jpg'),type:'jpeg',quality:92});
    await page.getByRole('button',{name:'查看 Strata 使用教程'}).click();
    await guide.locator('#dots button').last().waitFor();
    await guide.getByRole('button',{name:'跳过教程',exact:true}).click();
    await page.locator('#nas-tutorial-dialog').waitFor({state:'detached'});
    await page.reload();assert.equal(await page.locator('#nas-tutorial-dialog').count(),0,'Tutorial reopened after skipping');
    await page.getByRole('button',{name:'查看 Strata 使用教程'}).click();
    await guide.locator('#dots button').last().waitFor();
    const steps=await guide.locator('#dots button').count();assert.equal(steps,6);
    for(let i=0;i<steps;i++){
      await guide.locator('#shot').evaluate(img=>img.decode());
      assert.ok(await guide.locator('#shot').evaluate(img=>img.naturalWidth>=1280),'Missing real tutorial screenshot');
      assert.equal(await guide.locator('#dots button[aria-current="step"]').count(),1);
      await guide.locator('#next').click();
    }
    await page.locator('#nas-tutorial-dialog').waitFor({state:'detached'});
    await page.reload();assert.equal(await page.locator('#nas-tutorial-dialog').count(),0,'Tutorial reopened after completing');
    // Capture the actual authorization page only when testing the unapproved fixture/container.
    if(await page.getByRole('button',{name:'授权模型文件夹'}).isVisible())
      await page.screenshot({path:path.join(output,'authorization.jpg'),type:'jpeg',quality:92});
    await page.goto(host,{waitUntil:'domcontentloaded'});
    await page.waitForTimeout(1800);
    for(let i=0;i<4;i++){
      const skip=page.getByRole('button',{name:/Go straight to the app|直接进入应用|Continue without an engine|不安装引擎[，,]?继续|不使用引擎继续/}).first();
      try{await skip.waitFor({state:'visible',timeout:15000});}catch{break;}
      await skip.click();await page.waitForTimeout(600);
      if(!await page.locator('.setupmodal').isVisible())break;
    }
    await page.locator('.setupmodal').waitFor({state:'hidden',timeout:30000});
    for(const route of ['chat','models','serving','monitor','settings']){
      await page.goto(host+'/#/'+route,{waitUntil:'domcontentloaded'});
      await page.waitForTimeout(1500);
      await page.screenshot({path:path.join(output,route+'.jpg'),type:'jpeg',quality:92});
    }
    await page.getByRole('tab',{name:'使用教程',exact:true}).click();
    const nativeGuide=page.locator('.fnos-guide');
    await nativeGuide.getByRole('heading',{name:'欢迎使用 Strata'}).waitFor();
    await nativeGuide.getByRole('button',{name:'下一步',exact:true}).click();
    await nativeGuide.getByRole('heading',{name:'先授权模型文件夹'}).waitFor();
    await page.getByRole('tab',{name:'赞赏支持',exact:true}).click();
    const support=page.locator('.fnos-page');
    await support.getByRole('heading',{name:'微信赞赏'}).waitFor();
    const sizes=await support.locator('.fnos-support-card img').evaluateAll(async imgs=>{
      await Promise.all(imgs.map(i=>i.decode()));
      return imgs.map(i=>({width:i.getBoundingClientRect().width,height:i.getBoundingClientRect().height,ok:i.naturalWidth>0}));
    });
    assert.equal(sizes.length,3);assert.ok(sizes.every(s=>s.ok&&Math.abs(s.width-sizes[0].width)<1&&Math.abs(s.height-sizes[0].height)<1),JSON.stringify(sizes));
    // Narrow windows must retain navigation and visible next/previous controls.
    await page.setViewportSize({width:760,height:700});
    await page.getByRole('tab',{name:'使用教程',exact:true}).click();
    await nativeGuide.getByRole('button',{name:'下一步',exact:true}).click();
    await nativeGuide.getByRole('heading',{name:'先授权模型文件夹'}).waitFor();
    console.log('Native settings tutorial/support, carousel close/skip/complete persistence, bundled screenshots and QR layout: PASS');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
