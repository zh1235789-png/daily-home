import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadApp, norm } from './harness.mjs';

// 2026-11-29〜 朝と夜のルーティン（ホームの最上部）。2026-12-01 は火曜
const training = {
  plan: [
    { days: [2], key: 'tue', focus: '背中', run: '朝ラン（Greg 5K）', runShort: 'Greg 5K', kb: null, note: '' },
    { days: [3], key: 'wed', focus: '胸', run: '朝ラン（Greg 5K）', runShort: 'Greg 5K', kb: 'しっかり', kbShort: 'しっかり', note: '' },
    { days: [6], key: 'sat', focus: '胸と背中', run: 'なし（朝から仕事）', kb: null, note: '' },
  ],
};

test('ランの日: ラン・ケトルベルは健康タブと同じ ID、朝食は7:15', () => {
  const app = loadApp({ today: '2026-12-02T05:00:00+09:00' });
  const it = norm(app.morningItems(training, '2026-12-02'));
  const ids = it.map(x => x.id).filter(Boolean);
  assert.deepEqual(ids, ['rt:2026-12-02:sleep', 'rt:2026-12-02:wake', 'rt:2026-12-02:drink', 'rt:2026-12-02:mat',
    'train:2026-12-02:run', 'train:2026-12-02:kb', 'rt:2026-12-02:cool', 'rt:2026-12-02:meal']);
  assert.equal(it.find(x => x.id === 'rt:2026-12-02:meal').time, '7:15');
  assert.equal(it[it.length - 1].time, '7:50');
  // 健康タブのチェック項目に含まれる ID と一致する
  const t = norm(app.trainIds(training, '2026-12-02'));
  ids.filter(x => x.startsWith('train:')).forEach(x => assert.ok(t.includes(x)));
});

test('ケトルベルの無いランの日はシャワーが6:40、ランの無い日は英語ルーティン＋朝食7:00', () => {
  const app = loadApp({ today: '2026-12-01T05:00:00+09:00' });
  const tue = norm(app.morningItems(training, '2026-12-01'));
  assert.ok(!tue.some(x => x.id === 'train:2026-12-01:kb'));
  assert.equal(tue.find(x => x.id === 'rt:2026-12-01:cool').time, '6:40');
  const sat = norm(app.morningItems(training, '2026-12-05'));
  assert.ok(!sat.some(x => x.id && x.id.startsWith('train:')));
  assert.equal(sat.find(x => x.id === 'rt:2026-12-05:meal').time, '7:00');
  assert.ok(sat.some(x => x.name === '英語ルーティン' && x.id === null));
  // 月・木（枠なし）や筋トレデータが無くても落ちない
  assert.equal(norm(app.morningItems(null, '2026-11-30')).filter(x => x.id).length, 5);
});

test('同期の対象に rt: を入れる', () => {
  const app = loadApp({ today: '2026-12-01T05:00:00+09:00' });
  assert.ok(app.syncable('rt:2026-12-01:mat', { hub: {} }));
  assert.ok(!app.syncable('rt:2026-12-01:Mat', { hub: {} }));
});

test('並びはいつも朝が先。朝は朝の欄を開き、夜は夜の欄を開く。明日の3つは日付が合うときだけ', () => {
  const app = loadApp({ today: '2026-12-01T05:00:00+09:00' });
  const d = { training, next3: { date: '2026-12-02', items: [{ text: 'A<b>', why: 'x' }, { text: 'B' }, { text: 'C' }, { text: 'D' }] } };
  const am = app.sleepSecs(d, '2026-12-01', 5);
  assert.ok(am.indexOf('☀️ 朝のルーティン') < am.indexOf('🌙 夜のルーティン'));
  assert.match(am, /<details data-fold="🌙 夜のルーティン"><summary><h2>🌙/);
  const pm = app.sleepSecs(d, '2026-12-01', 20);
  // 並びはいつも朝が先。午後は朝を畳んで夜を開く
  assert.ok(pm.indexOf('☀️ 朝のルーティン') < pm.indexOf('🌙 夜のルーティン'));
  assert.match(pm, /<details data-fold="☀️ 朝のルーティン"><summary><h2>☀️/);
  assert.match(pm, /<section class=""><h2>🌙 夜のルーティン/);
  assert.match(pm, /明日の3つ（12\/2・水）/);
  assert.match(pm, /A&lt;b&gt;/);
  assert.doesNotMatch(pm, /<b>D<\/b>/);
  assert.doesNotMatch(pm, /今日やる3つ/);
  // 翌朝は同じものが「今日やる3つ」で出る
  assert.match(app.sleepSecs(d, '2026-12-02', 5), /今日やる3つ/);
  assert.doesNotMatch(app.sleepSecs({ training }, '2026-12-01', 20), /明日の3つ（/);
});

