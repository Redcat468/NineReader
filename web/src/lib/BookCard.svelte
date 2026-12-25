<script lang="ts">
	import { Check } from '@lucide/svelte';
	import Cover from './Cover.svelte';
	import { libelle, lu, nomCourt, pourcent, type Book } from './api';
	import { t } from './i18n.svelte';

	let {
		book,
		showSeries = false,
		lead = ''
	}: { book: Book; showSeries?: boolean; lead?: string } = $props();

	const fini = $derived(lu(book));
	const pc = $derived(pourcent(book));
</script>

<a href="/book/{book.id}" class="group block outline-none" title={book.filename}>
	<div
		class="relative aspect-[2/3] overflow-hidden rounded-xl shadow-[0_10px_30px_-12px_rgba(0,0,0,0.8)] ring-1 ring-white/5 transition duration-500 ease-out-expo group-hover:-translate-y-1 group-hover:shadow-[0_24px_50px_-16px_rgba(0,0,0,0.9)] group-hover:ring-white/25 group-focus-visible:ring-2 group-focus-visible:ring-gold"
	>
		<Cover id={book.id} alt={nomCourt(book)} color={book.color} class="size-full" />
		<div
			class="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/50 via-transparent to-transparent opacity-0 transition duration-300 group-hover:opacity-100"
		></div>
		{#if book.label && book.kind !== 'oneshot'}
			<span
				class="absolute top-2 left-2 rounded-md bg-black/65 px-1.5 py-0.5 text-[10px] font-bold tracking-wide text-white/90 backdrop-blur-md"
			>
				{book.kind === 'tome' ? t('T{n}', { n: book.number ?? '' }) : book.kind === 'integrale' ? t('INTÉGRALE') : t('HS')}
			</span>
		{/if}
		{#if fini}
			<span class="absolute top-2 right-2 grid size-6 place-items-center rounded-full bg-gold text-ink shadow-lg">
				<Check size={14} strokeWidth={3} />
			</span>
		{:else if pc > 0}
			<div class="absolute inset-x-0 bottom-0 h-1 bg-black/60">
				<div class="h-full bg-gold" style:width="{pc}%"></div>
			</div>
		{/if}
	</div>
	<div class="mt-2.5 px-0.5">
		{#if lead}<p class="eyebrow mb-0.5 !text-[10px] text-gold">{lead}</p>{/if}
		<p class="truncate text-[13px] font-semibold text-fg/95 group-hover:text-white">
			{showSeries ? book.series : nomCourt(book)}
		</p>
		<p class="truncate text-xs text-muted">
			{#if showSeries}
				{[book.kind === 'oneshot' ? '' : libelle(book.label), book.title]
.filter(Boolean).join(' · ') || ' '}
			{:else}
				{book.title && book.kind !== 'oneshot' ? book.title : book.year ?? ' '}
			{/if}
		</p>
	</div>
</a>
