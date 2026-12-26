// Run against a fresh disposable database with automatic scans disabled.
const assert = require('node:assert/strict')
const { chromium } = require('playwright-core')

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH})
  try {
    const p = await browser.newPage({colorScheme:"light",viewport:{width:1366,height:920}})
    p.setDefaultTimeout(8000)
    await p.goto(process.env.TEST_URL || 'http://127.0.0.1:8790')
    await p.waitForSelector('tbody tr')
    const fs = require('node:fs')
    const capture = async name => {
      if (process.env.CAPTURE==='1') {
        fs.mkdirSync('docs/images',{recursive:true})
        await p.screenshot({path:'docs/images/'+name+'.png',fullPage:true})
      }
    }
    await capture('overview')
    await p.click('#theme')
    await p.reload()
    await p.waitForSelector('tbody tr')
    assert.equal(await p.locator('html').getAttribute('data-theme'),'dark')
    await capture('dark')
    await p.click('[data-page="Providers"]')
    assert.match(await p.innerText('#view'), /Disabled/)
    await p.click('[data-page="Overview"]')
    await p.setViewportSize({width:390,height:844})
    await capture('mobile')
    await p.setViewportSize({width:1366,height:920})
    await p.click('#theme')
    await p.fill('#q','ZeroGPU')
    assert.equal(await p.locator('tbody tr').count(),1)
    await p.click('.name')
    await p.selectOption('#fit','Eligible')
    await p.waitForFunction(()=>document.querySelector('tbody').innerText.includes('Eligible'))
    await p.selectOption('#registration','Registered')
    await p.waitForFunction(()=>document.querySelector('tbody').innerText.includes('Registered'))
    await p.fill('#personal','2099-02-07')
    await p.waitForFunction(()=>document.querySelector('tbody').innerText.includes('Feb 7'))
    await p.click('dialog .book')
    await p.waitForSelector('dialog .on')
    await p.reload()
    await p.click('[data-page="Saved"]')
    await p.waitForSelector('tbody .on')
    assert.match(await p.innerText('tbody'), /ZeroGPU/)
    await p.click('[data-page="Overview"]')
    await p.selectOption('#status','Unverified')
    assert.equal(await p.locator('tbody .good').count(),0)
    await p.click('[data-page="Sources"]')
    await p.waitForSelector('.panel')
    await p.setViewportSize({width:390,height:844})
    await p.click('[data-page="Overview"]')
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=390))
    await p.route('**/api/state', async route=>{
      const response=await route.fetch()
      const json=await response.json()
      json.items[0].title='<img src=x onerror=alert(1)>'
      json.items[0].verified=false
      await route.fulfill({response,json})
    })
    await p.reload()
    await p.waitForSelector('tbody tr')
    await p.selectOption('#status','Unverified')
    assert.equal(await p.locator('tbody img').count(),0)
    assert.match(await p.innerText('tbody'), /<img/)
    console.log('Browser checks passed')
  } finally {
    await browser.close()
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
