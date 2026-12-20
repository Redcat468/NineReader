<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { BookOpen, Play, Download, ChevronLeft, ChevronRight, ExternalLink, Undo2, Check, ArrowLeft } from '@lucide/svelte';
	import Backdrop from '$lib/Backdrop.svelte';
	import Cover from '$lib/Cover.svelte';
	import { depuis, lu, nombre, pourcent, send, taille } from '$lib/api';

	let { data } = $props();
	const b = $derived(data.book);
	const fini = $derived(lu(b));
	const pc = $derived(pourcent(b));

	const infos = $derived(
		[
			['Scénario', b.writer],
			['Dessin', b.penciller],
			['Couleurs', b.colorist],
			['Éditeur', b.publisher],
			['Année', b.year ? String(b.year) : ''],
			['Genres', b.genre],
			['Pages', nombre(b.pages)],
			['Langue', b.lang ? b.lang.toUpperCase() : ''],
			['Sens de lecture', b.manga ? 'Droite → gauche (manga)' : ''],
			['Fichier', `${b.filename} · ${taille(b.size)}`],
			['Ajouté', depuis(b.added)]
		].filter(([, v]) => v)
	);

	async function marquer(lire: boolean) {
		if (lire) await send(`/api/books/${b.id}/progress`, 'PUT', { page: b.pages - 1 });
		else await send(`/api/books/${b.id}/progress`, 'DELETE');
		invalidateAll();
	}
</script>

<svelte:head><title>{b.series} {b.label} · ComicBase</title></svelte:head>

<section class="relative isolate min-h-[70vh] overflow-hidden pt-24 pb-12">
	<Backdrop id={b.id} color={b.color} />
	<div class="px-5 sm:px-10">
		<a href="/series/{b.series_id}" class="inline-flex items-center gap-2 text-sm font-semibold text-muted transition hover:text-fg">
			<ArrowLeft size={16} /> {b.series}
		</a>
	</div>
	<div class="mt-6 flex flex-col gap-8 px-5 sm:flex-row sm:gap-12 sm:px-10">
		<div class="w-48 shrink-0 animate-fade-up sm:w-64 lg:w-72">
			<a href="/read/{b.id}" class="group relative block">
				<Cover id={b.id} alt={b.title || b.series} color={b.color} eager class="aspect-[2/3] rounded-2xl shadow-[0_30px_70px_-20px_rgba(0,0,0,0.9)] ring-1 ring-white/10" />
				<span class="absolute inset-0 grid place-items-center rounded-2xl bg-black/40 opacity-0 transition group-hover:opacity-100">
					<span class="grid size-16 place-items-center rounded-full bg-gold text-ink shadow-xl"><BookOpen size={26} /></span>
				</span>
				{#if pc > 0 && !fini}
					<div class="absolute inset-x-3 bottom-3 h-1.5 overflow-hidden rounded-full bg-black/60"><div class="h-full bg-gold" style:width="{pc}%"></div></div>
				{/if}
			</a>
		</div>

		<div class="max-w-3xl flex-1 animate-fade-up" style="animation-delay: 60ms">
			{#if b.label}<p class="eyebrow !text-gold">{b.label}</p>{/if}
			<h1 class="mt-2 text-4xl leading-[0.98] font-extrabold text-balance sm:text-5xl">{b.title || b.series}</h1>
			{#if b.title}<p class="mt-2 text-lg text-fg/70">{b.series}</p>{/if}

			<div class="mt-7 flex flex-wrap items-center gap-3">
				<a href="/read/{b.id}" class="btn-primary">
					{#if b.progress && !fini}<Play size={18} fill="currentColor" /> Reprendre p. {b.progress.page + 1}{:else}<BookOpen size={18} /> {fini ? 'Relire' : 'Lire'}{/if}
				</a>
				<a href="/api/books/{b.id}/download" class="btn-ghost" download><Download size={18} /> Télécharger</a>
				{#if fini || b.progress}
					<button class="btn-ghost" onclick={() => marquer(false)}><Undo2 size={17} /> Non lu</button>
				{:else}
					<button class="btn-ghost" onclick={() => marquer(true)}><Check size={17} /> Marquer lu</button>
				{/if}
			</div>

			{#if b.summary}
				<p class="mt-7 max-w-2xl text-[15px] leading-relaxed text-fg/80">{b.summary}</p>
			{/if}

			<dl class="mt-7 grid max-w-2xl grid-cols-[auto_1fr] gap-x-8 gap-y-2 border-t border-line pt-6 text-sm">
				{#each infos as [k, v] (k)}
					<dt class="text-muted">{k}</dt>
					<dd class="min-w-0 break-words capitalize-first">{v}</dd>
				{/each}
			</dl>
			{#if b.notes || b.web}
				<div class="mt-6 max-w-2xl rounded-xl border border-line bg-white/[0.03] p-4 text-xs leading-relaxed text-muted">
					{#if b.notes}<p>{b.notes}</p>{/if}
					{#if b.web}
						<a href={b.web} target="_blank" rel="noreferrer" class="mt-2 inline-flex items-center gap-1.5 font-semibold text-fg/80 hover:text-gold">
							Source <ExternalLink size={12} />
						</a>
					{/if}
				</div>
			{/if}
		</div>
	</div>
</section>

{#if b.siblings && b.siblings.length > 1}
	<section class="px-5 sm:px-10">
		<div class="mb-4 flex items-center justify-between">
			<h2 class="text-lg font-bold">Dans la même série</h2>
			<div class="flex gap-2">
				<a href={b.prev ? `/book/${b.prev}` : undefined} class="btn-icon {b.prev ? '' : 'pointer-events-none opacity-30'}" aria-label="Album précédent"><ChevronLeft size={18} /></a>
				<a href={b.next ? `/book/${b.next}` : undefined} class="btn-icon {b.next ? '' : 'pointer-events-none opacity-30'}" aria-label="Album suivant"><ChevronRight size={18} /></a>
			</div>
		</div>
		<div class="no-scrollbar -mx-5 flex gap-4 overflow-x-auto px-5 pb-4 sm:-mx-10 sm:px-10">
			{#each b.siblings as x (x.id)}
				<a href="/book/{x.id}" class="group w-28 shrink-0 sm:w-32" aria-current={x.id === b.id ? 'page' : undefined}>
					<Cover id={x.id} alt={x.label} class="aspect-[2/3] rounded-lg ring-1 transition {x.id === b.id ? 'ring-2 ring-gold' : 'ring-white/5 group-hover:ring-white/30'}" />
					<p class="mt-2 truncate text-xs font-semibold {x.id === b.id ? 'text-gold' : 'text-muted group-hover:text-fg'}">{x.label || x.title}</p>
				</a>
			{/each}
		</div>
	</section>
{/if}

<style>
	.capitalize-first::first-letter {
		text-transform: uppercase;
	}
</style>
