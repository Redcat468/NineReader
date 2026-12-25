<script lang="ts">
	import { restant } from './api';
	import { t } from './i18n.svelte';

	/**
	 * Barre de progression commune : pourcentage + temps restant.
	 * L'ETA reçu (serveur ou navigateur) décompte seconde par seconde entre deux mesures,
	 * pour que l'affichage reste vivant même si les mesures arrivent toutes les 1,5 s.
	 */
	let {
		valeur,
		eta = null,
		libelle = '',
		detail = '',
		taille = 'sm',
		attente = false
	}: {
		/** 0 → 1, ou null si l'avancement est inconnu (barre animée) */
		valeur: number | null;
		/** secondes restantes ; null = pas encore d'estimation */
		eta?: number | null;
		libelle?: string;
		detail?: string;
		taille?: 'xs' | 'sm' | 'md';
		/** tâche en file d'attente : pas d'ETA, barre vide */
		attente?: boolean;
	} = $props();

	let base = $state<{ eta: number; t: number } | null>(null);
	let maintenant = $state(Date.now());

	$effect(() => {
		base = eta == null ? null : { eta, t: Date.now() };
	});
	$effect(() => {
		const i = setInterval(() => (maintenant = Date.now()), 1000);
		return () => clearInterval(i);
	});

	// ne descend pas sous 1 s tant que la tâche n'est pas finie : « presque fini » plutôt que 0
	const affiche = $derived(base ? Math.max(valeur !== null && valeur >= 1 ? 0 : 1, base.eta - (maintenant - base.t) / 1000) : null);
	const pc = $derived(valeur === null ? null : Math.round(Math.max(0, Math.min(1, valeur)) * 100));
	const hauteur = { xs: 'h-1', sm: 'h-1.5', md: 'h-2' }[taille];
	const texte = { xs: 'text-[11px]', sm: 'text-xs', md: 'text-sm' }[taille];
</script>

<div class="w-full">
	{#if libelle || taille !== 'xs'}
		<div class="mb-1.5 flex items-baseline justify-between gap-3 {texte}">
			<span class="min-w-0 truncate font-semibold">{libelle}</span>
			<span class="shrink-0 text-gold tabular-nums">
				{#if attente}{t('En attente')}{:else}{pc !== null ? `${pc} % · ` : ''}<span class="text-muted">{restant(affiche)}</span>{/if}
			</span>
		</div>
	{/if}
	<div class="{hauteur} overflow-hidden rounded-full bg-white/10" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pc ?? undefined} aria-label={libelle || t('Progression')}>
		{#if pc === null && !attente}
			<div class="h-full w-1/3 animate-[glisse_1.2s_ease-in-out_infinite] rounded-full bg-gold/70"></div>
		{:else}
			<div class="h-full rounded-full bg-gold transition-[width] duration-1000 ease-linear" style:width="{pc ?? 0}%"></div>
		{/if}
	</div>
	{#if taille === 'xs' && !libelle}
		<p class="mt-1 flex justify-between gap-2 {texte} tabular-nums">
			<span class="font-semibold text-gold">{attente ? t('En attente') : pc !== null ? `${pc} %` : ''}</span>
			{#if !attente}<span class="text-muted">{restant(affiche)}</span>{/if}
		</p>
	{/if}
	{#if detail}<p class="mt-1.5 truncate {texte} text-muted">{t(detail)}</p>{/if}

</div>

<style>
	@keyframes -global-glisse {
		0% { transform: translateX(-100%); }
		100% { transform: translateX(300%); }
	}
</style>
