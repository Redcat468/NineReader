<script lang="ts">
	import { BookOpen, Play, RotateCcw } from '@lucide/svelte';
	import Backdrop from '$lib/Backdrop.svelte';
	import BookCard from '$lib/BookCard.svelte';
	import Cover from '$lib/Cover.svelte';
	import { annees, KIND_TITRES, lu, nombre, nomCourt, type Kind } from '$lib/api';

	let { data } = $props();
	const s = $derived(data.series);
	const livres = $derived(s.books ?? []);

	const groupes = $derived.by(() => {
		const ordre: Kind[] = ['integrale', 'tome', 'oneshot', 'hs'];
		return ordre
			.map((k) => ({ k, titre: KIND_TITRES[k], livres: livres.filter((b) => b.kind === k) }))
			.filter((g) => g.livres.length);
	});

	// Bouton principal : reprendre l'album en cours, sinon le premier non lu
	const suivant = $derived(
		livres.find((b) => b.progress && !lu(b)) ?? groupes.flatMap((g) => g.livres).find((b) => !lu(b)) ?? livres[0]
	);
	const enCours = $derived(!!suivant?.progress && !lu(suivant));
	let resumeOuvert = $state(false);
</script>

<svelte:head><title>{s.name} · ComicBase</title></svelte:head>

<section class="relative isolate overflow-hidden pt-28 pb-10">
	<Backdrop id={s.cover} color={s.color} />
	<div class="flex flex-col gap-8 px-5 sm:flex-row sm:items-end sm:gap-10 sm:px-10">
		<div class="w-40 shrink-0 animate-fade-up sm:w-56 lg:w-64">
			<Cover id={s.cover} alt={s.name} color={s.color} eager class="aspect-[2/3] rounded-2xl shadow-[0_30px_70px_-20px_rgba(0,0,0,0.9)] ring-1 ring-white/10" />
		</div>
		<div class="max-w-3xl flex-1 animate-fade-up" style="animation-delay: 60ms">
			<p class="eyebrow">Série</p>
			<h1 class="mt-2 text-4xl leading-[0.95] font-extrabold text-balance sm:text-6xl">{s.name}</h1>
			<div class="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-fg/80">
				{#if annees(s)}<span>{annees(s)}</span><span class="text-dim">•</span>{/if}
				<span>{s.count} album{s.count > 1 ? 's' : ''}</span>
				<span class="text-dim">•</span><span>{nombre(s.pages)} pages</span>
				{#if s.publisher.length}<span class="text-dim">•</span><span>{s.publisher.join(', ')}</span>{/if}
			</div>
			{#if s.genres.length}
				<div class="mt-4 flex flex-wrap gap-2">
					{#each s.genres as g (g)}<a href="/series?genre={encodeURIComponent(g)}" class="chip capitalize transition hover:border-white/25 hover:text-fg">{g}</a>{/each}
				</div>
			{/if}
			{#if s.summary}
				<button class="mt-5 block text-left" onclick={() => (resumeOuvert = !resumeOuvert)}>
					<p class="max-w-2xl text-[15px] leading-relaxed text-fg/75 {resumeOuvert ? '' : 'line-clamp-3'}">{s.summary}</p>
				</button>
			{/if}
			<dl class="mt-5 grid max-w-2xl grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
				{#if s.writers.length}<dt class="text-muted">Scénario</dt><dd>{s.writers.join(', ')}</dd>{/if}
				{#if s.artists.length}<dt class="text-muted">Dessin</dt><dd>{s.artists.join(', ')}</dd>{/if}
			</dl>
			{#if suivant}
				<div class="mt-7 flex flex-wrap items-center gap-3">
					<a href="/read/{suivant.id}" class="btn-primary">
						{#if enCours}<Play size={18} fill="currentColor" /> Reprendre {nomCourt(suivant)}{:else}<BookOpen size={18} /> Lire {nomCourt(suivant)}{/if}
					</a>
					{#if s.read}
						<span class="flex items-center gap-1.5 text-xs text-muted"><RotateCcw size={13} /> {s.read}/{s.count} lu{s.read > 1 ? 's' : ''}</span>
					{/if}
				</div>
			{/if}
		</div>
	</div>
</section>

<div class="space-y-12 px-5 pt-4 sm:px-10">
	{#each groupes as g (g.k)}
		<section>
			{#if groupes.length > 1}
				<h2 class="mb-5 flex items-baseline gap-3 text-xl font-bold">
					{g.titre} <span class="text-sm font-medium text-dim">{g.livres.length}</span>
				</h2>
			{/if}
			<div class="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-x-5 gap-y-8 sm:grid-cols-[repeat(auto-fill,minmax(165px,1fr))]">
				{#each g.livres as b, i (b.id)}
					<div class="animate-fade-up" style="animation-delay: {Math.min(i, 20) * 30}ms"><BookCard book={b} /></div>
				{/each}
			</div>
		</section>
	{/each}
</div>
