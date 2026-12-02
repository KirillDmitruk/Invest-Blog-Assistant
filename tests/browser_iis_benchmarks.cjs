const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {mkdtempSync, rmSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const { chromium } = require('playwright');

const temp = mkdtempSync(join(tmpdir(), 'iis-benchmarks-'));
const server = spawn(process.env.PYTHON || 'python', ['-c', `
import os, runpy, socket, sys
from pathlib import Path
import uvicorn
from invest_blog import iis_benchmarks as chart
from invest_blog.dashboard import create_app
from invest_blog.portfolio_store import PortfolioStore
fixture = runpy.run_path('tests/test_iis_benchmarks.py')
path = Path(sys.argv[1])
fixture['seed'](PortfolioStore(path))
os.environ['TINVEST_ACCOUNT_IDS'] = 'iis,other'
def mock_market(_, start, end):
    return fixture['public_data'](start, end)
chart.MarketData.get = mock_market
sock = socket.socket()
sock.bind(('127.0.0.1', 0))
print(sock.getsockname()[1], flush=True)
uvicorn.Server(uvicorn.Config(create_app(path), log_level='error')).run(sockets=[sock])
`, join(temp, 'fixture.db')], {cwd:resolve(__dirname, '..'),stdio:['ignore','pipe','inherit']});

(async () => {
    let browser;
    try {
        const port = await new Promise((ok, fail) => {
            server.stdout.once('data', data => ok(Number(String(data).trim())));
            server.once('error', fail);
            server.once('exit', code => fail(new Error('Fixture server exited: '+code)));
        });
        browser = await chromium.launch({executablePath:process.env.CHROMIUM || undefined});
        const page = await browser.newPage({viewport:{width:1440,height:1000}});
        const errors = [];
        page.on('pageerror', err => errors.push(err.message));
        await page.goto(`http://127.0.0.1:${port}/iis`);
        await page.locator('#account').selectOption('iis');
        await page.locator('#benchmarkResult').waitFor();
        assert.equal(await page.locator('#benchmarkGraph svg path').count(), 4);
        const amounts = page.locator('#benchmarkLegend .bench-card strong');
        assert.equal(await amounts.nth(1).innerText(), '+21,00%');
        assert.equal(await amounts.nth(0).innerText(), '+10,00%');
        await page.locator('#benchmarkCursor').focus();
        await page.keyboard.press('Home');
        assert.equal(await amounts.nth(1).innerText(), '0,00%');
        const request = page.waitForRequest(r => r.url().includes('days=30'));
        await page.locator('#benchmarkDays').selectOption('30');
        await request;
        await page.locator('#benchmarkResult').waitFor();
        await page.setViewportSize({width:390,height:844});
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
        await page.locator('#account').selectOption('other');
        await page.getByText('Доходность не рассчитана:', {exact:false}).waitFor();
        assert.equal(await page.locator('#benchmarkResult').isVisible(), false);
        assert.deepEqual(errors, []);
        console.log('IIS chart, periods, cursor, market conversion, mobile view and account isolation verified.');
    } finally {
        await browser?.close();
        server.kill();
        server.once('exit', () => rmSync(temp,{recursive:true,force:true}));
    }
})().catch(err => {console.error(err); process.exitCode = 1;});
