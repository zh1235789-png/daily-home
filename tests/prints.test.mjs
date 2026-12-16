import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadApp } from './harness.mjs';

const app = loadApp({ today: '2026-12-16T09:00:00+09:00' });
const mk = (o) => Object.assign({ group: 'main', done: false, material: null, time: null, todo: [], wait: null }, o);

test('カスタマイズが残っていれば上から順に1つ', () => {
  const p = { items: [mk({ group: 'custom', name: 'プープ<b>', done: true }), mk({ group: 'custom', name: '工具箱', material: 'PETG 黒系' }), mk({ name: '台' })] };
  const h = app.printSec(p, '2026-12-16');
  assert.match(h, /<b>工具箱<\/b>（P2Sのカスタマイズ）/);
  assert.match(h, /PETG 黒系/);
  assert.match(app.printSec({ items: [mk({ name: 'q', time: '5〜8時間', time_est: true })] }, '2026-12-16'), /⏱ 5〜8時間（推定）/);
  assert.match(h, /造形済み 1\/3/);
  assert.ok(!h.includes('プープ<b>'));
});

test('カスタマイズが終われば本命から日替わり。買ってからの物は選ばない', () => {
  const p = { items: [mk({ group: 'custom', name: 'c', done: true }), mk({ name: 'A', todo: ['幅を測る'] }), mk({ name: 'B' }), mk({ name: 'W', wait: 'Mac mini を買ってから' })] };
  const seen = new Set();
  for (let i = 10; i < 20; i++) seen.add(app.printPick(p, '2026-12-' + i).pick.name);
  assert.deepEqual([...seen].sort(), ['A', 'B']);
  const h = app.printSec({ items: [mk({ name: 'A', todo: ['幅を<測る>'] })] }, '2026-12-16');
  assert.match(h, /先に決める・測る/);
  assert.match(h, /幅を&lt;測る&gt;/);
});

test('全部済み・データなしなら欄を出さない', () => {
  assert.equal(app.printSec({ items: [mk({ name: 'x', done: true })] }, '2026-12-16'), '');
  assert.equal(app.printSec(null, '2026-12-16'), '');
  assert.equal(app.printSec({ items: 'bad' }, '2026-12-16'), '');
});
