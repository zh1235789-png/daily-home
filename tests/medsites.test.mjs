import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadApp } from './harness.mjs';

const app = loadApp({ today: '2026-12-16T09:00:00+09:00' });
const m = {
  points: { last: '2026-12-16', yesterday: 335, week: 463.5, prev_week: null, month: 463.5,
    days: [{ date: '2026-12-15', total: 128.5, sites: { m3: 37.9, medpeer: 0, carenet: 0, nikkei: 90.6 } },
           { date: '2026-12-16', total: 335, sites: { m3: 47.1, medpeer: 144, carenet: 53.3, nikkei: 90.6 } }],
    balances: [{ site: 'medpeer', name: 'MedPeer', value: 335.7, points: 373, raw: '373pt', min: 300, note: 'Amazon<b>' },
               { site: 'm3', name: 'm3.com', value: 9735, points: 3046.2, raw: '1,141p・19,052a' }],
    m3_plat_remain: 120, m3_platinum: null, m3_rank: 'ブロンズ', m3_value_platinum: 12170, rate_note: 'm3 1p≈3.2円<i>' },
  log: { date: '2026-12-16', morning: { time: '05:41', summary: '昨日約335円・MedPeerクイズ正解', sites: [{ site: 'medpeer', lines: ['本日のクイズ: 正解<script>'] }] },
    watch: [{ slot: '昼', start: '12:30', site: 'm3', title: 'ランチ講演', result: '視聴完了・アンケート回答' }] },
};
const w = { items: [
  { date: '2026-12-16', start: '12:30', site: 'm3', title: 'ランチ講演' },
  { date: '2026-12-16', start: '19:00', site: 'carenet', title: '夜の講演' },
  { date: '2026-12-19', start: '16:00', site: 'carenet', title: 'IO-IO RCC' },
  { date: '2026-12-30', start: '19:00', site: 'm3', title: '遠い講演' },
] };

test('ホームの欄：昨日・今週・今月と今朝の1行、詳しく見るボタン', () => {
  const h = app.medSec(m, '2026-12-16');
  assert.match(h, /💰 医療サイト/);
  assert.match(h, /昨日 <b>約335円/);
  assert.match(h, /今朝 05:41：昨日約335円/);
  assert.match(h, /残高 全サイト合計 <b>約10,071円/);
  assert.match(h, /data-act="med"/);
});

test('今朝の記録が古い日は「まだ」と出す・データ無しは欄を出さない', () => {
  assert.match(app.medSec(m, '2026-12-17'), /記録はまだありません/);
  assert.equal(app.medSec(null, '2026-12-16'), '');
  assert.equal(app.medSec({}, '2026-12-16'), '');
});

test('全画面：グラフ・交換ライン・プラチナ・作業ログ・講演会（視聴済みと未視聴・7日先まで）', () => {
  const h = app.medView(m, w, '2026-12-16');
  assert.match(h, /class="med-bars"/);
  assert.match(h, /交換は 300pt から・交換できます/);
  assert.match(h, /全サイトの合計 <b>約10,071円/);
  assert.match(h, /m3がプラチナなら 約12,506円/);
  assert.match(h, /ブロンズの換算。プラチナなら 約12,170円/);
  assert.match(h, /m3 1p≈3.2円&lt;i&gt;/);
  assert.ok(!h.includes('Amazon<b>'));
  assert.match(h, /m3 プラチナまで あと120a/);
  assert.match(h, /本日のクイズ: 正解&lt;script&gt;/);
  assert.match(h, /✅ 昼：視聴完了・アンケート回答/);
  assert.match(h, /夜の講演.*まだ/);
  assert.equal((h.match(/ランチ講演/g) || []).length, 1);
  assert.match(h, /class="cal"/);
  assert.equal((h.match(/data-act="medday"/g) || []).length, 7);
  assert.match(h, /12:30 m3<\/span>/);
  assert.match(h, /chip timed ms-m3 done/);
  assert.match(h, /16:00 CN/);
  assert.ok(!h.includes('IO-IO RCC'));
  assert.ok(!h.includes('遠い講演'));
  assert.match(h, /data-act="medClose"/);
});

