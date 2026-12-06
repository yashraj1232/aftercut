const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const {spawnSync}=require('node:child_process');
const base=process.env.AFTERCUT_TEST_URL||'http://127.0.0.1:8768';
const app=path.resolve(__dirname,'..');
const artifacts=path.join(app,'runtime','test-artifacts');
fs.mkdirSync(artifacts,{recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 try {
  const page=await browser.newPage({viewport:{width:1440,height:1000},acceptDownloads:true});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  for(const route of ['/','/features','/how-it-works','/pricing','/login','/signup','/forgot-password',
    '/dashboard','/projects','/settings','/billing','/admin','/contact','/feedback','/faq','/privacy','/terms','/copyright','/maintenance']){
   const response=await page.goto(base+route);
   assert.equal(response.status(),200,route);
   await page.waitForSelector('h1');
   assert(!(await page.locator('h1').textContent()).includes('couldn’t'),route);
  }
  assert.equal((await page.goto(base+'/missing-page')).status(),404);
  await page.goto(base+'/');
  await page.waitForSelector('h1');
  await page.evaluate(()=>document.fonts.ready);
  await page.screenshot({path:path.join(artifacts,'landing-desktop.png'),fullPage:true});
  await page.setViewportSize({width:390,height:844});
  for(const route of ['/','/pricing','/dashboard','/login','/studio']){
   await page.goto(base+route);
   await page.waitForSelector('h1');
   assert.equal(await page.evaluate(()=>document.body.scrollWidth>innerWidth),false,route+' overflow');
  }
  await page.screenshot({path:path.join(artifacts,'studio-mobile.png'),fullPage:true});
  await page.setViewportSize({width:1440,height:1000});
  await page.goto(base+'/studio');
  await page.locator('#demo-button').click();
  await page.waitForFunction(()=>!document.getElementById('highlights').hidden||
    !document.getElementById('upload-error').hidden,null,{timeout:180000});
  assert.equal(await page.locator('#upload-error').isVisible(),false,await page.locator('#upload-error').textContent());
  await page.waitForFunction(()=>document.getElementById('player').readyState>=2);
  await page.locator('#quality').selectOption('720');
  await page.locator('#export-button').click();
  await page.locator('#download-mp4').waitFor({timeout:180000});
  const downloading=page.waitForEvent('download');
  await page.locator('#download-mp4').click();
  const file=path.join(artifacts,'browser-export.mp4');
  await (await downloading).saveAs(file);
  const probe=spawnSync('ffprobe',['-v','error','-select_streams','v:0','-show_entries','stream=width,height,codec_name','-of','json',file],{encoding:'utf8'});
  assert.equal(probe.status,0);
  assert.deepEqual(JSON.parse(probe.stdout).streams[0],{codec_name:'h264',width:720,height:1280});
  const cancelled=await page.request.post(base+'/api/demo',{data:{length:5,count:1,captions:false,profile:'balanced'}});
  const job=await cancelled.json();
  await page.request.post(base+'/api/projects/'+job.id+'/cancel',{data:{}});
  let terminal;
  for(let i=0;i<60;i++){
   terminal=await (await page.request.get(base+'/api/projects/'+job.id)).json();
   if(['cancelled','error'].includes(terminal.state))break;
   await new Promise(r=>setTimeout(r,500));
  }
  assert.equal(terminal.state,'cancelled',JSON.stringify(terminal));
  assert.equal((await page.request.post(base+'/api/projects/'+job.id+'/delete',{data:{}})).status(),200);
  assert.equal((await page.request.get(base+'/api/projects/'+job.id)).status(),404);
  assert.equal((await page.request.post(base+'/api/billing/checkout',{data:{provider:'razorpay'}})).status(),403);
  await page.goto(base+'/dashboard');
  await page.waitForSelector('.project-row');
  await page.screenshot({path:path.join(artifacts,'dashboard-desktop.png'),fullPage:true});
  assert.deepEqual(errors,[]);
  console.log('PASS 19 pages, 404, mobile layouts, real synthetic clipping, playback, 720p download, cancel, deletion, payment lock, dashboard; no JS errors.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
