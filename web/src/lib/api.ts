import { i18n, t } from './i18n.svelte';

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
	enhanced?: Amelioration | null;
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

/** Session expirée (401) ou serveur à installer (503 setup) : retour à l'écran adéquat. */
function rediriger(r: Response) {
	if (typeof location === 'undefined') return;
	if (r.status === 401 && !location.pathname.startsWith('/login')) location.href = `/login?next=${encodeURIComponent(location.pathname + location.search)}`;
	if (r.status === 503 && !location.pathname.startsWith('/setup')) r.clone().json().then((d) => d?.setup && (location.href = '/setup')).catch(() => {});
}

export async function get<T>(url: string, f: Fetch = fetch): Promise<T> {
	const r = await f(url);
	if (!r.ok) {
		rediriger(r);
		throw new Error(`${r.status} ${url}`);
	}
	return r.json();
}

export async function send(url: string, method = 'POST', body?: unknown) {
	const r = await fetch(url, {
		method,
		headers: body ? { 'content-type': 'application/json' } : undefined,
		body: body ? JSON.stringify(body) : undefined
	});
	if (r.status === 401) rediriger(r);
	return r.json().catch(() => ({}));
}

export const cover = (id: string) => `/api/covers/${id}.webp`;
export const pageUrl = (id: string, n: number, original = false) => `/api/books/${id}/pages/${n}${original ? '?original=1' : ''}`;

// ------------------------------------------------------------------ formatage
// formateur recréé quand la langue change (lecture de i18n.locale : réactif dans les templates)
let nf = { locale: '', f: new Intl.NumberFormat('fr-FR') };
export const nombre = (n: number) => {
	if (nf.locale !== i18n.locale) nf = { locale: i18n.locale, f: new Intl.NumberFormat(i18n.locale) };
	return nf.f.format(n);
};

export function taille(o: number) {
	if (o >= 1e9) return t('{n} Go', { n: (o / 1e9).toLocaleString(i18n.locale, { maximumFractionDigits: 1 }) });
	if (o >= 1e6) return t('{n} Mo', { n: Math.round(o / 1e6) });
	return t('{n} Ko', { n: Math.max(1, Math.round(o / 1e3)) });
}

export function depuis(ts: number) {
	const s = Date.now() / 1000 - ts;
	if (s < 60) return t('à l’instant');
	if (s < 3600) return t('il y a {n} min', { n: Math.floor(s / 60) });
	if (s < 86400) return t('il y a {n} h', { n: Math.floor(s / 3600) });
	if (s < 86400 * 2) return t('hier');
	if (s < 86400 * 30) return t('il y a {n} jours', { n: Math.floor(s / 86400) });
	return new Date(ts * 1000).toLocaleDateString(i18n.locale, { day: 'numeric', month: 'long', year: 'numeric' });
}

/** Date courte dans la langue de l'interface. */
export const dateCourte = (ts: number) => new Date(ts * 1000).toLocaleDateString(i18n.locale);

export function annees(s: Pick<Series, 'year_min' | 'year_max'>) {
	if (!s.year_min) return '';
	return s.year_min === s.year_max ? `${s.year_min}` : `${s.year_min} – ${s.year_max}`;
}

export const pourcent = (b: Book) =>
	b.progress ? Math.min(100, Math.round(((b.progress.page + 1) / Math.max(1, b.pages)) * 100)) : 0;

export const lu = (b: Book) => !!b.progress && b.progress.page >= b.pages - 1;

/**
 * Libellé de tome calculé par le serveur (« Tome 3 », « Intégrale T1 à T3 », « Hors-série 2 »…),
 * traduit côté client.
 */
export function libelle(l: string | null | undefined): string {
	if (!l) return '';
	let m = l.match(/^Intégrale T(\S+) à T(\S+)$/);
	if (m) return t('Intégrale T{a} à T{b}', { a: m[1], b: m[2] });
	m = l.match(/^(Tome|Intégrale|Hors-série)(?: (\S+))?$/);
	if (!m) return l;
	const n = m[2];
	if (m[1] === 'Tome') return n ? t('Tome {n}', { n }) : l;
	if (m[1] === 'Intégrale') return n ? t('Intégrale {n}', { n }) : t('Intégrale');
	return n ? t('Hors-série {n}', { n }) : t('Hors-série');
}

export function nomCourt(b: Book) {
	if (b.kind === 'oneshot') return b.title || b.series;
	return libelle(b.label) || b.title || b.filename;
}

/** Couleur d'ambiance assombrie pour les fonds (évite les fonds trop clairs). */
export function ambiance(hex: string | null | undefined, force = 0.55) {
	const c = hex && /^#[0-9a-f]{6}$/i.test(hex) ? hex : '#3a3a4a';
	return `color-mix(in oklab, ${c} ${Math.round(force * 100)}%, #0a0a0d)`;
}

// accesseurs : le titre suit la langue courante
export const KIND_TITRES: Record<Kind, string> = {
	get integrale() {
		return t('Intégrales');
	},
	get tome() {
		return t('Albums');
	},
	get oneshot() {
		return t('One-shots');
	},
	get hs() {
		return t('Hors-série');
	}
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
	key?: string | null;
	/** secondes restantes estimées par le serveur (null : pas encore d'estimation) */
	eta?: number | null;
}

