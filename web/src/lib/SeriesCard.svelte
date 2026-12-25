<script lang="ts">
	import Cover from './Cover.svelte';
	import type { Series } from './api';
	import { tp } from './i18n.svelte';

	let { series }: { series: Series } = $props();
</script>

<a href="/series/{series.id}" class="group block outline-none">
	<div class="relative aspect-[2/3]">
		{#if series.count > 1}
			<!-- effet « pile d'albums » -->
			<div
				class="absolute inset-x-3 -top-1.5 bottom-3 rounded-xl bg-white/10 transition duration-500 ease-out-expo group-hover:-top-2.5"
			></div>
			<div
				class="absolute inset-x-1.5 -top-0.5 bottom-1.5 rounded-xl bg-white/15 transition duration-500 ease-out-expo group-hover:-top-1"
			></div>
		{/if}
		<div
			class="absolute inset-0 overflow-hidden rounded-xl shadow-[0_10px_30px_-12px_rgba(0,0,0,0.8)] ring-1 ring-white/5 transition duration-500 ease-out-expo group-hover:-translate-y-1 group-hover:ring-white/25 group-focus-visible:ring-2 group-focus-visible:ring-gold"
		>
			<Cover id={series.cover} alt={series.name} color={series.color} class="size-full" />
			{#if series.count > 1}<span
				class="absolute right-2 bottom-2 rounded-full bg-black/70 px-2 py-0.5 text-[11px] font-bold text-white backdrop-blur-md"
			>
				{series.count}
			</span>{/if}
			{#if series.read === series.count}
				<div class="absolute inset-x-0 bottom-0 h-1 bg-gold"></div>
			{/if}
		</div>
	</div>
	<div class="mt-2.5 px-0.5">
		<p class="truncate text-[13px] font-semibold text-fg/95 group-hover:text-white">{series.name}</p>
		<p class="truncate text-xs text-muted">
			{tp(series.count, '{n} album', '{n} albums')}{series.year_min
 ? ` · ${series.year_min}` : ''}
		</p>
	</div>
</a>
