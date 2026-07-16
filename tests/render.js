// Headless renderer: extracts the inline scripts from the HTML tool, stubs the DOM,
// and renders posters to PNG files for the decode/placement suite.
// Usage: node render.js <path-to-html> <outdir>
// Works for both the pre-refactor API (drawPoster) and the registry API (render()).
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { createCanvas, loadImage, Image } = require('canvas');
const qrcode = require('qrcode-generator');

const htmlPath = process.argv[2];
const outDir = process.argv[3];
fs.mkdirSync(outDir, { recursive: true });

const html = fs.readFileSync(htmlPath, 'utf8');
// grab every inline <script> body (skip src= tags)
const scripts = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)]
  .map(m => m[1]);
if (!scripts.length) { console.error('no inline scripts found'); process.exit(1); }

// minimal DOM stubs — enough for top-level evaluation; UI handlers are never called
const elStub = () => new Proxy({ style: {}, classList: { add(){}, remove(){}, toggle(){} }, value: '', innerHTML: '', textContent: '' }, {
  get: (t, k) => (k in t ? t[k] : (typeof k === 'string' && k.startsWith('on') ? null : t[k])),
  set: (t, k, v) => { t[k] = v; return true; },
});
const sandbox = {
  console, qrcode, Image,
  window: { addEventListener() {}, onload: null },
  document: {
    getElementById: () => elStub(),
    createElement: (tag) => tag === 'canvas' ? createCanvas(10, 10) : elStub(),
    querySelectorAll: () => [],
    querySelector: () => elStub(),
    addEventListener() {},
  },
  setTimeout: (fn) => fn(),
  navigator: { userAgent: 'node' },
};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
for (const s of scripts) vm.runInContext(s, sandbox, { timeout: 30000 });

// top-level let/const in the page scripts live in the context's lexical scope,
// not as sandbox properties — bridge via an epilogue evaluated in the same realm
vm.runInContext(`this.__hooks = {
  get(name) { try { return eval(name); } catch (e) { return undefined; } },
  set(name, v) { try { eval(name + ' = __hooks.__tmp'); } catch (e) {} },
};`, sandbox);
const hooks = sandbox.__hooks;
const hget = (n) => hooks.get(n);
const hset = (n, v) => { hooks.__tmp = v; hooks.set(n, v); delete hooks.__tmp; };

(async () => {
  // template constants named in the HTML (const declarations, found by regex)
  const tplConsts = [...new Set([...html.matchAll(/const\s+(TEMPLATE_B64|TPL_\w+)\s*=/g)].map(m => m[1]))];
  const imgs = {};
  for (const k of tplConsts) imgs[k] = await loadImage(hget(k));
  // pre-refactor seam: single global templateImg
  if (imgs.TEMPLATE_B64 !== undefined && hget('templateImg') !== undefined || hget('drawPoster')) {
    hset('templateImg', imgs.TEMPLATE_B64);
  }
  // post-refactor seam
  if (typeof hget('__setTemplateImages') === 'function') hget('__setTemplateImages')(imgs);
  // icon sets (const ICONS_* objects of dataURL strings)
  const iconConsts = [...new Set([...html.matchAll(/const\s+(ICONS_\w+)\s*=/g)].map(m => m[1]))];
  if (iconConsts.length && typeof hget('__setIconImages') === 'function') {
    const iconImgs = {};
    for (const k of iconConsts) {
      const set = hget(k);
      for (const key in set) iconImgs[key] = await loadImage(set[key]);
    }
    hget('__setIconImages')(iconImgs);
  }
  // a tiny synthetic test logo (16x16 solid-color PNG) so cases can exercise
  // the image overlay kind without needing a real uploaded file
  if (typeof hget('__setLogoImages') === 'function') {
    const TEST_LOGO_B64 = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAI0lEQVR4nGOUs9nCQApgIkk1w6gG4gATkergYFQDMYDkUAIAbGsBLi2VId0AAAAASUVORK5CYII=';
    hget('__setLogoImages')({ logoImage: await loadImage(TEST_LOGO_B64) });
  }

  const cases = JSON.parse(fs.readFileSync(path.join(__dirname, 'cases.json'), 'utf8'));
  for (const c of cases) {
    const scale = c.scale;
    let canvas;
    const renderFn = hget('render'), materials = hget('MATERIALS');
    if (typeof renderFn === 'function' && materials) {
      const base = materials[c.material].base;
      canvas = createCanvas(base.W * scale, base.H * scale);
      await renderFn(c.material, c.data, canvas, scale);
    } else {
      canvas = createCanvas(1414 * scale, 2000 * scale);
      hget('drawPoster')(canvas, c.data.propertyName, c.data.joiningLink, scale);
    }
    fs.writeFileSync(path.join(outDir, c.out), canvas.toBuffer('image/png'));
    console.log('rendered', c.out, canvas.width + 'x' + canvas.height);

    // companion render with the checked field blanked — the diff isolates its pixels
    // for placement checks. Defaults to propertyName (present on nearly every material);
    // a case can override via nameBand.field for materials keyed on a different field.
    const blankField = (c.nameBand && c.nameBand.field) || 'propertyName';
    if (c.data[blankField] !== undefined) {
      const data2 = { ...c.data, [blankField]: '' };
      let c2;
      if (typeof renderFn === 'function' && materials) {
        const base = materials[c.material].base;
        c2 = createCanvas(base.W * scale, base.H * scale);
        await renderFn(c.material, data2, c2, scale);
      } else {
        c2 = createCanvas(1414 * scale, 2000 * scale);
        hget('drawPoster')(c2, '', c.data.joiningLink, scale);
      }
      fs.writeFileSync(path.join(outDir, c.out.replace('.png', '.noname.png')), c2.toBuffer('image/png'));
    }
  }
})().catch(e => { console.error(e); process.exit(1); });
