<script lang="ts">
	import { ChevronLeft, ChevronRight } from '@lucide/svelte';
	import type { Snippet } from 'svelte';
	import { t } from './i18n.svelte';

	let {
		title,
		href = '',
		children
	}: { title: string; href?: string; children: Snippet } = $props();

	let piste: HTMLDivElement;
	let debut = $state(true);
	let fin = $state(false);

	function maj() {
		debut = piste.scrollLeft < 8;
		fin = piste.scrollLeft + piste.clientWidth >= piste.scrollWidth - 8;
	}
	function defiler(sens: number) {
		piste.scrollBy({ left: sens * piste.clientWidth * 0.85, behavior: 'smooth' });
	}
	$effect(() => {
		maj();
	});
</script>

<section class="group/row relative">
	<div class="mb-3 flex items-end justify-between px-5 sm:px-10">
		<h2 class="text-lg font-bold sm:text-xl">{title}</h2>
		{#if href}
			<a {href} class="text-xs font-semibold text-muted transition hover:text-gold">{t('Tout voir')}</a>
		{/if}
	</div>
	<div class="relative">
		<div
			bind:this={piste}
			onscroll={maj}
			class="no-scrollbar flex snap-x snap-mandatory scroll-px-5 gap-4 overflow-x-auto px-5 pt-3 pb-4 sm:scroll-px-10 sm:gap-5 sm:px-10"
		>
			{@render children()}
		</div>
		{#if !debut}
			<button
				aria-label={t('Précédent')}
				onclick={() => defiler(-1)}
				class="absolute top-0 bottom-14 left-0 hidden w-14 items-center justify-center bg-gradient-to-r from-ink to-transparent opacity-0 transition group-hover/row:opacity-100 sm:flex"
			>
				<span class="btn-icon"><ChevronLeft size={20} /></span>
			</button>
		{/if}
		{#if !fin}
			<button
				aria-label={t('Suivant')}

				onclick={() => defiler(1)}
				class="absolute top-0 right-0 bottom-14 hidden w-14 items-center justify-center bg-gradient-to-l from-ink to-transparent opacity-0 transition group-hover/row:opacity-100 sm:flex"
			>
				<span class="btn-icon"><ChevronRight size={20} /></span>
			</button>
		{/if}
	</div>
</section>