// ------------------------------------------------------------------ module d'amélioration
export interface Amelioration {
	at: number;
	force: number;
	improved: number;
	pages: number;
}

export interface EtatModule {
	available: boolean;
	installed: boolean;
	running: boolean;
	device: string | null;
	size: number;
	busy: boolean;
	jobs: Job[];
	install: { running: boolean; progress: number; message: string; error: string; eta?: number | null };
}

export interface PlancheTest {
	n: number;
	width: number;
	height: number;
	source: [number, number];
	skipped: boolean;
	seconds: number;
	mp: number;
	bytes?: number;
	images: { original: string; janai: string; esrgan: string; thumb: string };
}

export interface Apercu {
	pages: PlancheTest[];
	total: number;
	seconds_per_page: number;
	estimate: number;
	size: number;
	enhanced: Amelioration | null;
	default_force: number;
	all_hd: boolean;
	hd_share: number;
	bytes: number;
}

/** Calcul des planches de test, suivi par le navigateur. */
export interface EtatApercu {
	status: 'idle' | 'running' | 'done' | 'error';
	phase?: 'demarrage' | 'envoi' | 'modeles' | 'planche';
	done?: number;
	total?: number;
	progress?: number;
	eta?: number;
	elapsed?: number;
	error?: string;
	result?: Apercu | null;
}

/** Tâche d'amélioration en cours (ou en attente) pour un album, d'après l'état du module. */
export const tacheAmelioration = (e: EtatModule | null, id: string) => e?.jobs.find((j) => j.key === `amelioration:${id}`) ?? null;

export function duree(s: number) {
	if (s < 60) return t('{n} s', { n: Math.max(1, Math.round(s)) });
	if (s < 3600) return t('{n} min', { n: Math.round(s / 60) });
	return t('{h} h {m}', { h: Math.floor(s / 3600), m: String(Math.round((s % 3600) / 60)).padStart(2, '0') });
}

/** Temps restant lisible, arrondi d'autant plus que l'échéance est lointaine (inutile d'afficher « 47 min 13 s »). */
export function restant(s: number | null | undefined): string {
	if (s == null || !isFinite(s)) return t('estimation…');
	if (s < 5) return t('presque fini');
	if (s < 60) return t('encore {n} s', { n: Math.ceil(s / 5) * 5 });
	if (s < 600) {
		const m = Math.floor(s / 60);
		const r = Math.round((s % 60) / 15) * 15;
		return r === 0 ? t('encore {n} min', { n: m }) : r === 60 ? t('encore {n} min', { n: m + 1 }) : t('encore {m} min {s}', { m, s: r });
	}
	if (s < 3600) return t('encore {n} min', { n: Math.round(s / 60) });
	return t('encore {h} h {m}', { h: Math.floor(s / 3600), m: String(Math.round((s % 3600) / 60)).padStart(2, '0') });
}

/**
 * Temps restant côté navigateur (téléversements, téléchargements) : même principe que le serveur —
 * vitesse moyenne + vitesse récente, a priori facultatif, lissage pour ne pas sauter.
 */
export class Estimateur {
	#points: [number, number][] = [];
	#eta: number | null = null;
	#tEta = 0;
	constructor(public prior: number | null = null) {}

	noter(p: number, t = performance.now() / 1000) {
		const d = this.#points.at(-1);
		if (d && p <= d[1]) return;
		this.#points.push([t, p]);
		while (this.#points.length > 3 && t - this.#points[1][0] > 30) this.#points.splice(1, 1);
	}

	restant(p: number, t = performance.now() / 1000): number | null {
		if (p >= 1) return 0;
		const m: [number, number][] = [];
		const [t0, p0] = this.#points[0] ?? [t, 0];
		if (p > p0 && t - t0 >= 0.8) {
			m.push([((1 - p) * (t - t0)) / (p - p0), 1]);
			const r = this.#points[1];
			if (this.#points.length >= 3 && r && p > r[1] && t - r[0] >= 1.5) m.push([((1 - p) * (t - r[0])) / (p - r[1]), 1.5]);
		}
		if (this.prior) {
			const w = 2 * Math.max(0, 1 - (t - t0) / 20) * Math.max(0, 1 - p / 0.15) + (m.length ? 0 : 1);
			if (w > 0) m.push([this.prior * (1 - p), w]);
		}
		if (!m.length) return null;
		let brut = m.reduce((a, [v, w]) => a + v * w, 0) / m.reduce((a, [, w]) => a + w, 0);
		if (this.#eta !== null) {
			const attendu = Math.max(0, this.#eta - (t - this.#tEta));
			brut = attendu + (brut - attendu) * Math.min(1, 0.25 + (t - this.#tEta) / 5);
		}
		this.#eta = brut;
		this.#tEta = t;
		return brut;
	}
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
	if (r.status === 401) rediriger(r);
	const data = await r.json().catch(() => ({}));
	return { ok: r.ok, status: r.status, data };
}
