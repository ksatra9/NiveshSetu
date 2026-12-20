import { expect, test, type Page } from '@playwright/test';

const name = 'Pehla Kadam · Investment practice';

async function ask(page: Page, question: string) {
  await page.getByLabel('Your question', { exact: true }).fill(question);
  await page.getByRole('button', { name: 'Find my lesson' }).click();
}

test('readiness assessment supports sample data, editing and reset', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Check investment readiness' }).click();
  await page.getByRole('button', { name: 'Use sample data' }).click();
  await page.getByRole('button', { name: 'Calculate readiness' }).click();
  await expect(page.getByText('73 / 100')).toBeVisible();
  await page.getByText('How the score is calculated').click();
  await expect(page.getByText('Emergency buffer earns up to', { exact: false })).toBeVisible();
  await page.getByRole('button', { name: 'Edit inputs' }).click();
  await expect(page.getByLabel('Monthly take-home income (₹)')).toHaveValue('40000');
  await page.getByRole('button', { name: 'Calculate readiness' }).click();
  await page.getByRole('button', { name: 'Start a new assessment' }).click();
  await expect(page.getByLabel('Monthly take-home income (₹)')).toHaveValue('');
  await page.getByRole('button', { name: 'Back to practice' }).click();
  await expect(page.getByRole('button', { name: 'Try with ₹100' })).toBeVisible();
});

test('financial intelligence connects crisis, digital twin, planner and explanations', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Explore financial intelligence' }).click();
  await expect(page.getByText('Historical · No live market feed')).toBeVisible();
  await page.getByRole('button', { name: 'Crisis simulator' }).click();
  await expect(page.getByRole('heading', { name: 'Sell on 2020-03-31' })).toBeVisible();
  await page.getByRole('combobox', { name: 'Crisis', exact: true }).selectOption('gfc2008');
  await expect(page.getByRole('heading', { name: 'Hold to 2009-03-31' })).toBeVisible();
  await page.getByRole('button', { name: 'Digital twin' }).click();
  await expect(page.getByRole('article').filter({hasText:'Equity after decline'}).getByText('₹80,000', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'SIP planner' }).click();
  await expect(page.getByRole('heading', { name: 'Income-aware SIP forecast' })).toBeVisible();
  await page.getByRole('button', { name: 'Ask your money' }).click();
  await page.getByLabel('Your question').fill('What happened during COVID-19?');
  await page.getByRole('button', { name: 'Explain', exact: true }).click();
  await expect(page.getByText('NSE reported a Nifty 50 high', { exact: false })).toBeVisible();
});

test('typed questions route, language changes preserve input, and a topic can be corrected', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(name);
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await ask(page, 'Mera paisa doob gaya toh?');
  await expect(page.getByRole('heading', { name: 'Try the ₹100 experiment' })).toBeVisible();
  await page.getByRole('button', { name: 'Why this lesson?' }).click();
  await expect(page.getByRole('dialog')).toContainText('drop in investment value');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Why this lesson?' })).toBeFocused();
  await page.getByRole('button', { name: 'Change topic' }).click();
  await page.getByRole('combobox', { name: 'Language' }).selectOption('hi');
  await expect(page.getByLabel('आपका सवाल')).toHaveValue('Mera paisa doob gaya toh?');
  await page.getByLabel('आपका सवाल').fill('क्या मुझे एफडी जैसा तय ब्याज मिलेगा?');
  await page.getByRole('button', { name: 'मेरा पाठ दिखाएँ' }).click();
  await expect(page.getByRole('heading', { name: 'क्या रिटर्न पहले से तय है?' })).toBeVisible();
  await page.getByRole('combobox', { name: 'भाषा' }).selectOption('hinglish');
  await expect(page.getByRole('heading', { name: 'Kya return pehle se tay hai?' })).toBeVisible();
  await page.getByRole('combobox', { name: 'Aapka topic' }).selectOption('recurring');
  await expect(page.getByRole('heading', { name: 'Agle mahine ₹100 se kya milega?' })).toBeVisible();
});

test('advice, unclear, empty and oversized text stay on the question screen', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await ask(page, '');
  await expect(page.getByRole('status')).toContainText('Enter a question');
  await ask(page, 'Which fund should I buy?');
  await expect(page.getByRole('status')).toContainText('SEBI-registered investment adviser');
  await ask(page, 'Tell me more');
  await expect(page.getByRole('status')).toContainText('couldn’t pick one lesson');
  await page.getByLabel('Your question', { exact: true }).fill('z'.repeat(220));
  await expect(page.getByLabel('Your question', { exact: true })).toHaveValue('z'.repeat(180));
  await page.getByRole('button', { name: 'Find my lesson' }).click();
  await expect(page.getByRole('status')).toContainText('couldn’t pick one lesson');
  await page.getByRole('button', { name: 'Finish for now' }).click();
  await expect(page.getByRole('heading', { name: 'Practice ended. No money moved.' })).toBeVisible();
  await page.getByRole('button', { name: 'Start again' }).click();
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await expect(page.getByLabel('Your question', { exact: true })).toHaveValue('');
});

