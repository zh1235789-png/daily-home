import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadApp } from './harness.mjs';

const app = loadApp({ today: '2026-12-16T09:00:00+09:00' });
const mk = (o) => Object.assign({ group: 'main', done: false, material: null, time: null, time_est: false, todo: [], wait: null }, o);
const C = [
  mk({ group: 'custom', name: 'プープ', time: '約7時間', material: 'PETG 黒系', done: true }),
  mk({ group: 'custom', name: '工具箱', time: '約6.5時間', material: 'PETG<b>' }),
  mk({ group: 'custom', name: '持ち手', time: '30分〜1時間', time_est: true }),
  mk({ group: 'custom', name: '乾燥剤', time: '1〜2時間', time_est: true }),
  mk({ name: 'ペン立て', time: '5〜8時間', time_est: true }),
  mk({ name: 'スツール', time: '40〜80時間' }),
  mk({ name: '名刺', time: '5〜8時間', todo: ['枚数を<決める>'] }),
  mk({ name: '台', time: '28〜45時間', wait: 'Mac mini を買ってから' }),
];

test('時間の読み取り', () => {
  assert.equal(app.printHours('約6.5時間'), 6.5);
  assert.equal(app.printHours('30分〜1時間'), 1);
  assert.equal(app.printHours('40分'), 40 / 60);
  assert.equal(app.printHours('10〜15時間'), 15);
  assert.equal(app.printHours(null), null);
});

test('平日：夜・出かける前・家にいる間に順番どおり割り当て', () => {
  const r = app.printPlan({ items: C }, '2026-12-16'); // 水曜
  assert.equal(r.night.name, '工具箱');
  assert.equal(r.out.name, 'ペン立て');
  assert.equal(r.home.name, '持ち手');
  assert.equal(r.prep.name, '名刺');
  const h = app.printSec({ items: C }, '2026-12-16');
  assert.match(h, /寝る前に開始/);
  assert.match(h, /出かける前に開始/);
  assert.match(h, /枚数を&lt;決める&gt;/);
  assert.match(h, /⏱ 30分〜1時間（推定）/);
  assert.ok(!h.includes('PETG<b>'));
  assert.match(h, /造形済み 1\/8/);
  assert.match(h, /台　⏱ 28〜45時間（買ってから）/);
});

test('日曜は出かける前の欄を出さない（月〜土は出す）。長い物・買ってからの物は割り当てない', () => {
  const r = app.printPlan({ items: C }, '2026-12-20'); // 日曜
  assert.equal(r.out, null);
  const names = [r.night, r.home].filter(Boolean).map(x => x.name);
  assert.ok(!names.includes('スツール') && !names.includes('台'));
  assert.ok(!app.printSec({ items: C }, '2026-12-20').includes("出かける前に開始"));
  assert.ok(app.printPlan({ items: C }, '2026-12-19').workday); // 土曜も仕事の日
});

test('全部済み・データなしなら欄を出さない', () => {
  assert.equal(app.printSec({ items: [mk({ name: 'x', done: true })] }, '2026-12-16'), '');
  assert.equal(app.printSec(null, '2026-12-16'), '');
  assert.equal(app.printSec({ items: 'bad' }, '2026-12-16'), '');
});
