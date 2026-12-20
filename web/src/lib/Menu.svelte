<script lang="ts">
	import { EllipsisVertical } from '@lucide/svelte';
	import type { Snippet } from 'svelte';
	import { scale } from 'svelte/transition';

	let { children, label = 'Actions' }: { children: Snippet; label?: string } = $props();
	let open = $state(false);
</script>

<svelte:window onclick={() => (open = false)} />

<div class="relative">
	<button class="btn-ghost !px-3" aria-label={label} onclick={(e) => { e.stopPropagation(); open = !open; }}>
		<EllipsisVertical size={18} />
	</button>
	{#if open}
		<div
			class="absolute right-0 z-50 mt-2 w-64 overflow-hidden rounded-2xl border border-line bg-panel-2/95 p-1.5 shadow-2xl backdrop-blur-xl"
			transition:scale={{ start: 0.95, duration: 140 }}
			role="menu"
		>
			{@render children()}
		</div>
	{/if}
</div>
