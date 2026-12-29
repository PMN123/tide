// Optional end-to-end checks. Install Playwright and its Chromium browser first.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const preview = path.resolve(__dirname, '../demo/Tide.html');
const expected = {
  selection: [[1998,418,905,248], [666,169,459,126], [666,135,294,74], [666,114,152,48]],
  rollout: [[1275,128,704,79], [425,55,348,47], [425,31,203,16], [425,42,153,16]],
  enrollment: [[981,129,552,90], [327,67,238,58], [327,42,157,20], [327,20,157,12]],
};

async function check(browser, width) {
  const page = await browser.newPage({viewport:{width,height:860},offline:true});
  const problems = [];
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error') problems.push(message.text());
  });
  page.on('request', request => {
    if (request.url() !== pathToFileURL(preview).href) problems.push(request.url());
  });
  await page.goto(pathToFileURL(preview).href);
  await page.waitForSelector('#chart .target');
  const text = id => page.locator('#'+id).innerText();
  const fmt = n => n.toLocaleString('en-US');
  const pct = (n,d) => (100*n/d).toFixed(1)+'%';
  for (const [scene, cases] of Object.entries(expected)) {
    await page.selectOption('#scenario', scene);
    for (const [i,effect] of ['all','main','subgroup','interaction'].entries()) {
      await page.selectOption('#effect', effect);
      const [n,k,v,w] = cases[i];
      assert.equal(await text('all-count'), fmt(k)+' of '+fmt(n)+' estimates');
      assert.equal(await text('reported-count'), fmt(w)+' of '+fmt(v)+' estimates');
      assert.equal(await text('all-pct'),pct(k,n));
      assert.equal(await text('reported-pct'),pct(w,v));
      const totals = await page.locator('#counts tr').evaluateAll(rows =>
        rows.reduce((a,row) => a.map((n,j) => n + Number(row.cells[j+1].textContent)),[0,0,0,0]));
      assert.deepEqual(totals,[v,n-v,n,k]);
      assert.equal(await page.evaluate(() => document.body.scrollWidth <= innerWidth),true);
    }
  }
  await page.locator('#cutoff').press('End');
  assert.equal(await text('value'),'5.00');
  await page.locator('#cutoff').press('Home');
  assert.equal(await text('value'),'0.00');
  await page.locator('#cutoff').press('ArrowRight');
  assert.equal(await text('value'),'0.01');
  await page.click('#reset');
  assert.equal(await text('value'),'1.96');
  assert.equal(await text('difference'),'+6.5 percentage points');
  // Rounding the difference can disagree with subtracting two rounded labels.
  await page.selectOption('#effect','main');
  await page.locator('#cutoff').fill('0.03');
  assert.equal(await text('all-pct'),'98.6%');
  assert.equal(await text('reported-pct'),'98.7%');
  assert.equal(await text('difference'),'0.0 percentage points');
  assert.equal(await text('summary'),'The difference rounds to zero at one decimal place.');
  await page.click('#reset');
  await page.locator('[data-bin="20"]').click();
  assert.match(await text('inspect'), /Ratio 5\+/);
  await page.locator('summary').first().click();
  assert.equal(await page.locator('#counts tr').count(),21);
  assert.equal(await page.evaluate(() => document.body.scrollWidth <= innerWidth),true);
  const downloadEvent = page.waitForEvent('download');
  await page.click('#save');
  const download = await downloadEvent;
  assert.equal(download.suggestedFilename(),'tide-710-selection-all-1.96.csv');
  const lines = (await fs.readFile(await download.path(),'utf8')).trim().split('\r\n');
  assert.equal(lines.length,22);
  const cells = lines.slice(1).map(line => line.split(','));
  assert.ok(cells.every(row => row.length===10 && row.slice(0,4).join(',')==='710,selection,all,1.96'));
  assert.deepEqual(cells.at(-1).slice(4,6),['5','']);
  assert.deepEqual([6,7,8,9].map(j=>cells.reduce((n,row)=>n+Number(row[j]),0)),[905,1093,418,248]);
  // Boundary case. Equality is excluded and an unreported sample has no visible share.
  const boundary = await page.evaluate(() => {
    const result=count({groups:{main:{reported:[1.96,5],missing:[0,5.25]}}},'all',1.96);
    scenarios.selection.groups={main:{reported:[],missing:[1,2,3]}};
    render();
    return [result.above,result.reportedAbove,result.bins[20].missing,
            document.querySelector('#reported-pct').textContent];
  });
  assert.deepEqual(boundary,[2,1,1,'—']);
  assert.deepEqual(problems,[]);
  await page.close();
  console.log(width+'px · 12 comparisons, keyboard, bins, reset, CSV and boundary checks passed offline');
}

(async () => {
  const browser = await chromium.launch();
  try {
    for (const width of [1340,810,375,320]) await check(browser,width);
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error);process.exitCode=1});
