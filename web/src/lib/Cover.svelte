<script lang="ts">
	import { cover } from './api';

	let {
		id,
		alt = '',
		color = null,
		class: cls = '',
		eager = false
	}: { id: string; alt?: string; color?: string | null; class?: string; eager?: boolean } = $props();

	let charge = $state(false);
	let erreur = $state(false);
</script>

<div
	class="relative overflow-hidden bg-panel {cls}"
	style:background-color={color ? `color-mix(in oklab, ${color} 35%, #16161d)` : undefined}
>
	{#if !erreur}
		<img
			src={cover(id)}
			{alt}
			loading={eager ? 'eager' : 'lazy'}
			decoding="async"
			draggable="false"
			class="absolute inset-0 size-full object-cover transition-[opacity,transform] duration-700 ease-out-expo {charge
				? 'scale-100 opacity-100'
				: 'scale-[1.03] opacity-0'}"
			onload={() => (charge = true)}
			onerror={() => (erreur = true)}
		/>
	{/if}
	{#if erreur}
		<div class="absolute inset-0 grid place-items-center p-3 text-center font-display text-sm text-white/60">
			{alt}
		</div>
	{/if}
</div>
