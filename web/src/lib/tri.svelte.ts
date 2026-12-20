import type { TriState } from './api';

export interface Ligne {
	n: number;
	text: string;
}

/** État du tri partagé par toute l'interface, alimenté en direct par /api/tri/stream (SSE). */
class TriLive {
	state = $state<TriState | null>(null);
	lignes = $state<Ligne[]>([]);
	/** incrémenté quand un tri se termine : les pages rechargent leurs données */
	termine = $state(0);
	private es: EventSource | null = null;
	private curseur = 0;

	get actif() {
		return !!this.state && (this.state.running || this.state.external);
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
			const s: TriState = JSON.parse((e as MessageEvent).data);
			const etaitActif = this.actif;
			this.state = s;
			if (etaitActif && !this.actif) this.termine++;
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
