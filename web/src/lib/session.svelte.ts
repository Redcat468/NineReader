/** Profil connecté (cookie de session) et état d'installation du serveur. */
import { i18n, type Langue } from './i18n.svelte';

export interface Profil {
	id: number;
	name: string;
	color: string;
	role: 'admin' | 'reader';
	lang?: Langue | null;
}

interface Etat {
	user: Profil | null;
	setup: boolean;
	lang: Langue;
	version: string;
	local: boolean;
}

let etat = $state<Etat | null>(null);

export const session = {
	get etat() {
		return etat;
	},
	get user() {
		return etat?.user ?? null;
	},
	get admin() {
		return etat?.user?.role === 'admin';
	},
	async charger(f: typeof fetch = fetch) {
		const r = await f('/api/auth/me');
		etat = await r.json();
		if (etat?.user?.lang) i18n.definir(etat.user.lang, false);
		else if (typeof localStorage !== 'undefined' && !localStorage.getItem('nr-lang') && etat) i18n.definir(etat.lang, false);
		return etat!;
	},
	async deconnecter() {
		await fetch('/api/auth/logout', { method: 'POST' });
		etat = etat && { ...etat, user: null };
		location.href = '/login';
	},
	async langue(l: Langue) {
		i18n.definir(l);
		if (etat?.user) {
			await fetch('/api/auth/me', { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ lang: l }) });
			etat.user.lang = l;
		}
	}
};
