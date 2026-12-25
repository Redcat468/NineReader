<script lang="ts">
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { Search } from '@lucide/svelte';
	import SeriesCard from '$lib/SeriesCard.svelte';
	import { nombre } from '$lib/api';
	import { t, tp } from '$lib/i18n.svelte';

	let { data } = $props();

	type Tri = 'az' | 'recent' | 'annee' | 'taille';
	let filtre = $state('');
	let genre = $state(page.url.searchParams.get('genre') ?? '');
	let ordre = $state<Tri>('az');

	const genres = $derived.by(() => {
		const n = new Map<string, number>();
		for (const s of data.series) for (const g of s.genres) n.set(g, (n.get(g) ?? 0) + 1);
		return [...n.entries()].sort((a, b) => b[1] - a[1]).slice(0, 14).map(([g]) => g);
	});

	const liste = $derived.by(() => {
		const q = filtre.trim().toLowerCase();
		let l = data.series.filter(
			(s) =>
				(!genre || s.genres.includes(genre)) &&
				(!q || s.name.toLowerCase().includes(q) || [...s.writers, ...s.artists].some((a) => a.toLowerCase().includes(q)))
		);
		if (ordre === 'recent') l = [...l].sort((a, b) => b.added - a.added);
		if (ordre === 'annee') l = [...l].sort((a, b) => (a.year_min ?? 9999) - (b.year_min ?? 9999));
		if (ordre === 'taille') l = [...l].sort((a, b) => b.count - a.count);
		return l;
	});

	function choisirGenre(g: string) {
		genre = genre === g ? '' : g;
		const u = new URL(page.url);
		if (genre) u.searchParams.set('genre', genre);
		else u.searchParams.delete('genre');
		goto(u, { replaceState: true, keepFocus: true, noScroll: true });
	}

	const total = $derived(data.series.reduce((n, s) => n + s.count, 0));
</script>

<svelte:head><title>{t('Bibliothèque')} · NineReader</title></svelte:head>

<div class="px-5 pt-28 sm:px-10">
	<div class="flex flex-wrap items-end justify-between gap-6">
		<div class="animate-fade-up">
			<p class="eyebrow">{t('Bibliothèque')}</p>
			<h1 class="mt-1 text-4xl font-extrabold sm:text-5xl">{t('Toutes les séries')}</h1>
			<p class="mt-2 text-sm text-muted">{tp(data.series.length, '{n} série', '{n} séries', { n: nombre(data.series.length) })} · {tp(total, '{n} album', '{n} albums', { n: nombre(total) })}</p>
		</div>
		<div class="flex flex-wrap items-center gap-3">
			<label class="flex h-10 items-center gap-2 rounded-full border border-line bg-white/5 px-3.5 focus-within:border-gold/60">
				<Search size={15} class="text-muted" />
				<input bind:value={filtre} placeholder={t('Filtrer…')} class="w-40 bg-transparent text-sm outline-none placeholder:text-dim" />
			</label>
			<div class="flex rounded-full border border-line bg-white/5 p-1 text-xs font-semibold">
				{#each [['az', t('A–Z')], ['recent', t('Récents')], ['annee', t('Année')], ['taille', t('Albums')]] as [k, l] (k)}
					<button
						onclick={() => (ordre = k as Tri)}
						class="rounded-full px-3 py-1.5 transition {ordre === k ? 'bg-white text-ink' : 'text-muted hover:text-fg'}">{l}</button
					>
				{/each}
			</div>
		</div>
	</div>

	{#if genres.length}
		<div class="no-scrollbar -mx-5 mt-6 flex gap-2 overflow-x-auto px-5 sm:mx-0 sm:flex-wrap sm:px-0">
			{#each genres as g (g)}
				<button
					onclick={() => choisirGenre(g)}
					class="shrink-0 rounded-full border px-3.5 py-1.5 text-xs font-semibold capitalize transition {genre === g
						? 'border-gold bg-gold text-ink'
						: 'border-line bg-white/5 text-muted hover:border-white/20 hover:text-fg'}">{g}</button
				>
			{/each}
		</div>
	{/if}

	<div class="mt-10 grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-x-5 gap-y-9 sm:grid-cols-[repeat(auto-fill,minmax(170px,1fr))]">
		{#each liste as s, i (s.id)}
			<div class="animate-fade-up" style="animation-delay: {Math.min(i, 24) * 25}ms"><SeriesCard series={s} /></div>
		{/each}
	</div>
	{#if !liste.length}
		<p class="py-24 text-center text-muted">{t('Aucune série ne correspond.')}</p>

	{/if}
</div>