test('全画面：ログが無い・ポイントだけでも壊れない', () => {
  const h = app.medView({ points: m.points }, null, '2026-12-16');
  assert.match(h, /今日の記録はまだありません/);
  assert.match(h, /講演会はありません/);
  assert.equal(app.medView(null, w, '2026-12-16'), '');
});

test('同じ題名でも時刻・サイトが違う講演会は隠さない', () => {
  const w2 = { items: [{ date: '2026-12-16', start: '12:30', site: 'm3', title: 'ランチ講演' }, { date: '2026-12-16', start: '19:00', site: 'm3', title: 'ランチ講演' }] };
  const h = app.medView(m, w2, '2026-12-16');
  assert.equal((h.match(/ランチ講演/g) || []).length, 2);
});

test('講演会カレンダー：押した日の一覧が出る（今日以外は視聴結果の行なし）', () => {
  const days = app.medCalDays(w, m.log.watch, '2026-12-16');
  assert.equal(days.length, 7);
  assert.equal(days[0].items.length, 2);
  assert.equal(days[0].items[0].result, '視聴完了・アンケート回答');
  assert.equal(days[3].items[0].title, 'IO-IO RCC');
  const h = app.medCal(w, m.log.watch, '2026-12-16', '2026-12-19');
  assert.match(h, /12\/19（土）　1件/);
  assert.match(h, /IO-IO RCC/);
  assert.ok(!h.includes('まだ（昼'));
});

test('講演会の円の目安：表記ごとの換算と高単価の印', () => {
  const r = { m3_a: 0.32, carenet_up: 1 / 3, nikkei_exp: 0.28 };
  assert.equal(Math.round(app.webinarYen({ site: 'm3', points: '最大200a' }, r)), 64);
  assert.equal(Math.round(app.webinarYen({ site: 'carenet', points: '600up' }, r)), 200);
  assert.equal(Math.round(app.webinarYen({ site: 'nikkei', points: '320Exp' }, r)), 90);
  assert.equal(Math.round(app.webinarYen({ site: 'm3', points: '1,000a' }, r)), 320);
  assert.equal(app.webinarYen({ site: 'carenet' }, r), null);
  assert.equal(app.webinarTier(200), 'hi');
  assert.equal(app.webinarTier(90), 'mid');
  assert.equal(app.webinarTier(64), '');
  const w2 = { items: [
    { date: '2026-12-16', start: '19:00', site: 'carenet', title: '高い', points: '600up' },
    { date: '2026-12-16', start: '12:00', site: 'm3', title: '安い', points: '最大100a' },
  ] };
  const h = app.medCal(w2, [], '2026-12-16', undefined, r);
  assert.match(h, /💰19:00 CN/);
  assert.match(h, /1件150円以上/);
  assert.match(h, /2件・約232円/);
  assert.ok(h.indexOf('>高い') < h.indexOf('>安い'));
  assert.match(app.webinarSec(w2, '2026-12-16', r), /💰約200円/);
});

test('医療サイト：1か月（直近30日）に獲得したポイントの合計をホームと詳しいページに出す', () => {
  const app = loadApp();
  const m30 = { from: '2026-11-17', first: '2026-12-15', total: 635.8, sites: {
    m3: { yen: 271.7, pt: 85 }, medpeer: { yen: 129.6, pt: 144 }, carenet: { yen: 53.3, pt: 53.3 }, nikkei: { yen: 181.2, pt: 181.2 } } };
  const m = { points: { yesterday: 424, week: 636, month: 636, days: [], balances: [], month30: m30 } };
  assert.match(app.medSec(m, '2026-12-16'), /1か月（直近30日）の獲得 <b>約636円<\/b>/);
  const v = app.medView(m, { items: [] }, '2026-12-16');
  assert.match(v, /合計 約636円/);
  assert.match(v, /m3\.com　<b>\+85p<\/b>（850アクション相当）/);
  assert.match(v, /MedPeer　<b>\+144pt<\/b>/);
  assert.match(v, /12\/14 からなので/);
  assert.equal(app.medMonth30(null), '');
});
