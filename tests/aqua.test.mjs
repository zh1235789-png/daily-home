import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadApp } from './harness.mjs';

const app = loadApp({ today: '2026-12-15T09:00:00+09:00' });
const a = { until: '2027-02-24', workdays: [2, 3], next: [29, 40, 42], lines: ['カテ依存<b>：7/46'], html: '<!DOCTYPE html><p>"x"</p>' };

test('作業日（火）は今日の症例・残り・ボタンを出し、エスケープする', () => {
  const h = app.aquaSec(a, '2026-12-15');
  assert.match(h, /🔬 Aquablation データ集め/);
  assert.match(h, /今日のカルテ 3 例/);
  assert.match(h, /case 29・40・42/);
  assert.ok(!h.includes('<b>：'));
  assert.match(h, /data-act="aqua"/);
});

test('作業日でない日（木）は1行とボタンだけ', () => {
  const h = app.aquaSec(a, '2026-12-17');
  assert.match(h, /次は火曜・水曜/);
  assert.ok(!h.includes('今日のカルテ'));
  assert.match(h, /data-act="aqua"/);
});

test('期限後・データ無し・壊れたデータは欄を出さない', () => {
  assert.equal(app.aquaSec(a, '2027-02-25'), '');
  assert.equal(app.aquaSec(null, '2026-12-15'), '');
  assert.equal(app.aquaSec({ next: 'x' }, '2026-12-15'), '');
});

test('HTMLが無ければボタンを出さず、全画面表示も空', () => {
  const b = Object.assign({}, a, { html: null });
  assert.ok(!app.aquaSec(b, '2026-12-15').includes('data-act="aqua"'));
  assert.equal(app.aquaView(b), '');
});

test('全画面表示は sandbox 付きの iframe で、中身は属性用にエスケープ', () => {
  const h = app.aquaView(a);
  assert.match(h, /<iframe sandbox=""/);
  assert.match(h, /srcdoc="&lt;!DOCTYPE html&gt;&lt;p&gt;&quot;x&quot;/);
  assert.match(h, /data-act="aquaClose"/);
});
