const { test, expect } = require('@playwright/test');
const { pathToFileURL } = require('node:url');
const path = require('node:path');

test.use({ channel: process.env.BROWSER_CHANNEL || 'chrome' });
const url = pathToFileURL(path.resolve(__dirname, '../index.html')).href;
const state = page => page.evaluate(() => window.OneMoreMorphStage.getState());

test.beforeEach(async ({ page }) => {
  await page.goto(url);
  await expect(page.locator('#seek')).toBeEnabled();
});

test('loads all six WAV files and their metadata without autoplay', async ({ page }) => {
  await expect(page.locator('audio')).toHaveCount(1);
  await expect(page.locator('canvas')).toHaveCount(1);
  for (const [folder, a, b] of [
    ['end-of-line-to-derezzed', 'End of Line', 'Derezzed'],
    ['high-life-to-voyager', 'High Life', 'Voyager'],
  ]) {
    await page.selectOption('#pair', folder);
    for (const rate of ['0.1', '0.4', '0.8']) {
      await page.check('input[value="' + rate + '"]');
      await expect(page.locator('#seek')).toBeEnabled();
      await expect(page.locator('audio')).toHaveAttribute('src', 'transitions/' + folder + '/mutation-' + rate + '/transition.wav');
      expect(await page.locator('audio').evaluate(audio => audio.duration)).toBeGreaterThan(32);
      expect(await state(page)).toEqual({
        trackA: { title: a, artist: 'Daft Punk' },
        trackB: { title: b, artist: 'Daft Punk' },
        progress: 0, playing: false, levelA: null, levelB: null,
      });
      await expect(page.locator('#a-title')).toHaveText(a);
      await expect(page.locator('#b-title')).toHaveText(b);
    }
  }
});

test('syncs morph progress from 4 to 28 seconds across seeks, pauses and playback end', async ({ page }) => {
  const audio = page.locator('audio');
  for (const [time, percent] of [[2, 0], [4, 0], [28, 100], [33, 100], [16, 50]]) {
    await page.locator('#seek').evaluate((seek, time) => {
      seek.value = time;
      seek.dispatchEvent(new Event('input'));
    }, time);
    await expect(page.locator('#percent')).toHaveText(percent + '%');
    await expect(audio).toHaveJSProperty('currentTime', time);
    expect((await state(page)).progress).toBe(percent / 100);
  }
  await page.click('#play');
  await expect(page.locator('#phase')).toHaveText('MORPH');
  await expect.poll(async () => (await state(page)).progress).toBeGreaterThan(0.51);
  await page.click('#play');
  await expect(page.locator('#phase')).toHaveText('PAUSED');
  const paused = await state(page);
  expect(paused.playing).toBe(false);
  expect(paused.progress).toBeCloseTo((await audio.evaluate(a => a.currentTime) - 4) / 24, 4);
  await page.waitForTimeout(250);
  expect(await state(page)).toEqual(paused);

  await audio.evaluate(a => { a.currentTime = a.duration - 0.3; });
  await page.click('#play');
  await expect(audio).toHaveJSProperty('ended', true);
  await expect(page.locator('#phase')).toHaveText('COMPLETE');
  expect(await state(page)).toMatchObject({ progress: 1, playing: false });
  await page.click('#play');
  await expect(page.locator('#phase')).toHaveText('INTRO');
  expect((await state(page)).progress).toBe(0);
});

test('wraps around the playlist and preserves playback and mute state', async ({ page }) => {
  await page.click('#play');
  await expect.poll(async () => (await state(page)).playing).toBe(true);
  await page.click('#mute');
  await expect(page.locator('audio')).toHaveJSProperty('muted', true);
  await page.click('#next');
  await expect(page.locator('#a-title')).toHaveText('High Life');
  await expect.poll(async () => (await state(page)).playing).toBe(true);
  await expect(page.locator('audio')).toHaveJSProperty('muted', true);
  await page.click('#play');
  await page.check('input[value="0.8"]');
  await page.click('#next');
  await expect(page.locator('audio')).toHaveAttribute('src', 'transitions/end-of-line-to-derezzed/mutation-0.1/transition.wav');
  await page.click('#previous');
  await expect(page.locator('audio')).toHaveAttribute('src', 'transitions/high-life-to-voyager/mutation-0.8/transition.wav');
  expect(await state(page)).toMatchObject({ progress: 0, playing: false });
});

test('keeps the animated stage pixelated and controls visible across viewports', async ({ page }) => {
  const canvas = page.locator('canvas');
  await expect(canvas).toHaveCSS('image-rendering', 'pixelated');
  expect(await canvas.evaluate(c => [c.width, c.height, c.getContext('2d').imageSmoothingEnabled]))
    .toEqual([480, 320, false]);
  const pixels = () => canvas.evaluate(c => {
    const ctx = c.getContext('2d');
    return [...ctx.getImageData(170, 100, 110, 75).data].reduce((sum, v) => sum + v, 0);
  });
  await expect.poll(pixels).toBeGreaterThan(0);
  const before = await pixels();
  await expect.poll(pixels).not.toBe(before);
  for (const [width, height] of [[1440, 900], [1280, 720], [768, 1024], [390, 844], [320, 568], [844, 390], [568, 320]]) {
    await page.setViewportSize({ width, height });
    const bounds = await canvas.boundingBox();
    expect(bounds.width / bounds.height).toBeCloseTo(1.5, 3);
    const size = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight]);
    expect(size).toEqual([width, height]);
    for (const id of ['#pair', '#play', '#volume', '#seek']) {
      await expect(page.locator(id)).toBeInViewport({ ratio: 1 });
    }
  }
});

test('recovers from a failed audio load', async ({ page }) => {
  await page.locator('audio').evaluate(audio => { audio.src = 'missing.wav'; });
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.locator('#seek')).toBeDisabled();
  expect((await state(page)).playing).toBe(false);
  await page.selectOption('#pair', 'high-life-to-voyager');
  await expect(page.getByRole('alert')).toBeHidden();
  await expect(page.locator('#seek')).toBeEnabled();
  await page.click('#play');
  await expect.poll(async () => (await state(page)).playing).toBe(true);
});

test('resumes a single animation loop without duplicating meters', async ({ page }) => {
  await page.addInitScript(() => {
    const request = window.requestAnimationFrame.bind(window);
    const cancel = window.cancelAnimationFrame.bind(window);
    const pending = new Set();
    window.requestAnimationFrame = callback => {
      const id = request(time => {
        pending.delete(id);
        callback(time);
      });
      pending.add(id);
      return id;
    };
    window.cancelAnimationFrame = id => {
      pending.delete(id);
      cancel(id);
    };
    window.pendingFrames = pending;
  });
  await page.reload();
  const counts = await page.evaluate(() => {
    const count = () => window.pendingFrames.size;
    const results = [count()];
    for (const type of ['pagehide', 'pageshow', 'pageshow']) {
      window.dispatchEvent(new PageTransitionEvent(type, { persisted: true }));
      results.push(count());
    }
    return results;
  });
  expect(counts).toEqual([1, 0, 1, 1]);
  await expect(page.locator('.meter i')).toHaveCount(44);
});
