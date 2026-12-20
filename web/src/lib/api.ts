export type Kind = 'integrale' | 'tome' | 'oneshot' | 'hs';

export interface Progress {
	page: number;
	pages: number;
	updated: number;
}

export interface Book {
	id: string;
	path: string;
	series_id: string;
	series: string;
	filename: string;
	kind: Kind;
	number: number | null;
	label: string;
	title: string;
	year: number | null;
	publisher: string;
	writer: string;
	penciller: string;
	colorist: string;
	genre: string;
	summary: string;
	notes: string;
	web: string;
	pages: number;
	manga: number;
	lang: string;
	size: number;
	mtime: number;
	added: number;
	color: string | null;
	progress: Progress | null;
	prev?: string | null;
	next?: string | null;
	siblings?: { id: string; label: string; title: string }[];
}

export interface Series {
	id: string;
	name: string;
	count: number;
	cover: string;
	color: string | null;
	year_min: number | null;
	year_max: number | null;
	publisher: string[];
	writers: string[];
	artists: string[];
	genres: string[];
	summary: string;
	added: number;
	read: number;
	pages: number;
	books?: Book[];
}

export interface Home {
	recent: Book[];
	continue: Book[];
	stats: { books: number; series: number; pages: number; bytes: number };
}

export interface InboxItem {
	name: string;
	dir: boolean;
	size: number;
	mtime: number;
}

export interface ReviewItem extends InboxItem {
	folder: string;
	reason: string;
	report: string;
}

export interface TriState {
	running: boolean;
	external: boolean;
	started: number | null;
	finished: number | null;
	code: number | null;
	mode: string;
	summary: string;
	cursor: number;
}

type Fetch = typeof fetch;

export async function get<T>(url: string, f: Fetch = fetch): Promise<T> {
	const r = await f(url);
	if (!r.ok) throw new Error(`${r.status} ${url}`);
	return r.json();
}

export async function send(url: string, method = 'POST', body?: unknown) {
	const r = await fetch(url, {
		method,
		headers: body ? { 'content-type': 'application/json' } : undefined,
		body: body ? JSON.stringify(body) : undefined
	});
	return r.json().catch(() => ({}));
}

export const cover = (id: string) => `/api/covers/${id}.webp`;
export const pageUrl = (id: string, n: number) => `/api/books/${id}/pages/${n}`;

// ------------------------------------------------------------------ formatage
const nf = new Intl.NumberFormat('fr-FR');
export const nombre = (n: number) => nf.format(n);

export function taille(o: number) {
	if (o >= 1e9) return `${(o / 1e9).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} Go`;
	if (o >= 1e6) return `${Math.round(o / 1e6)} Mo`;
	return `${Math.max(1, Math.round(o / 1e3))} Ko`;
}

export function depuis(ts: number) {
	const s = Date.now() / 1000 - ts;
	if (s < 60) return "à l'instant";
	if (s < 3600) return `il y a ${Math.floor(s / 60)} min`;
	if (s < 86400) return `il y a ${Math.floor(s / 3600)} h`;
	if (s < 86400 * 2) return 'hier';
	if (s < 86400 * 30) return `il y a ${Math.floor(s / 86400)} jours`;
	return new Date(ts * 1000).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
}

export function annees(s: Pick<Series, 'year_min' | 'year_max'>) {
	if (!s.year_min) return '';
	return s.year_min === s.year_max ? `${s.year_min}` : `${s.year_min} – ${s.year_max}`;
}

export const pourcent = (b: Book) =>
	b.progress ? Math.min(100, Math.round(((b.progress.page + 1) / Math.max(1, b.pages)) * 100)) : 0;

export const lu = (b: Book) => !!b.progress && b.progress.page >= b.pages - 1;

export function nomCourt(b: Book) {
	if (b.kind === 'oneshot') return b.title || b.series;
	return b.label || b.title || b.filename;
}

/** Couleur d'ambiance assombrie pour les fonds (évite les fonds trop clairs). */
export function ambiance(hex: string | null | undefined, force = 0.55) {
	const c = hex && /^#[0-9a-f]{6}$/i.test(hex) ? hex : '#3a3a4a';
	return `color-mix(in oklab, ${c} ${Math.round(force * 100)}%, #0a0a0d)`;
}

export const KIND_TITRES: Record<Kind, string> = {
	integrale: 'Intégrales',
	tome: 'Albums',
	oneshot: 'One-shots',
	hs: 'Hors-série'
};
