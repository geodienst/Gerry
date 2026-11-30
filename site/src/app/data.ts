// The two data files of the page, written by pipeline/04_export.py into site/public/data/. They are the only requests
// the page makes; d3 and topojson-client are bundled into the page script.
import type { MapTopology, Results } from '../types.ts';
import { LEGACY_URL, SITE_URL } from '../lib/hash.ts';

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} answered ${response.status}`);
  return response.json() as Promise<T>;
}

export interface PageData {
  results: Results;
  topology: MapTopology;
}

/** The folder of the data files from the page: "../" on the page of the 2016 and 2020 votes in its own folder. */
export const dataRoot = (): string => document.querySelector('meta[name="data-root"]')?.getAttribute('content') ?? '';

/** The address the share buttons name: the site's, or that of the page in 2016-2020/. */
export const pageUrl = (): string => (dataRoot() ? LEGACY_URL : SITE_URL);

/** Both files, or null after writing the reason into `errorBox` (a page opened as a file cannot fetch). */
export async function loadData(errorBox: HTMLElement): Promise<PageData | null> {
  try {
    const root = dataRoot();
    const [results, topology] = await Promise.all([getJson<Results>(`${root}data/results.json`), getJson<MapTopology>(`${root}data/map.topojson`)]);
    return { results, topology };
  } catch (error) {
    errorBox.textContent = `The map data did not load (${error instanceof Error ? error.message : String(error)}). `
      + 'Open the page through a web server, for example with pnpm dev or pnpm preview, not as a file.';
    errorBox.hidden = false;
    return null;
  }
}