test('monthly receipts, preview, bookmark and refresh preserve only the opt-in bookmark', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await ask(page, 'What does another ₹100 next month actually buy?');
  await expect(page.getByRole('heading', { name: 'What does ₹100 buy next month?' })).toBeVisible();
  await page.getByRole('button', { name: '1 July' }).click();
  const receipt = page.locator('.receipt');
  await expect(receipt).toContainText('12.5');
  await expect(receipt).toContainText('22.5');
  await expect(receipt).toContainText('₹200');
  await expect(receipt).toContainText('₹180');
  await page.getByRole('button', { name: '1 June' }).click();
  await expect(receipt).not.toContainText('22.5');
  await page.getByRole('button', { name: 'Start the single-purchase example' }).click();
  await expect(page.getByTestId('equation')).toHaveText('10 units × ₹10 each = ₹100');
  await page.getByRole('button', { name: 'Finish for now' }).click();
  await page.getByRole('button', { name: 'Bookmark lesson on this device' }).click();
  expect(await page.evaluate(() => Object.values(localStorage).map((entry) => JSON.parse(entry)))).toEqual([{ language: 'en', lesson: 'recurring' }]);
  await page.reload();
  await page.getByRole('button', { name: 'Open bookmarked lesson' }).click();
  await expect(page.getByRole('heading', { name: 'What does ₹100 buy next month?' })).toBeVisible();
  await page.getByRole('button', { name: 'Finish for now' }).click();
  await page.getByRole('button', { name: 'Clear my progress' }).click();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Open bookmarked lesson' })).toHaveCount(0);
});

test('animations, drag, keyboard, scenario endpoints and quiz retries stay in sync', async ({ page }) => {
  await page.goto('/presenter');
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await page.getByRole('button', { name: 'Could I lose money?' }).click();
  await page.getByRole('button', { name: 'Show me a fall' }).click();
  await expect(page.getByTestId('equation')).toHaveText('10 units × ₹9 each = ₹90');
  await expect(page.locator('.ticket .unit')).toHaveCount(10);
  await expect(page.locator('.ticket .unit-fill').last()).toHaveAttribute('style', 'height: 72%;');
  await expect(page.getByRole('slider')).toHaveAttribute('aria-valuetext', /10 units × ₹9 each = ₹90/);
  await page.getByRole('button', { name: 'Rewind example' }).click();
  await expect(page.getByTestId('equation')).toHaveText('10 units × ₹10 each = ₹100');
  const timeline = page.getByRole('slider');
  await timeline.focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByTestId('equation')).toHaveText('10 units × ₹9.80 each = ₹98');
  const box = (await timeline.boundingBox())!;
  await page.mouse.move(box.x + box.width / 3, box.y + 7);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.63, box.y + 7, { steps: 4 });
  await page.mouse.up();
  await expect(page.getByTestId('equation')).toHaveText('10 units × ₹9.40 each = ₹94');
  for (const [scenario, result] of [['Rise', '₹110'], ['Uneven', '₹96']]) {
    await page.getByRole('button', { name: scenario, exact: true }).click();
    await expect(page.getByTestId('equation')).toHaveText('10 units × ₹10 each = ₹100');
    await expect(page.getByRole('button', { name: 'Check my understanding' })).toHaveCount(0);
    await timeline.focus();
    await page.keyboard.press('End');
    await expect(page.getByTestId('equation')).toContainText(result);
  }
  await page.getByRole('button', { name: 'Check my understanding' }).click();
  await page.getByRole('button', { name: 'One unit disappeared' }).click();
  await expect(page.locator('.feedback-visual .unit')).toHaveCount(10);
  await page.getByRole('button', { name: 'Try again', exact: true }).click();
  await page.getByRole('button', { name: 'The price of each unit' }).click();
  await page.getByRole('button', { name: 'Next question' }).click();
  await expect(page.locator('main')).toContainText('a schedule for recurring purchases');
  await page.getByRole('button', { name: 'No', exact: true }).click();
  await page.getByRole('button', { name: 'See my recap' }).click();
  await expect(page.locator('main')).toContainText('You revisited how');
  const eventList = page.locator('.event-list');
  await expect(eventList.getByText('first answer · 1: incorrect')).toHaveCount(1);
  await expect(eventList.getByText('first answer · 1: correct')).toHaveCount(0);
  await page.getByRole('button', { name: 'Preview the next steps' }).click();
  await expect(page.locator('main')).toContainText('Demo only. No account or investment has been created.');
  await expect(page.locator('main').locator('input, a')).toHaveCount(0);
  await page.getByRole('button', { name: 'Close preview' }).click();
  await page.getByRole('button', { name: 'Finish for now' }).click();
  await expect(eventList.getByText('preview opened')).toBeVisible();
  await expect(eventList.getByText('exit', { exact: true })).toBeVisible();
});

