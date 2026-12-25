<script lang="ts">
	import { goto } from '$app/navigation';
	import { ArrowLeft, Check, LoaderCircle } from '@lucide/svelte';
	import Cover from '$lib/Cover.svelte';
	import EditForm from '$lib/EditForm.svelte';
	import { depuisLivre, libelle, req, taille, type Champs } from '$lib/api';
	import { t } from '$lib/i18n.svelte';
	import { toasts } from '$lib/toast.svelte';

	let { data } = $props();
	const b = $derived(data.book);
	let champs = $state<Champs>(depuisLivre(data.book));
	const initial = JSON.stringify(depuisLivre(data.book));
	const modifie = $derived(JSON.stringify(champs) !== initial);
	let envoi = $state(false);

	async function enregistrer() {
		envoi = true;
		const r = await req(`/api/books/${b.id}`, 'PATCH', champs);
		envoi = false;
		if (!r.ok) return toasts.push(t(r.data.error ?? 'Échec de la modification'), 'error');
		toasts.push(t('Modifications enregistrées — le fichier est mis à jour en arrière-plan'));
		goto(`/book/${b.id}`, { invalidateAll: true });
	}
</script>

<svelte:head><title>{t('Modifier')} · {b.series} {libelle(b.label)} · NineReader</title></svelte:head>
<svelte:window onkeydown={(e) => (e.ctrlKey || e.metaKey) && e.key === 's' && (e.preventDefault(), modifie && !envoi && champs.series.trim() && enregistrer())} />

<div class="mx-auto max-w-5xl px-5 pt-24 pb-32 sm:px-10">
	<a href="/book/{b.id}" class="inline-flex items-center gap-2 text-sm font-semibold text-muted transition hover:text-fg"><ArrowLeft size={16} /> {t('Retour à l’album')}</a>
	<div class="mt-6 flex items-end gap-6">
		<Cover id={b.id} alt={b.title || b.series} color={b.color} class="aspect-[2/3] w-24 shrink-0 rounded-xl ring-1 ring-white/10" />
		<div class="min-w-0">
			<p class="eyebrow">{t('Modifier l’album')}</p>
			<h1 class="mt-1 truncate text-3xl font-extrabold">{b.series} {libelle(b.label)}</h1>
			<p class="mt-1 truncate text-xs text-dim" title={b.path}>{b.path} · {taille(b.size)}</p>
		</div>
	</div>
	<div class="mt-10 rounded-3xl border border-line bg-panel/60 p-6 sm:p-8">
		<EditForm bind:champs complet />
	</div>
	<p class="mt-4 text-xs leading-relaxed text-muted">
		{t('Le fichier est renommé et rangé automatiquement d’après la série, le type, le numéro et le titre ; ses métadonnées (ComicInfo) sont réécrites. Choisir une autre série déplace l’album ; une série qui n’existe pas encore est créée.')}
	</p>
</div>

<div class="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-ink/85 backdrop-blur-xl">
	<div class="mx-auto flex max-w-5xl items-center justify-end gap-3 px-5 py-4 sm:px-10">
		{#if modifie}<span class="mr-auto text-xs text-gold">{t('Modifications non enregistrées')}</span>{/if}
		<a href="/book/{b.id}" class="btn-ghost">{t('Annuler')}</a>
		<button class="btn-primary" disabled={!modifie || envoi || !champs.series.trim()} onclick={enregistrer}>
			{#if envoi}<LoaderCircle size={16} class="animate-spin" />{:else}<Check size={16} />{/if} {t('Enregistrer')}

		</button>
	</div>
</div>
