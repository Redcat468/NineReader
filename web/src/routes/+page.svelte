<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { BookOpen, Info, Inbox, X } from '@lucide/svelte';
	import Backdrop from '$lib/Backdrop.svelte';
	import BookCard from '$lib/BookCard.svelte';
	import Cover from '$lib/Cover.svelte';
	import Row from '$lib/Row.svelte';
	import SeriesCard from '$lib/SeriesCard.svelte';
	import { annees, arreterLecture, nombre, taille, type Book, type Series } from '$lib/api';
	import { toasts } from '$lib/toast.svelte';
	import { tri } from '$lib/tri.svelte';
	import { session } from '$lib/session.svelte';
	import { t, tp } from '$lib/i18n.svelte';

	let { data } = $props();

	// À la une : les séries ajoutées le plus récemment, qui défilent toutes les 9 s
	const vedettes = $derived(
		[...data.series].sort((a, b) => b.added - a.added).filter((s) => s.summary).slice(0, 6)
	);
	let iv = $state(0);
	const v: Series | undefined = $derived(vedettes[iv % Math.max(1, vedettes.length)]);

	$effect(() => {
		if (vedettes.length < 2) return;
		const minuteur = setInterval(() => (iv = (iv + 1) % vedettes.length), 9000);
		return () => clearInterval(minuteur);
	});

	$effect(() => {
		if (tri.termine) invalidateAll();
	});

	async function arreter(b: Book) {
		const r = await arreterLecture(b.series_id);
		if (r.ok) {
			toasts.push(t('« {nom} » retirée de « Reprendre la lecture »', { nom: b.series }), 'info');
			invalidateAll();
		} else toasts.push(t('Impossible de modifier la série'), 'error');
	}

	const recentsSeries = $derived([...data.series].sort((a, b) => b.added - a.added));
</script>

<svelte:head><title>NineReader</title></svelte:head>

{#if !data.series.length}
	<div class="grid min-h-dvh place-items-center px-6 text-center">
		<div class="animate-fade-up">
			<img src="/logo-mark.png" alt="" class="mx-auto mb-6 size-20" />
			<h1 class="text-3xl font-extrabold">{t('Ta bibliothèque est vide… pour l’instant')}</h1>
			{#if session.admin}
				<p class="mx-auto mt-3 max-w-md text-muted">
					{t('Dépose des BD dans l’inbox : identifie-les avec Claude Code ou saisis leurs informations, elles seront converties et rangées.')}
				</p>
				<a href="/inbox" class="btn-primary mt-8"><Inbox size={18} /> {t('Aller à l’inbox')}</a>
			{:else}
				<p class="mx-auto mt-3 max-w-md text-muted">{t('Un administrateur doit d’abord ajouter des albums.')}</p>
			{/if}
		</div>
	</div>
{:else}
	<!-- À la une -->
	{#if v}
		<section class="relative isolate flex min-h-[78vh] items-end overflow-hidden pt-24 pb-14 sm:min-h-[86vh]">
			<Backdrop id={v.cover} color={v.color} />
			<div class="flex w-full items-end justify-between gap-10 px-5 sm:px-16">
				{#key v.id}
					<div class="max-w-2xl flex-1 animate-fade-up">
						<p class="eyebrow mb-4 flex items-center gap-2 !text-gold">
							<span class="h-px w-6 bg-gold"></span> {t('À la une')}
						</p>
						<h1 class="text-4xl leading-[0.95] font-extrabold text-balance sm:text-6xl lg:text-7xl">{v.name}</h1>
						<div class="mt-5 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-fg/80">
							{#if annees(v)}<span>{annees(v)}</span><span class="text-dim">•</span>{/if}
							<span>{tp(v.count, '{n} album', '{n} albums')}</span>
							{#if v.writers.length}<span class="text-dim">•</span><span>{v.writers.slice(0, 2).join(', ')}</span>{/if}
						</div>
						<div class="mt-4 flex flex-wrap gap-2">
							{#each v.genres.slice(0, 3) as g (g)}<span class="chip capitalize">{g}</span>{/each}
						</div>
						<p class="mt-5 line-clamp-3 max-w-xl text-[15px] leading-relaxed text-fg/75 sm:line-clamp-4">{v.summary}</p>
						<div class="mt-8 flex gap-3">
							<a href="/read/{v.cover}" class="btn-primary"><BookOpen size={18} /> {t('Lire')}</a>
							<a href="/series/{v.id}" class="btn-ghost"><Info size={18} /> {t('Voir la série')}</a>
						</div>
					</div>
					<a
						href="/series/{v.id}"
						class="mr-[4vw] hidden w-60 shrink-0 animate-fade-up rotate-2 transition duration-700 ease-out-expo hover:rotate-0 lg:block xl:w-72"
						style="animation-delay: 80ms"
					>
						<Cover id={v.cover} alt={v.name} color={v.color} eager class="aspect-[2/3] rounded-2xl shadow-[0_40px_80px_-20px_rgba(0,0,0,0.9)] ring-1 ring-white/10" />
					</a>
				{/key}
			</div>
			{#if vedettes.length > 1}
				<div class="absolute right-5 bottom-6 flex gap-1.5 sm:right-10">
					{#each vedettes as s, i (s.id)}
						<button
							aria-label={t('Afficher {nom}', { nom: s.name })}
							onclick={() => (iv = i)}
							class="h-1.5 rounded-full transition-all duration-500 {i === iv % vedettes.length ? 'w-7 bg-gold' : 'w-1.5 bg-white/30 hover:bg-white/60'}"
						></button>
					{/each}
				</div>
			{/if}
		</section>
	{/if}

	<div class="relative z-10 -mt-6 space-y-8">
		{#if data.home.continue.length}
			<Row title={t('Reprendre la lecture')}>
				{#each data.home.continue as b (b.id)}
					<div class="group/arret relative w-36 shrink-0 snap-start sm:w-44">
						<BookCard book={b} showSeries lead={t('En cours')} />
						<button
							class="absolute top-2 right-2 z-10 grid size-8 place-items-center rounded-full bg-ink/80 text-fg opacity-0 shadow-lg backdrop-blur-md transition group-hover/arret:opacity-100 hover:bg-bad hover:text-white focus-visible:opacity-100"
							title={t('Arrêter de lire « {nom} »', { nom: b.series })}
							aria-label={t('Arrêter de lire « {nom} »', { nom: b.series })}
							onclick={() => arreter(b)}
						><X size={15} /></button>
					</div>
				{/each}
			</Row>
		{/if}

		<Row title={t('Ajoutés récemment')}>
			{#each data.home.recent as b (b.id)}
				<div class="w-36 shrink-0 snap-start sm:w-44"><BookCard book={b} showSeries /></div>
			{/each}
		</Row>

		<Row title={t('Séries')} href="/series">
			{#each recentsSeries as s (s.id)}
				<div class="w-36 shrink-0 snap-start sm:w-44"><SeriesCard series={s} /></div>
			{/each}
		</Row>

		<p class="px-5 pt-6 text-center text-xs text-dim sm:px-10">
			{tp(data.home.stats.books, '{n} album', '{n} albums', { n: nombre(data.home.stats.books) })} · {tp(data.home.stats.series, '{n} série', '{n} séries', { n: nombre(data.home.stats.series) })} · {tp(data.home.stats.pages, '{n} page', '{n} pages', { n: nombre(data.home.stats.pages) })} ·

			{taille(data.home.stats.bytes)}
		</p>
	</div>
{/if}
