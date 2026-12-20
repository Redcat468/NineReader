<script lang="ts">
	import type { Component } from 'svelte';
	let { icon: Icon, label, danger = false, onclick }: { icon: Component<any>; label: string; danger?: boolean; onclick: () => void } = $props();
</script>

<button
	role="menuitem"
	class="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition {danger ? 'text-bad hover:bg-bad/10' : 'hover:bg-white/8'}"
	{onclick}
>
	<Icon size={16} class={danger ? '' : 'text-muted'} />
	{label}
</button>
