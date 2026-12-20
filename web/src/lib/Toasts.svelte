<script lang="ts">
	import { CircleCheck, CircleAlert, Info } from '@lucide/svelte';
	import { fly } from 'svelte/transition';
	import { flip } from 'svelte/animate';
	import { toasts } from './toast.svelte';
</script>

<div class="pointer-events-none fixed bottom-6 left-1/2 z-[70] flex -translate-x-1/2 flex-col items-center gap-2">
	{#each toasts.list as t (t.id)}
		<div
			animate:flip={{ duration: 200 }}
			transition:fly={{ y: 20, duration: 250 }}
			class="pointer-events-auto flex items-center gap-2.5 rounded-full border border-line bg-panel-2/95 px-5 py-3 text-sm font-medium shadow-2xl backdrop-blur-xl"
		>
			{#if t.kind === 'ok'}<CircleCheck size={17} class="text-ok" />{:else if t.kind === 'error'}<CircleAlert size={17} class="text-bad" />{:else}<Info size={17} class="text-gold" />{/if}
			{t.text}
		</div>
	{/each}
</div>
