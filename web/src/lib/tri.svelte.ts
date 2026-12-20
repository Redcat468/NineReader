import type { Job, TriState } from './api';

type Etat = TriState & { jobs_busy?: boolean; job?: Job | null; waiting?: boolean };

export interface Ligne {
	n: number;
	text: string;
}

/** État du tri partagé par toute l'interface, alimenté en direct par /api/tri/stream (SSE). */
class TriLive {
	state = $state<Etat | null>(null);
	lignes = $state<Ligne[]>([]);
	/** incrémenté quand un tri se termine : les pages rechargent leurs données */
	termine = $state(0);
	private es: EventSource | null = null;
	private curseur = 0;

	get actif() {
		return !!this.state && (this.state.running || this.state.external);
	}
	/** une opération de gestion (renommage, corbeille…) est en cours */
	get occupe() {
		return !!this.state?.jobs_busy;
	}
	get job() {
		return this.state?.job ?? null;
	}

	connecter() {
		if (this.es || typeof EventSource === 'undefined') return;
		this.es = new EventSource(`/api/tri/stream?cursor=${this.curseur}`);
		this.es.addEventListener('line', (e) => {
			const l: Ligne = JSON.parse((e as MessageEvent).data);
			if (l.n < this.curseur) this.lignes = []; // nouveau tri : le serveur a remis le compteur à zéro
			this.curseur = l.n;
			this.lignes.push(l);
			if (this.lignes.length > 2000) this.lignes.splice(0, this.lignes.length - 2000);
		});
		this.es.addEventListener('state', (e) => {
			const s: Etat = JSON.parse((e as MessageEvent).data);
			const avant = this.actif || this.occupe;
			this.state = s;
			if (avant && !this.actif && !this.occupe) this.termine++;
		});
		this.es.onerror = () => {
			// reconnexion automatique gérée par EventSource ; on repart du dernier curseur
			this.es?.close();
			this.es = null;
			setTimeout(() => this.connecter(), 2000);
		};
	}

	nouveauTri() {
		this.lignes = [];
		this.curseur = 0;
		this.es?.close();
		this.es = null;
		this.connecter();
	}
}

export const tri = new TriLive();
