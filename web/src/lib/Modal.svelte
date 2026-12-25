<script lang="ts">
	import { X } from '@lucide/svelte';
	import type { Snippet } from 'svelte';
	import { fade, fly } from 'svelte/transition';
	import { t } from './i18n.svelte';

	let {
		open = $bindable(false),
		title,
		wide = false,
		large = false,
		children,
		actions
	}: { open: boolean; title: string; wide?: boolean; large?: boolean; children: Snippet; actions?: Snippet } = $props();
</script>

<svelte:window onkeydown={(e) => open && e.key === 'Escape' && (open = false)} />

{#if open}
	<div class="fixed inset-0 z-[60] bg-black/70 backdrop-blur-sm" transition:fade={{ duration: 150 }} onclick={() => (open = false)} role="presentation"></div>
	<div class="pointer-events-none fixed inset-0 z-[61] grid place-items-center p-4">
		<div
			class="pointer-events-auto flex max-h-[88vh] w-full flex-col overflow-hidden rounded-3xl border border-line bg-panel shadow-2xl {large ? 'max-w-6xl' : wide ? 'max-w-3xl' : 'max-w-lg'}"
			transition:fly={{ y: 16, duration: 220 }}
			role="dialog"
			aria-modal="true"
			aria-label={title}
		>
			<div class="flex items-center justify-between border-b border-line px-6 py-4">
				<h2 class="font-display text-lg font-bold">{title}</h2>
				<button class="btn-icon !size-8" onclick={() => (open = false)} aria-label={t('Fermer')}
><X size={16} /></button>
			</div>
			<div class="overflow-y-auto px-6 py-5">{@render children()}</div>
			{#if actions}<div class="flex items-center justify-end gap-2 border-t border-line bg-ink-2/60 px-6 py-4">{@render actions()}</div>{/if}
		</div>
	</div>
{/if}
