import assert from 'node:assert/strict';
import { test } from 'node:test';

import { contrastRatio } from './contrast.ts';
import { colors } from './index.ts';

const AA_TEXT = 4.5;
const AA_LARGE_OR_UI = 3;

for (const scheme of ['dark', 'light'] as const) {
  const c = colors[scheme];

  test(`${scheme}: body text meets AA`, () => {
    for (const bg of [c.bgPrimary, c.bgSecondary]) {
      assert.ok(contrastRatio(c.textPrimary, bg) >= AA_TEXT);
      assert.ok(contrastRatio(c.textSecondary, bg) >= AA_TEXT, `textSecondary on ${bg}`);
    }
  });

  test(`${scheme}: text on accent buttons meets AA`, () => {
    assert.ok(contrastRatio(c.textOnAccent, c.accent) >= AA_TEXT, `${contrastRatio(c.textOnAccent, c.accent)}`);
  });

  test(`${scheme}: status colours meet UI-component contrast`, () => {
    for (const status of [c.success, c.error, c.warning]) {
      assert.ok(contrastRatio(status, c.bgPrimary) >= AA_LARGE_OR_UI, `${status} on ${c.bgPrimary}`);
    }
  });
}
