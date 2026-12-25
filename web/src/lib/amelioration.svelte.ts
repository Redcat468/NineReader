import { untrack } from 'svelte';
import { get, req, type EtatModule } from './api';
import { toasts } from './toast.svelte';
import { t } from './i18n.svelte';

/** État partagé du module d'amélioration, rafraîchi tant qu'une installation ou une tâche tourne. */
class ModuleAmelioration {
	etat = $state<EtatModule | null>(null);
	#minuteur: ReturnType<typeof setInterval> | null = null;
	#abonnes = 0;
	#termine: (() => void)[] = [];

	#enVol = false;

	async rafraichir() {
		if (this.#enVol) return; // jamais deux requêtes d'état en parallèle (elles s'empileraient)
		this.#enVol = true;
		const avant = this.etat;
		try {
			this.etat = await get<EtatModule>('/api/enhance/status');
		} catch {
			return;
		} finally {
			this.#enVol = false;
		}
		const e = this.etat;
		// une tâche vient de se terminer : prévient les pages abonnées (rechargement des données)
		if (avant && avant.jobs.length > e.jobs.length) this.#termine.forEach((f) => f());
		if (avant?.install.running && !e.install.running) {
			if (e.install.error) toasts.push(t('Échec de l’installation du module'), 'error');
			else toasts.push(t('Module d’amélioration installé'));
		}
		this.#planifier();
	}

	#planifier() {
		const actif = !!this.etat && (this.etat.install.running || this.etat.jobs.length > 0);
		if (actif && this.#abonnes > 0 && !this.#minuteur) this.#minuteur = setInterval(() => this.rafraichir(), 1500);
		if ((!actif || this.#abonnes === 0) && this.#minuteur) {
			clearInterval(this.#minuteur);
			this.#minuteur = null;
		}
	}

	/** À appeler dans un $effect : suit l'état tant que le composant est affiché. */
	suivre(quandTermine?: () => void) {
		// untrack : appelé depuis un $effect, il ne doit pas dépendre de `etat` — sinon chaque
		// réponse relancerait l'effet, donc une nouvelle requête, en boucle sans fin
		return untrack(() => this.#suivre(quandTermine));
	}

	#suivre(quandTermine?: () => void) {
		this.#abonnes++;
		if (quandTermine) this.#termine.push(quandTermine);
		this.rafraichir();
		return () => {
			this.#abonnes--;
			if (quandTermine) this.#termine = this.#termine.filter((f) => f !== quandTermine);
			this.#planifier();
		};
	}

	async installer() {
		const r = await req('/api/enhance/install', 'POST');
		if (!r.ok) toasts.push(t(r.data.detail ?? 'Impossible de lancer l’installation'), 'error');
		await this.rafraichir();
	}

	async desinstaller() {
		const r = await req('/api/enhance/uninstall', 'POST');
		if (!r.ok) toasts.push(t(r.data.detail ?? 'Impossible de désinstaller'), 'error');
		else toasts.push(t('Module désinstallé'));

		await this.rafraichir();
	}
}

export const moduleAmelioration = new ModuleAmelioration();
