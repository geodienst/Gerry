// The pages as files (site design, chapter 7): the front page (index.html) and the page of the 2016 and 2020 votes
// (2016-2020/index.html) load only their own entry module, the modules import each other and the two bundled
// libraries, the data files are the only requests, no em dashes in visible text, and the built site stays under
// 1.5 MB without its videos (video.test.ts). Run with: pnpm test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join, relative, sep } from 'node:path';

const SITE = fileURLToPath(new URL('../', import.meta.url));
const SRC = join(SITE, 'src');
const DIST = fileURLToPath(new URL('../../dist/', import.meta.url));

/** Every file under `dir`, as paths relative to `base`, with forward slashes. */
function filesUnder(dir: string, base: string): string[] {
  return readdirSync(dir, { recursive: true, encoding: 'utf8' })
    .map((file) => join(dir, file))
    .filter((path) => statSync(path).isFile())
    .map((path) => relative(base, path).split(sep).join('/'))
    .sort();
}
const read = (file: string): string => readFileSync(join(SITE, file), 'utf8');
const MODULES = filesUnder(SRC, SITE).filter((file) => file.endsWith('.ts'));
const STYLES = filesUnder(SRC, SITE).filter((file) => file.endsWith('.css'));

// Packages a module may import at run time; Vite bundles them, so the page asks no other server for them.
const PACKAGES = ['d3', 'topojson-client'];
// Packages with types only: `import type` leaves no code behind.
const TYPE_PACKAGES = ['topojson-specification', 'geojson'];

// The two pages: the front page in the site's folder, and the same page one folder down in 2016-2020/, which shared
// links since November 30, 2026 name, with the data files and images of the site's folder (its meta data-root).
const PAGES = { home: 'index.html', legacy: '2016-2020/index.html' };

test('the front page is the page of 2016-2020/ with the paths of the site\'s folder', () => {
  const legacy = read(PAGES.legacy).replace(/\r\n/g, '\n').replace('  <meta name="data-root" content="../">\n', '')
    .replace('content="https://somevotes.org/2016-2020/"', 'content="https://somevotes.org/"')
    .replace(/\b(src|href|poster)="\.\.\//g, '$1="');
  assert.equal(read(PAGES.home).replace(/\r\n/g, '\n'), legacy);
});

test('the page of the 2016 and 2020 votes loads only its own entry module and images, from the site\'s folder', () => {
  const html = read(PAGES.legacy);
  const refs = [...html.matchAll(/<(?:script|link)\b[^>]*\b(?:src|href)="([^"]+)"/g)].map((m) => m[1]);
  // the icons come from the site's own folder; the style sheet comes in through main.ts
  assert.deepEqual(refs, ['../favicon-32.png', '../icon.svg', '../apple-touch-icon.png', '../src/main.ts']);
  for (const file of ['favicon-32.png', 'icon.svg', 'apple-touch-icon.png', 'img/preview.png']) {
    assert.ok(existsSync(fileURLToPath(new URL(`../public/${file}`, import.meta.url))), file);
  }
  const images = [...html.matchAll(/<img\b[^>]*\bsrc="([^"]+)"/g)].map((m) => m[1]);
  // Justitia in the masthead, the district map under More in Graphics to reuse, the University of Groningen logo and
  // the Geodienst logo in the footer
  assert.deepEqual(images, ['../img/justice.webp', '../img/somevotes-map-all-states.webp', '../img/rug-logo.svg', '../img/geodienst.svg']);
  assert.match(html, /<meta name="data-root" content="\.\.\/">/);
  // every path to a file leaves the folder 2016-2020
  const local = [...html.matchAll(/\b(?:src|href|poster)="(?!https?:|#|mailto:)([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(local.filter((path) => !path.startsWith('../')), []);
});

for (const [name, file] of Object.entries(PAGES)) {
  test(`the preview for a shared link of the ${name} page: its title, its description, and an image of 1200 by 630`, () => {
    const html = read(file);
    const meta = (key: string) => new RegExp(`<meta (?:property|name)="${key}" content="([^"]*)">`).exec(html)?.[1];
    assert.equal(meta('og:title'), /<title>([^<]*)<\/title>/.exec(html)![1]);
    assert.equal(meta('og:description'), meta('description'));
    assert.match(meta('og:image')!, /^https:\/\/[^/]+\/(Gerry\/)?img\/preview\.png$/);
    assert.equal(new URL(file.replace(/[^/]+$/, ''), 'https://somevotes.org/').href, meta('og:url'));
    assert.equal(new URL('/img/preview.png', meta('og:url')).href, meta('og:image'));
    assert.equal(meta('twitter:card'), 'summary_large_image');
  });
}

test('the preview image is 1200 by 630', () => {
  const html = read(PAGES.home);
  const meta = (key: string) => new RegExp(`<meta (?:property|name)="${key}" content="([^"]*)">`).exec(html)?.[1];
  // width and height from the PNG header
  const png = readFileSync(fileURLToPath(new URL('../public/img/preview.png', import.meta.url)));
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1200, 630]);
  assert.deepEqual([meta('og:image:width'), meta('og:image:height')], ['1200', '630']);
});

test('modules import only each other, the style sheet and the bundled libraries', () => {
  for (const file of MODULES) {
    const source = read(file);
    for (const [statement, specifier] of source.matchAll(/^\s*(?:import|export)\b[^;]*?\bfrom\s+'([^']+)'/gm)) {
      if (specifier.startsWith('.')) {
        assert.match(specifier, /^\.\.?\/[\w./-]+\.(ts|css)$/, `${file} imports ${specifier}`);
        assert.ok(existsSync(join(SITE, file, '..', specifier)), `${file} imports ${specifier}, which does not exist`);
      } else if (/^\s*(?:import|export)\s+type\b/.test(statement)) {
        assert.ok([...PACKAGES, ...TYPE_PACKAGES].includes(specifier), `${file} imports types from ${specifier}`);
      } else {
        assert.ok(PACKAGES.includes(specifier), `${file} imports ${specifier}`);
      }
    }
    for (const [, specifier] of source.matchAll(/^\s*import\s+'([^']+)'/gm)) {
      assert.match(specifier, /^\.\.?\/[\w./-]+\.css$/, `${file} imports ${specifier} for its side effects`);
    }
    assert.ok(!/\bimport\(/.test(source), `${file} has a dynamic import`);
  }
});

