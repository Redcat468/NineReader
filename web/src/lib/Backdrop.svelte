<script lang="ts">
	import { ambiance, cover } from './api';

	/** Fond « affiche floutée » façon Plex : couverture très agrandie + dégradés de couleur d'ambiance. */
	let { id, color = null }: { id: string; color?: string | null } = $props();
</script>

<div class="pointer-events-none absolute inset-0 -z-10 overflow-hidden" aria-hidden="true">
	{#key id}
		<div class="absolute inset-0 animate-fade" style:background={ambiance(color, 0.5)}>
			<img
				src={cover(id)}
				alt=""
				class="absolute -inset-[10%] size-[120%] object-cover opacity-70 blur-[70px] saturate-[1.6]"
			/>
		</div>
	{/key}
	<div class="absolute inset-0 bg-gradient-to-r from-ink via-ink/55 to-transparent"></div>
	<div class="absolute inset-0 bg-gradient-to-t from-ink via-ink/20 to-transparent"></div>
	<div
		class="absolute inset-0 opacity-[0.06] mix-blend-overlay"
		style="background-image: url(&quot;data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence baseFrequency='.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E&quot;)"
	></div>
</div>
