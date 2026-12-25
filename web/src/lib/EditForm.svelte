<script lang="ts">
	import { onMount } from 'svelte';
	import { CircleCheck, CirclePlus } from '@lucide/svelte';
	import { get, type Champs, type Kind } from './api';
	import { t } from './i18n.svelte';

	let { champs = $bindable(), complet = false }: { champs: Champs; complet?: boolean } = $props();
	let series = $state<string[]>([]);
	onMount(async () => (series = await get<string[]>('/api/series-names')));

	const types = $derived<[Kind, string][]>([['tome', t('Album / tome')], ['integrale', t('Intégrale')], ['hs', t('Hors-série')], ['oneshot', t('One-shot')]]);
	const num = (v: string) => (v.trim() === '' ? null : Number(v.replace(',', '.')));

	// série existante (même nom, à la casse près) ou nouvelle
	const existante = $derived(series.find((s) => s.toLowerCase() === champs.series.trim().toLowerCase()));
	const suggestions = $derived(
		champs.series.trim().length < 1 || existante
			? []
			: series.filter((s) => s.toLowerCase().includes(champs.series.trim().toLowerCase())).slice(0, 6)
	);
</script>

<div class="space-y-7 text-sm">
	<fieldset class="grid grid-cols-6 gap-x-4 gap-y-4">
		<legend class="sec">{t('Identification')}</legend>
		<label class="col-span-6 sm:col-span-4">
			<span class="lbl">{t('Série')}</span>
			<input class="inp" list="nr-series" bind:value={champs.series} required placeholder={t('Choisir une série existante ou saisir un nouveau nom')} />
			<datalist id="nr-series">{#each series as s (s)}<option value={s}></option>{/each}</datalist>
			{#if champs.series.trim()}
				{#if existante}
					<span class="mt-1.5 flex items-center gap-1.5 text-xs text-ok"><CircleCheck size={13} /> {existante !== champs.series.trim() ? t('Série existante : « {nom} »', { nom: existante }) : t('Série existante')}</span>
				{:else}
					<span class="mt-1.5 flex items-center gap-1.5 text-xs text-gold"><CirclePlus size={13} /> {t('Nouvelle série : elle sera créée')}</span>
					{#if suggestions.length}
						<span class="mt-1.5 flex flex-wrap gap-1.5">
							{#each suggestions as s (s)}
								<button type="button" class="rounded-full border border-line px-2.5 py-0.5 text-xs text-muted transition hover:border-gold/50 hover:text-fg" onclick={() => (champs.series = s)}>{s}</button>
							{/each}
						</span>
					{/if}
				{/if}
			{/if}
		</label>
		<label class="col-span-6 sm:col-span-2">
			<span class="lbl">{t('Type')}</span>
			<select class="inp" bind:value={champs.kind}>
				{#each types as [k, l] (k)}<option value={k}>{l}</option>{/each}
			</select>
		</label>
		{#if champs.kind !== 'oneshot'}
			<label class="col-span-3 sm:col-span-2">
				<span class="lbl">{champs.kind === 'integrale' ? t('Du tome') : t('Numéro')}</span>
				<input class="inp" inputmode="decimal" value={champs.number ?? ''} oninput={(e) => (champs.number = num(e.currentTarget.value))} />
			</label>
			{#if champs.kind === 'integrale'}
				<label class="col-span-3 sm:col-span-2">
					<span class="lbl">{t('Au tome')}</span>
					<input class="inp" inputmode="decimal" value={champs.number_end ?? ''} oninput={(e) => (champs.number_end = num(e.currentTarget.value))} />
				</label>
			{/if}
		{/if}
		<label class="col-span-6 {champs.kind === 'oneshot' ? '' : champs.kind === 'integrale' ? 'sm:col-span-2' : 'sm:col-span-4'}">
			<span class="lbl">{t('Titre')}</span>
			<input class="inp" bind:value={champs.title} />
		</label>
	</fieldset>

	<fieldset class="grid grid-cols-6 gap-x-4 gap-y-4">
		<legend class="sec">{t('Auteurs & édition')}</legend>
		<label class="col-span-6 sm:col-span-3">
			<span class="lbl">{t('Scénario')}</span>
			<input class="inp" bind:value={champs.writer} placeholder={t('Séparés par des virgules')} />
		</label>
		<label class="col-span-6 sm:col-span-3">
			<span class="lbl">{t('Dessin')}</span>
			<input class="inp" bind:value={champs.penciller} />
		</label>
		<label class="col-span-6 sm:col-span-3">
			<span class="lbl">{t('Couleurs')}</span>
			<input class="inp" bind:value={champs.colorist} />
		</label>
		<label class="col-span-6 sm:col-span-3">
			<span class="lbl">{t('Éditeur')}</span>
			<input class="inp" bind:value={champs.publisher} />
		</label>
		<label class="col-span-3 sm:col-span-2">
			<span class="lbl">{t('Année')}</span>
			<input class="inp" inputmode="numeric" value={champs.year ?? ''} oninput={(e) => (champs.year = num(e.currentTarget.value))} />
		</label>
		<label class="col-span-3 sm:col-span-1">
			<span class="lbl">{t('Langue')}</span>
			<input class="inp" bind:value={champs.lang} placeholder="fr" />
		</label>
		<label class="col-span-6 sm:col-span-3">
			<span class="lbl">{t('Genres')}</span>
			<input class="inp" bind:value={champs.genre} placeholder={t('western, aventure')} />
		</label>
	</fieldset>

	<fieldset class="grid grid-cols-6 gap-x-4 gap-y-4">
		<legend class="sec">{t('Contenu')}</legend>
		<label class="col-span-6">
			<span class="lbl">{t('Résumé')}</span>
			<textarea class="inp min-h-28 resize-y leading-relaxed" bind:value={champs.summary}></textarea>
		</label>
		<label class="col-span-6 flex cursor-pointer items-center gap-3">
			<input type="checkbox" class="size-4 accent-[var(--color-gold)]" bind:checked={champs.manga} />
			<span>{t('Lecture de droite à gauche (manga)')}</span>
		</label>
		{#if complet}
			<label class="col-span-6">
				<span class="lbl">{t('Notes')}</span>
				<textarea class="inp min-h-16 resize-y leading-relaxed" bind:value={champs.notes} placeholder={t('Édition, état, remarques…')}></textarea>
			</label>
			<label class="col-span-6">
				<span class="lbl">{t('Lien source')}</span>

				<input class="inp" type="url" bind:value={champs.web} placeholder="https://www.bedetheque.com/…" />
			</label>
		{/if}
	</fieldset>
</div>

<style>
	.sec {
		margin-bottom: 0.9rem;
		font-family: var(--font-display);
		font-size: 0.95rem;
		font-weight: 700;
		color: var(--color-fg);
	}
	.lbl {
		display: block;
		margin-bottom: 0.35rem;
		font-size: 0.72rem;
		font-weight: 600;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--color-muted);
	}
</style>