test('チェックしてから開き直しても朝のチェックが消えない（start の後片づけ）', () => {
  const app = loadApp({ today: '2026-12-02T05:30:00+09:00' });
  const ids = norm(app.routineIds(training, '2026-12-02'));
  assert.equal(ids.length, 11); // 朝6つ＋夜5つ（21:00まで）
  ['caffeine', 'gymend', 'dinner', 'bath', 'yogurt'].forEach(k => assert.ok(ids.includes('rt:2026-12-02:' + k)));
  ids.forEach(id => assert.match(id, /^rt:2026-12-02:[a-z]+$/));
});

test('東京時間の時', () => {
  const app = loadApp({ today: '2026-12-01T05:00:00+09:00' });
  assert.equal(app.jstHour(new Date('2026-11-30T20:30:00Z')), 5);
  assert.equal(app.jstHour(new Date('2026-12-01T11:00:00Z')), 20);
});

test('ルーティンは専用のタブ（ホームの次）。バッジは午前は朝、12時からは夜の残り数', () => {
  const app = loadApp({ today: '2026-12-02T05:00:00+09:00' });
  const nav = app.tabNav('routine', { training }, '2026-12-02');
  assert.ok(nav.indexOf('data-tab="home"') < nav.indexOf('data-tab="routine"') && nav.indexOf('data-tab="routine"') < nav.indexOf('data-tab="eng"'));
  assert.match(nav, /class="tb sel" data-act="tab" data-tab="routine"/);
  assert.equal(app.routineLeft({ training }, { 'rt:2026-12-02:wake': '2026-12-02' }, '2026-12-02', 6), 7);
  assert.equal(app.routineLeft({ training }, { 'rt:2026-12-02:bath': '2026-12-02' }, '2026-12-02', 20), 4);
  assert.equal(app.routineLeft({ training }, {}, '2026-12-02', 22), 0);
});

test('夜は21:00までの5つだけチェック、21時より後は時刻だけ', () => {
  const app = loadApp({ today: '2026-12-02T20:00:00+09:00' });
  const it = norm(app.nightItems('2026-12-02'));
  assert.deepEqual(it.filter(x => x.id).map(x => x.time), ['14:00', '19:00', '19:30', '20:30', '21:00']);
  assert.ok(it.filter(x => !x.id).every(x => x.time > '21:00'));
  const h = app.nightSec({ training }, '2026-12-02', true);
  assert.match(h, /済 0\/5・22:00 消灯/);
  assert.match(h, /data-id="rt:2026-12-02:bath"/);
  assert.doesNotMatch(h, /data-id="rt:2026-12-02:[a-z]*"[^>]*>[^<]*<span class="tm">21:40/);
});

test('折りたたみは開いた状態を覚えていて、再描画しても閉じない', () => {
  const w = loadApp({ storage: { 'dh.v1': JSON.stringify({ open: { '🌙 夜のルーティン': 1 } }) } });
  const am = w.fold('🌙 夜のルーティン', 1, 'x');
  assert.match(am, /<details data-fold="🌙 夜のルーティン" open>/);
  assert.doesNotMatch(w.fold('📅 今後の期限', 1, 'x'), / open>/);
});
