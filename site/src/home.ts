// Entry point of the front page: loads data/results.json and draws the three counts for the House elected on
// November 3, 2026 (ui/home.ts). The page of the 2016 and 2020 votes is in 2016-2020/ (main.ts).
import './styles/index.css';
import { homeView } from './lib/chapters.ts';
import { methodFills } from './lib/model.ts';
import type { Results } from './types.ts';
import { dataRoot } from './app/data.ts';
import { byId as $ } from './ui/dom.ts';
import { paletteColors } from './ui/palette.ts';
import { renderHome } from './ui/home.ts';

const darkMode = window.matchMedia('(prefers-color-scheme: dark)');

// Links shared before the front page came, to a state (#TX), a chapter (#method) or chapter 01 as the reader set it
// (?count=neutral&vote=49.2#outcomes), open the same place on the page of the 2016 and 2020 votes.
if (location.hash.length > 1 || /[?&](count|vote)=/.test(location.search)) {
  location.replace(`2016-2020/${location.search}${location.hash}`);
}

async function main() {
  const errorBox = $('load-error');
  let results: Results;
  try {
    const url = `${dataRoot()}data/results.json`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url} answered ${response.status}`);
    results = await response.json() as Results;
  } catch (error) {
    errorBox.textContent = `The data did not load (${error instanceof Error ? error.message : String(error)}). `
      + 'Open the page through a web server, for example with pnpm dev or pnpm preview, not as a file.';
    errorBox.hidden = false;
    return;
  }
  const view = homeView(results);
  if (!view) return;
  const home = renderHome(view);
  home.paint(paletteColors('party'));
  darkMode.addEventListener('change', () => home.paint(paletteColors('party')));
  const fills = methodFills(results);
  for (const el of document.querySelectorAll<HTMLElement>('[data-fill]')) {
    const key = el.dataset.fill ?? '';
    if (Object.hasOwn(fills, key)) el.textContent = fills[key];
  }
}

main();
