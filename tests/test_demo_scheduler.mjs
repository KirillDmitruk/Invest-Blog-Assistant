import assert from 'node:assert/strict';
import {runScheduled} from '../cloudflare/demo-scheduler/worker.mjs';
const env={TRADING_MODE:'paper',DEMO_MONITOR_ENABLED:'true',GITHUB_REPOSITORY:'owner/repo',GH_DISPATCH_TOKEN:'test-only'};
const now=Date.parse('2026-11-29T17:00:00Z');let calls=[];
const fetcher=async(url,options={})=>{calls.push({url,options});return url.includes('/runs?')?Response.json({workflow_runs:[]}):new Response(null,{status:204})};
assert.deepEqual(await runScheduled(env,fetcher,now),{started:3,skipped:2});
assert.equal(calls.length,6);for(const c of calls.filter(c=>c.options.method==='POST')){assert.match(c.url,/\/(tinvest-paper|paper-perps|cloud-signals)\.yml\/dispatches$/);assert.deepEqual(JSON.parse(c.options.body),c.url.includes('cloud-signals')?{ref:'main',inputs:{send:true}}:{ref:'main'})}
calls=[];await runScheduled({...env,TRADING_MODE:'live'},fetcher);assert.equal(calls.length,0);
const busy=async()=>Response.json({workflow_runs:[{status:'in_progress',created_at:new Date(now-600000).toISOString()}]});
assert.deepEqual(await runScheduled(env,busy,now),{started:0,skipped:5});
const recent=async()=>Response.json({workflow_runs:[{status:'completed',created_at:new Date(now-60000).toISOString()}]});
assert.deepEqual(await runScheduled(env,recent,now),{started:0,skipped:5});
calls=[];const aging=async(url,options={})=>{if(url.includes('/runs?'))return Response.json({workflow_runs:[{status:'completed',conclusion:'success',created_at:new Date(now-3600000).toISOString()}]});return fetcher(url,options)};
assert.deepEqual(await runScheduled(env,aging,now),{started:2,skipped:3});
assert.ok(calls.every(c=>!c.url.includes('cloud-signals')));
calls=[];assert.deepEqual(await runScheduled(env,fetcher,Date.parse('2026-11-23T07:00:00Z')),{started:3,skipped:2});
assert.ok(!calls.some(c=>c.url.includes('pulse-drafts')));
calls=[];assert.deepEqual(await runScheduled(env,fetcher,Date.parse('2026-11-25T07:00:00Z')),{started:4,skipped:1});
assert.deepEqual(JSON.parse(calls.find(c=>c.url.endsWith('pulse-drafts.yml/dispatches')).options.body),{ref:'main',inputs:{kind:'auto',send:true}});
calls=[];await runScheduled(env,fetcher,Date.parse('2027-02-01T08:00:00Z'));
assert.ok(calls.some(c=>c.url.endsWith('pulse-drafts.yml/dispatches')));
await assert.rejects(runScheduled(env,async()=>new Response(null,{status:403}),now));
console.log('Scheduler: paper-only workflows, reports every two hours, monitor cadence, deduplication and error handling verified.');

calls=[];assert.deepEqual(await runScheduled({...env,CLOUD_NEWS_ENABLED:'true'},fetcher,now),{started:4,skipped:1});
assert.deepEqual(JSON.parse(calls.find(c=>c.url.endsWith('telegram-news.yml/dispatches')).options.body),{ref:'main',inputs:{send:true}});
calls=[];await runScheduled({...env,CLOUD_NEWS_ENABLED:'true'},fetcher,Date.parse('2026-11-29T20:00:00Z'));assert.ok(!calls.some(c=>c.url.includes('telegram-news')));

// News collection runs every five minutes, independently of the ten-minute send limit.
calls=[];const fiveMinuteNews=async(url,options={})=>url.includes('/runs?')?Response.json({workflow_runs:[{status:'completed',conclusion:'success',created_at:new Date(now-300000).toISOString()}]}):fetcher(url,options);
await runScheduled({...env,CLOUD_NEWS_ENABLED:'true'},fiveMinuteNews,now);
assert.ok(calls.some(c=>c.url.endsWith('telegram-news.yml/dispatches')));
