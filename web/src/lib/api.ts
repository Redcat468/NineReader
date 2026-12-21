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
	number_end?: number | null;
	status?: string;
	trashed_at?: number | null;
	cover_page?: number;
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
	custom_summary?: boolean;
	added: number;
	read: number;
	pages: number;
	stopped?: number | null;
	in_progress?: boolean;
	books?: Book[];
}

/** « Arrêter de lire » : la série quitte « Reprendre la lecture » (la progression est gardée). */
export async function arreterLecture(seriesId: string) {
	return req(`/api/series/${seriesId}/stop`, 'POST');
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
	id: string;
	duplicate: boolean;
	existing: string | null;
	proposal: Proposition | null;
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
	queued?: string[];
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

// ------------------------------------------------------------------ gestion
export interface Job {
	id: number;
	type: string;
	label: string;
	status: 'pending' | 'running' | 'done' | 'error';
	progress: number;
	detail: string;
	error: string;
	created: number;
	started: number | null;
	finished: number | null;
	result: unknown;
}

/** Proposition de Claude (format du script de tri). */
export interface Proposition {
	serie: string;
	type: string;
	tome: number | null;
	tome_fin: number | null;
	titre: string;
	annee: number | null;
	editeur: string;
	scenaristes: string[];
	dessinateurs: string[];
	coloristes: string[];
	genres: string[];
	resume: string;
	langue: string;
	sens_lecture: string;
	source_url: string;
	confiance: number;
	remarque: string;
}

/** Champs vides pour une saisie manuelle (série devinée depuis le nom du fichier). */
export function champsVides(nomFichier = ''): Champs {
	const base = nomFichier.replace(/\.[^.]+$/, '').replace(/[_.]+/g, ' ').trim();
	const m = base.match(/^(.*?)(?:\s*[-–]\s*|\s+)(?:t(?:ome)?\.?\s*)?(\d{1,3})(?:\D.*)?$/i);
	return {
		series: (m ? m[1] : base).trim(), kind: 'tome', number: m ? Number(m[2]) : null, number_end: null, title: '', year: null,
		publisher: '', writer: '', penciller: '', colorist: '', genre: '', summary: '', lang: 'fr', manga: false, web: '', notes: ''
	};
}

/** Champs éditables d'un album (format serveur). */
export interface Champs {
	series: string;
	kind: Kind;
	number: number | null;
	number_end: number | null;
	title: string;
	year: number | null;
	publisher: string;
	writer: string;
	penciller: string;
	colorist: string;
	genre: string;
	summary: string;
	lang: string;
	manga: boolean;
	web: string;
	notes: string;
}

const TYPE_VERS_KIND: Record<string, Kind> = { album: 'tome', numero: 'tome', recueil: 'oneshot', 'one-shot': 'oneshot', integrale: 'integrale', 'hors-serie': 'hs' };
const KIND_VERS_TYPE: Record<Kind, string> = { tome: 'album', oneshot: 'one-shot', integrale: 'integrale', hs: 'hors-serie' };

export function depuisProposition(p: Proposition): Champs {
	return {
		series: p.serie, kind: TYPE_VERS_KIND[p.type] ?? 'tome', number: p.tome, number_end: p.tome_fin, title: p.titre ?? '',
		year: p.annee, publisher: p.editeur ?? '', writer: (p.scenaristes ?? []).join(', '), penciller: (p.dessinateurs ?? []).join(', '),
		colorist: (p.coloristes ?? []).join(', '), genre: (p.genres ?? []).join(', '), summary: p.resume ?? '', lang: p.langue ?? 'fr',
		manga: p.sens_lecture === 'droite_gauche', web: p.source_url ?? '', notes: p.remarque ?? ''
	};
}

export function versProposition(c: Champs) {
	const l = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean);
	return {
		serie: c.series, type: KIND_VERS_TYPE[c.kind], tome: c.number, tome_fin: c.number_end, titre: c.title, annee: c.year,
		editeur: c.publisher, scenaristes: l(c.writer), dessinateurs: l(c.penciller), coloristes: l(c.colorist), genres: l(c.genre),
		resume: c.summary, langue: c.lang, sens_lecture: c.manga ? 'droite_gauche' : 'gauche_droite', source_url: c.web, remarque: c.notes
	};
}

export function depuisLivre(b: Book): Champs {
	return {
		series: b.series, kind: b.kind, number: b.number, number_end: b.number_end ?? null, title: b.title ?? '', year: b.year,
		publisher: b.publisher ?? '', writer: b.writer ?? '', penciller: b.penciller ?? '', colorist: b.colorist ?? '',
		genre: b.genre ?? '', summary: b.summary ?? '', lang: b.lang ?? '', manga: !!b.manga, web: b.web ?? '', notes: b.notes ?? ''
	};
}

export async function req<T = any>(url: string, method = 'GET', body?: unknown): Promise<{ ok: boolean; status: number; data: T }> {
	const r = await fetch(url, {
		method,
		headers: body !== undefined ? { 'content-type': 'application/json' } : undefined,
		body: body !== undefined ? JSON.stringify(body) : undefined
	});
	const data = await r.json().catch(() => ({}));
	return { ok: r.ok, status: r.status, data };
}