test('the pages fetch results.json and map.topojson and nothing else', () => {
  const calls = MODULES.flatMap((file) => (read(file).match(/\bfetch\(/g) ?? []).map(() => file));
  assert.deepEqual(calls, ['src/app/data.ts']);
  const urls = (file: string) => [...read(file).matchAll(/\b(data\/[\w-]+\.(?:json|topojson))\b/g)].map((m) => m[1]);
  assert.deepEqual([...new Set(urls('src/app/data.ts'))], ['data/results.json', 'data/map.topojson']);
});

test('visible text has no em dashes', () => {
  // The character itself, and the forms a browser turns into one: HTML references, JS and CSS escapes.
  const EM_DASH = /\u{2014}|&mdash;|&#0*8212;|&#x0*2014;|\\u\{?0*2014\}?|\\0*2014(?![0-9a-f])/iu;
  for (const file of [...Object.values(PAGES), ...STYLES, ...MODULES]) {
    assert.ok(!EM_DASH.test(read(file)), `em dash in site/${file}`);
  }
});

test('district names in the text of the page do not break after the hyphen', () => {
  // "TX-15" in a sentence sits in <span class="nowrap">; a style sheet keeps that span on one line.
  const html = read(PAGES.legacy);
  const loose = html.replace(/<span class="nowrap">[A-Z]{2}-\d+<\/span>/g, '').match(/\b[A-Z]{2}-\d+\b/g) ?? [];
  assert.deepEqual(loose, []);
  assert.match(html, /<span class="nowrap">TX-15<\/span>/);
  assert.match(STYLES.map(read).join('\n'), /\.nowrap\s*\{\s*white-space:\s*nowrap;\s*\}/);
});

test('the page and everything it loads stay under 1.5 MB', (t) => {
  if (!existsSync(join(DIST, 'index.html'))) {
    t.skip('run pnpm build first');
    return;
  }
  // the license texts are linked from the footer, the preview image is for shared links and the touch icon for a
  // phone's home screen: none is loaded with the page. A video loads only when the reader presses play (video.test.ts),
  // so the MP4 files are left out; their posters load with the page and count. The district map under More loads only
  // when the reader opens More (its preview) or downloads it (the full-size PNG), as the site checks show. The copy
  // in 2016-2020/ is another address of the same page.
  const apart = (file: string) => file.startsWith('licenses/') || file === 'img/preview.png' || file === 'apple-touch-icon.png'
    || (file.startsWith('video/') && file.endsWith('.mp4')) || file.startsWith('img/somevotes-map-all-states.')
    || file === '2016-2020/index.html';
  const files = filesUnder(DIST, DIST).filter((file) => !apart(file));
  const bytes = files.reduce((total, file) => total + statSync(join(DIST, file)).size, 0);
  assert.ok(bytes < 1_500_000, `${bytes} bytes in dist/`);
});

test('the license texts in site/public/licenses are those of the bundled libraries', () => {
  const root = fileURLToPath(new URL('../../', import.meta.url));
  for (const name of PACKAGES) {
    const shipped = readFileSync(join(SITE, 'public', 'licenses', `${name}.txt`));
    const bundled = readFileSync(join(root, 'node_modules', name, 'LICENSE'));
    assert.ok(shipped.equals(bundled), `site/public/licenses/${name}.txt differs from node_modules/${name}/LICENSE`);
  }
});
