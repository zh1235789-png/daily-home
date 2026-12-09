// 👕 今日の服の欄
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadApp } from './harness.mjs';

const app = loadApp({ today: '2026-12-09T07:00:00+09:00' });
const base = {
  date: '2026-12-09', mode: '仕事', drink: false,
  weather: { depH: 8, retH: 18, dep: 10.5, ret: 9.3, rainMax: 99, need: 6 },
  rainExcluded: ['VANS スリッポン'], worn: null,
  suggestions: [{ warmth: 8, lines: ['肌着：紺カットソー', 'パンツ：茶'] }, { warmth: 8, lines: ['パンツ：874'] }, { warmth: 7, lines: ['x'] }],
};

test('今日の服：天気と2案、雨で外した服を出す', () => {
  const h = app.outfitSec(base, '2026-12-09');
  assert.match(h, /今日の服/);
  assert.match(h, /8時 11℃ → 18時 9℃・☔99%・仕事/);
  assert.match(h, /案1/); assert.match(h, /案2/); assert.doesNotMatch(h, /案3/);
  assert.match(h, /VANS/);
});

test('明日の分は「明日の服」、記録済みなら案の代わりに着た服、Claudeのひと言', () => {
  const h = app.outfitSec(Object.assign({}, base, { date: '2026-12-10', drink: true, note: '夜は冷える', worn: ['紺カットソー'] }), '2026-12-09');
  assert.match(h, /明日の服/); assert.match(h, /23時帰り/); assert.match(h, /夜は冷える/);
  assert.match(h, /記録済み/); assert.doesNotMatch(h, /案1/);
});

test('古い日付・空・壊れたデータでは欄を出さない', () => {
  assert.equal(app.outfitSec(Object.assign({}, base, { date: '2026-12-08' }), '2026-12-09'), '');
  assert.equal(app.outfitSec(Object.assign({}, base, { suggestions: [] }), '2026-12-09'), '');
  assert.equal(app.outfitSec(null, '2026-12-09'), '');
  assert.equal(app.outfitSec({ date: 1 }, '2026-12-09'), '');
  assert.doesNotThrow(() => app.outfitSec(Object.assign({}, base, { weather: null }), '2026-12-09'));
});
