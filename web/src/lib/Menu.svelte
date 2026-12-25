<script lang="ts">
	import { EllipsisVertical } from '@lucide/svelte';
	import type { Snippet } from 'svelte';
	import { scale } from 'svelte/transition';
	import { t } from './i18n.svelte';

	let { children, label = '', declencheur, classe = 'btn-ghost !px-3' }: { children: Snippet; label?: string; declencheur?: Snippet; classe?: string } = $props();
	let open = $state(false);
	let bouton: HTMLButtonElement;
	let pos = $state({ top: 0, right: 0, haut: false });

	/** Le menu est rendu à la racine du document : il n'est jamais coupé ni recouvert
	 *  par un parent en overflow-hidden / isolate / transform. */
	function portail(node: HTMLElement) {
		document.body.appendChild(node);
		return { destroy: () => node.remove() };
	}

	function placer() {
		const r = bouton.getBoundingClientRect();
		const haut = window.innerHeight - r.bottom < 320 && r.top > window.innerHeight - r.bottom;
		pos = { top: haut ? r.top - 8 : r.bottom + 8, right: Math.max(8, window.innerWidth - r.right), haut };
	}

	function basculer(e: MouseEvent) {
		e.stopPropagation();
		if (!open) placer();
		open = !open;
	}
</script>

<svelte:window onclick={() => (open = false)} onkeydown={(e) => e.key === 'Escape' && (open = false)} onresize={() => (open = false)} onscroll={() => open && placer()} />

<button bind:this={bouton} class={classe} aria-label={label || t('Actions')} aria-haspopup
="menu" aria-expanded={open} onclick={basculer}>
	{#if declencheur}{@render declencheur()}{:else}<EllipsisVertical size={18} />{/if}
</button>
{#if open}
	<div
		use:portail
		class="fixed z-[70] w-64 overflow-hidden rounded-2xl border border-line bg-panel-2/95 p-1.5 shadow-2xl backdrop-blur-xl"
		style="right: {pos.right}px; {pos.haut ? `bottom: ${window.innerHeight - pos.top}px` : `top: ${pos.top}px`}; transform-origin: {pos.haut ? 'bottom right' : 'top right'}"
		transition:scale={{ start: 0.95, duration: 140 }}
		role="menu"
		tabindex="-1"
	>
		{@render children()}
	</div>
{/if}