test('reset cancels animation, and the fixed comparison uses the next fixed lesson', async ({ page }) => {
  await page.goto('/presenter');
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await ask(page, 'Mera paisa doob gaya toh?');
  await page.getByRole('button', { name: 'Show me a fall' }).click();
  await expect(page.getByRole('button', { name: 'Skip to the result' })).toBeVisible();
  await page.getByRole('button', { name: 'Fresh session' }).click();
  await expect(page.getByText('No events yet.')).toBeVisible();
  await page.getByLabel('Lesson selection').selectOption('fixed');
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await ask(page, 'What does another ₹100 next month actually buy?');
  await expect(page.getByRole('heading', { name: 'Try the ₹100 experiment' })).toBeVisible();
  await expect(page.getByText('lesson chosen · loss (fixed)')).toBeVisible();
  await expect(page.locator('.presenter-panel')).not.toContainText('What does another ₹100');
});

test('reduced motion jumps to the result, and a denied bookmark remains recoverable', async ({ page }) => {
  await page.addInitScript(() => { Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('Denied', 'SecurityError'); } }); });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await page.getByRole('button', { name: 'Try with ₹100' }).click();
  await page.getByRole('button', { name: 'Could I lose money?' }).click();
  await page.getByRole('button', { name: 'Show me a fall' }).click();
  await expect(page.getByTestId('equation')).toHaveText('10 units × ₹9 each = ₹90');
  await expect(page.getByRole('button', { name: 'Skip to the result' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Finish for now' }).click();
  await page.getByRole('button', { name: 'Bookmark lesson on this device' }).click();
  await expect(page.getByRole('status')).toContainText('couldn’t save the bookmark');
  await page.getByRole('button', { name: 'Clear my progress' }).click();
  await expect(page.getByRole('status')).toContainText('Session cleared');
});

test('Hindi stays usable with text resized to 200% on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await page.getByRole('combobox', { name: 'Language' }).selectOption('hi');
  await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
  await page.getByRole('button', { name: '₹100 से आज़माएँ' }).click();
  await page.getByRole('button', { name: 'क्या मेरे पैसे कम हो सकते हैं?' }).click();
  await expect(page.getByRole('button', { name: 'गिरावट दिखाएँ' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'अभी के लिए समाप्त करें' }).click();
  await expect(page.getByRole('heading', { name: 'अभ्यास समाप्त हुआ। कोई पैसा नहीं गया।' })).toBeVisible();
});

for (const width of [320, 390, 1440]) {
  test(`layout and local assets at ${width}px`, async ({ page, baseURL }) => {
    const failures: string[] = [];
    const external: string[] = [];
    page.on('pageerror', (error) => failures.push(error.message));
    page.on('console', (message) => { if (message.type() === 'error') failures.push(message.text()); });
    page.on('request', (request) => { if (new URL(request.url()).origin !== baseURL) external.push(request.url()); });
    await page.setViewportSize({ width, height: width > 400 ? 900 : 844 });
    await page.goto('/');
    await expect(page.locator('.amount')).toHaveText('₹100');
    const fit = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
    expect(await fit()).toBe(true);
    await page.getByRole('button', { name: 'Try with ₹100' }).click();
    await page.getByRole('button', { name: 'Both', exact: true }).click();
    await page.getByRole('button', { name: 'Is the return fixed like an FD?' }).click();
    await expect(page.locator('.comparison article')).toHaveCount(3);
    expect(await fit()).toBe(true);
    await page.getByRole('button', { name: 'Open the ₹100 experiment' }).click();
    for (const lang of ['hi', 'hinglish', 'en']) {
      await page.locator('.language-select select').selectOption(lang);
      await page.evaluate(() => document.fonts.ready);
      expect(await fit()).toBe(true);
      const boxes = await page.locator('.unit').evaluateAll((units) => units.map((unit) => unit.getBoundingClientRect().top));
      expect(new Set(boxes).size).toBe(1);
      expect(boxes).toHaveLength(10);
    }
    expect(failures).toEqual([]);
    expect(external).toEqual([]);
  });
}

test('the public route opens the learner demo without pitch controls', async ({ page }) => {
  await page.goto('/pitch');
  await expect(page.getByRole('button', { name: 'Try with ₹100' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Print / Save PDF' })).toHaveCount(0);
});
