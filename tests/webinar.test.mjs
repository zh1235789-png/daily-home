import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadApp } from './harness.mjs';

const app = loadApp({ today: '2026-12-15T09:00:00+09:00' });
const w = { updated: '2026-12-15T05:40+09:00', items: [
  { date: '2026-12-15', start: '19:00', end: '20:00', site: 'nikkei', title: '睡眠時無呼吸<b>', points: '320Exp' },
  { date: '2026-12-15', start: '12:30', end: '13:15', site: 'm3', title: 'ランチ講演', points: '最大100a', new: true },
  { date: '2026-12-16', start: '19:00', site: 'carenet', title: '明日の講演' },
] };

test('今日の分だけ・時刻順・エスケープ・今朝予約の印', () => {
  const h = app.webinarSec(w, '2026-12-15');
  assert.match(h, /🎥 今日の講演会/);
  assert.ok(h.indexOf('ランチ講演') < h.indexOf('睡眠時無呼吸'));
  assert.ok(!h.includes('明日の講演'));
  assert.ok(!h.includes('<b>'));
  assert.match(h, /今朝予約/);
  assert.match(h, /日経メディカル・320Exp/);
});

test('無い日・データ無しは欄を出さない', () => {
  assert.equal(app.webinarSec(w, '2026-12-20'), '');
  assert.equal(app.webinarSec(null, '2026-12-15'), '');
  assert.equal(app.webinarSec({ items: 'x' }, '2026-12-15'), '');
});

test('HOKUTO：ナレッジ（k）は2つで1円の目安', () => {
  assert.equal(app.webinarYen({ site: 'hokuto', points: '400k' }), 200);
  const h = app.webinarSec({ items: [{ date: '2026-12-15', start: '18:30', site: 'hokuto', title: '小線源', points: '400k' }] }, '2026-12-15');
  assert.match(h, /約200円/);
  assert.match(h, /HOKUTO・400k/);
});
