// The front page: the three counts of chapter 01 for the House elected on November 3, 2026, as a radio group with
// the two effects between the rows, and the House of 435 that follows the chosen row. No slider: the votes are those of
// the election. Texts come from lib/chapters.ts (homeView) and geometry from lib/axes.ts; this module only draws.
import { HOUSE, houseLayout, houseCell, housePlace } from '../lib/axes.ts';
import { homeReadout } from '../lib/chapters.ts';
import type { HomeView } from '../lib/chapters.ts';
import type { Colors } from '../lib/colors.ts';
import type { CountKey } from '../types.ts';
import { byId as $, node, svgNode } from './dom.ts';

/** Draw the front page. Nothing is colored until the first paint(colors). */
export function renderHome(view: HomeView) {
  $('home-asof').textContent = view.asOf;
  $('outcomes-beats').textContent = view.beats;
  $('key-fill').textContent = view.fillKey;
  $('key-band-text').textContent = view.band.key;
  $('key-runoff').hidden = !view.runoff;
  $('key-runoff-text').textContent = view.runoffKey;

  // The rows: one tab stop; arrows and Home/End move the choice and the focus, as in chapter 01.
  const group = $('scen');
  const rows = view.rows.map((row, i) => {
    const button = node('button', { type: 'button', class: 'choice', role: 'radio', 'aria-checked': 'false', tabindex: '-1', 'data-key': row.key });
    const big = node('span', { class: 'big' });
    big.append(node('span', { class: 'n' }, row.value), node('i', { class: 'sw d', 'aria-hidden': 'true' }),
      node('span', { class: 'visually-hidden' }, ' Democratic seats'));
    button.append(node('span', { class: 'dot', 'aria-hidden': 'true' }), node('span', { class: 'lab' }, row.label), big,
      node('span', { class: 'desc' }, row.desc));
    button.addEventListener('click', () => select(row.key));
    button.addEventListener('keydown', (event) => {
      const last = view.rows.length - 1;
      const moves: Record<string, number> = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: last };
      const to = moves[event.key];
      if (to === undefined) return;
      event.preventDefault();
      const next = view.rows[(to + view.rows.length) % view.rows.length].key;
      select(next);
      group.querySelector<HTMLElement>(`[data-key="${next}"]`)?.focus();
    });
    group.append(button);
    if (i < view.steps.length) {
      const line = node('div', { class: 'step' });
      const text = node('span');
      text.append(node('b', {}, view.steps[i].value)); // between the rows only the difference, such as R+13
      line.append(text);
      group.append(line);
    }
    return button;
  });

  // The House of 435, as in chapter 01: Democrats from the left, Republicans from the right, seat 218 at the top of
  // the middle column; the seats in a runoff between them. 7 rows where it is at least 560px wide, else 14.
  const svg = $<SVGSVGElement>('waffle');
  const box = svg.parentElement!;
  const seatLayer = svgNode('g');
  const band = svgNode('g', { class: 'band', display: 'none' });
  const majorityLine = svgNode('g', { class: 'majority', 'aria-hidden': 'true' });
  svg.append(majorityLine, seatLayer, band);
  const PAD = 2;
  const TOP = 20;
  let layout: ReturnType<typeof houseLayout> | null = null;
  let cells: SVGRectElement[] = [];
  const at = (i: number) => {
    const place = housePlace(i);
    return place === 'mid' ? layout!.mid : houseCell(place.side, place.k, layout!.rows);
  };
  function build(rowCount: number) {
    layout = houseLayout(rowCount);
    svg.setAttribute('viewBox', `${-PAD} ${-TOP} ${layout.width + 2 * PAD} ${layout.height + PAD + TOP}`);
    majorityLine.replaceChildren(svgNode('text', { x: layout.mid.x + HOUSE.size / 2, y: -8, 'text-anchor': 'middle' }, view.majorityLabel));
    cells = Array.from({ length: 2 * HOUSE.half + 1 }, (_, i) => {
      const { x, y } = at(i);
      return svgNode('rect', { class: i === HOUSE.half ? 'seat middle' : 'seat', x, y, width: HOUSE.size, height: HOUSE.size });
    });
    seatLayer.replaceChildren(...cells);
    const { lo, hi } = view.band;
    band.replaceChildren(...Array.from({ length: hi - lo + 1 }, (_, k) => {
      const { x, y } = at(lo - 1 + k);
      return svgNode('rect', { x: x + 0.7, y: y + 0.7, width: HOUSE.size - 1.4, height: HOUSE.size - 1.4 });
    }));
  }
  function fit() {
    const rowCount = box.clientWidth >= 560 ? 7 : 14;
    if (!layout || rowCount !== layout.rows) {
      build(rowCount);
      draw();
    }
  }

  let current: CountKey = 'enacted';
  let colors: Colors | null = null;
  function draw() {
    if (!colors || !layout) return;
    const palette = colors;
    const text = homeReadout(view, current);
    cells.forEach((rect, i) => {
      rect.setAttribute('fill', i < text.d ? palette.party(true) : i < text.d + text.open ? palette.blank : palette.party(false));
    });
    band.setAttribute('display', current === 'neutral' ? 'inline' : 'none');
    $('key-band').hidden = current !== 'neutral';
    const who = (name: string, value: number, toD: boolean) => {
      const span = node('span', { class: 'who' });
      const swatch = node('i', { class: 'sw', 'aria-hidden': 'true' });
      swatch.style.background = palette.party(toD);
      span.append(swatch, name, node('b', {}, String(value)));
      return span;
    };
    $('readout').replaceChildren(who('Democrats', text.d, true), who('Republicans', text.r, false));
    $('waffle-label').textContent = text.label;
  }
  function select(key: CountKey) {
    current = key;
    for (const button of rows) {
      const on = button.dataset.key === key;
      button.setAttribute('aria-checked', String(on));
      button.tabIndex = on ? 0 : -1;
    }
    draw();
  }

  fit();
  new ResizeObserver(fit).observe(box);
  select(current);
  return {
    /** Colors for the squares and the key; again after a theme change. */
    paint(next: Colors) {
      colors = next;
      for (const swatch of document.querySelectorAll<HTMLElement>('#outcomes .sw.d, #outcomes .sw.r')) swatch.style.background = next.party(swatch.classList.contains('d'));
      $('key-runoff-swatch').style.background = next.blank;
      draw();
    },
    select,
  };
}
