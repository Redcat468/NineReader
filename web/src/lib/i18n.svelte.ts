/**
 * Traductions : les clés sont les textes français (langue source), `en.ts` donne l'anglais.
 * t('Lire') ; t('{n} albums', { n: 3 }). Texte absent du dictionnaire : affiché en français.
 * Langue : choix du profil, sinon celui de ce navigateur, sinon langue du serveur, sinon navigateur.
 */
import en from './i18n/en';

export type Langue = 'fr' | 'en';
const DICTS: Record<Langue, Record<string, string>> = { fr: {}, en };

function initiale(): Langue {
	if (typeof localStorage !== 'undefined') {
		const l = localStorage.getItem('nr-lang');
		if (l === 'fr' || l === 'en') return l;
	}
	if (typeof navigator !== 'undefined' && !navigator.language.toLowerCase().startsWith('fr')) return 'en';
	return 'fr';
}

const depart = initiale();
let langue = $state<Langue>(depart);
if (typeof document !== 'undefined') document.documentElement.lang = depart;



export const i18n = {
	get lang() {
		return langue;
	},
	get locale() {
		return langue === 'en' ? 'en-GB' : 'fr-FR';
	},
	definir(l: Langue | null | undefined, memoriser = true) {
		if (l !== 'fr' && l !== 'en') return;
		langue = l;
		if (memoriser && typeof localStorage !== 'undefined') localStorage.setItem('nr-lang', l);
		if (typeof document !== 'undefined') document.documentElement.lang = l;
	}
};

export function t(fr: string, vars?: Record<string, string | number>): string {
	let s = DICTS[langue][fr] ?? fr;
	if (vars) s = s.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? String(vars[k]) : `{${k}}`));
	return s;
}

/** Pluriel simple : tp(n, '{n} album', '{n} albums') */
export function tp(n: number, un: string, plusieurs: string, vars?: Record<string, string | number>) {
	return t(n > 1 ? plusieurs : un, { n, ...vars });
}
