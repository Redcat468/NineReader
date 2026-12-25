<script lang="ts">
	import { onMount } from 'svelte';
	import { slide } from 'svelte/transition';
	import { FolderOpen, Folder, HardDrive, ArrowUp, LoaderCircle, CircleCheck, CircleAlert, TriangleAlert, Library } from '@lucide/svelte';
	import Modal from '$lib/Modal.svelte';
	import { get, req } from '$lib/api';
	import { toasts } from '$lib/toast.svelte';
	import { t, tp } from '$lib/i18n.svelte';

	type Etat = { library: string; accessible: boolean; config_file: string };
	type Verif = {
		ok: boolean; verdict: string; message: string; path?: string; avertissement?: boolean;
		actifs?: number; trouves?: number; echantillon?: number; fichiers?: number; estimation_absents?: number; systeme?: string[];
	};
	type Liste = { path: string; parent: string | null; dirs: { name: string; path: string }[]; error?: string };

	let etat = $state<Etat | null>(null);
	let chemin = $state('');
	let verif = $state<Verif | null>(null);
	let verifEnCours = $state(false);
	let parcourir = $state(false);
	let liste = $state<Liste | null>(null);
	let confirmer = $state(false);
	let redemarrage = $state<'non' | 'attente' | 'echec'>('non');

	onMount(async () => {
		etat = await get<Etat>('/api/settings');
		chemin = etat.library;
	});

	async function verifier() {
		verifEnCours = true;
		verif = (await req<Verif>('/api/settings/library/check', 'POST', { path: chemin })).data;
		verifEnCours = false;
	}

	async function ouvrir(p: string) {
		liste = await get<Liste>(`/api/settings/dirs?path=${encodeURIComponent(p)}`);
	}
	async function basculerParcourir() {
		parcourir = !parcourir;
		if (parcourir) await ouvrir(etat?.accessible ? etat.library : '');
	}
	function choisirDossier(p: string) {
		chemin = p;
		verif = null;
		parcourir = false;
		verifier();
	}

	async function appliquer() {
		confirmer = false;
		const r = await req<Verif & { detail?: string }>('/api/settings/library', 'POST', { path: chemin });
		if (!r.ok) {
			toasts.push(t((r.data as any).detail ?? 'Changement refusé'), 'error');
			return;
		}
		redemarrage = 'attente';
		// le serveur redémarre : on attend qu'il réponde avec le nouveau chemin
		const voulu = r.data.path;
		for (let i = 0; i < 60; i++) {
			await new Promise((ok) => setTimeout(ok, 1000));
			try {
				const e = await get<Etat>('/api/settings');
				if (e.library === voulu) {
					location.reload();
					return;
				}
			} catch {
				/* serveur pas encore relancé */
			}
		}
		redemarrage = 'echec';
	}

	const modifie = $derived(!!etat && chemin.trim() !== '' && chemin.trim() !== etat.library);
</script>

<section class="rounded-2xl border border-line bg-panel/60 p-6">
	<div class="flex items-start gap-4">
		<div class="grid size-11 shrink-0 place-items-center rounded-xl bg-gold/12 text-gold"><Library size={20} /></div>
		<div class="min-w-0 flex-1">
			<h2 class="text-lg font-bold">{t('Emplacement de la bibliothèque')}</h2>
			<p class="mt-1 text-sm text-muted">{t('Le dossier où sont rangées les BD. NineReader y range, renomme et classe les albums, et y crée ses dossiers')} <code class="text-fg/80">_INBOX</code>, <code class="text-fg/80">_CORBEILLE</code>, <code class="text-fg/80">_ORIGINAUX</code>.</p>
			{#if etat}
				<p class="mt-3 flex flex-wrap items-center gap-2 text-sm">
					<span class="text-dim">{t('Actuellement :')}</span>
					<code class="rounded-lg bg-white/6 px-2 py-0.5 font-semibold">{etat.library}</code>
					{#if etat.accessible}<span class="inline-flex items-center gap-1 text-xs text-ok"><CircleCheck size={13} /> {t('accessible')}</span>
					{:else}<span class="inline-flex items-center gap-1 text-xs text-bad"><CircleAlert size={13} /> {t('inaccessible (disque débranché ?)')}</span>{/if}
				</p>
			{/if}
		</div>
	</div>

	<div class="mt-6">
		<label class="text-xs font-semibold tracking-wide text-muted uppercase" for="nr-biblio">{t('Nouveau dossier')}</label>
		<div class="mt-1.5 flex flex-wrap gap-2">
			<input id="nr-biblio" class="inp min-w-0 flex-1 font-mono" bind:value={chemin} placeholder={t('ex. E:\\BD')} spellcheck="false"
				oninput={() => (verif = null)} onkeydown={(e) => e.key === 'Enter' && modifie && verifier()} />
			<button class="btn-ghost" onclick={basculerParcourir}><FolderOpen size={16} /> {t('Parcourir')}</button>
			<button class="btn-ghost" disabled={!modifie || verifEnCours} onclick={verifier}>
				{#if verifEnCours}<LoaderCircle size={16} class="animate-spin" />{:else}<CircleCheck size={16} />{/if} {t('Vérifier')}
			</button>
		</div>

		{#if parcourir && liste}
			<div class="mt-3 overflow-hidden rounded-xl border border-line bg-panel-2/70" transition:slide={{ duration: 160 }}>
				<div class="flex items-center gap-2 border-b border-line px-3 py-2 text-sm">
					<button class="btn-icon !size-8" title={t('Dossier parent')} disabled={liste.parent === null} onclick={() => ouvrir(liste?.parent ?? '')}><ArrowUp size={15} /></button>
					<code class="min-w-0 flex-1 truncate text-muted">{liste.path || t('Ce PC')}</code>
					{#if liste.path}<button class="btn-primary !py-1.5 text-xs" onclick={() => choisirDossier(liste!.path)}>{t('Choisir ce dossier')}</button>{/if}
				</div>
				<ul class="max-h-72 overflow-y-auto py-1">
					{#each liste.dirs as d (d.path)}
						<li>
							<button class="flex w-full items-center gap-2.5 px-4 py-2 text-left text-sm hover:bg-white/6" onclick={() => ouvrir(d.path)}>
								{#if liste.path === ''}<HardDrive size={15} class="text-muted" />{:else}<Folder size={15} class="text-gold/80" />{/if}
								{d.name}
							</button>
						</li>
					{/each}
					{#if !liste.dirs.length}<li class="px-4 py-3 text-sm text-dim">{liste.error ? t(liste.error) : t('Aucun sous-dossier')}</li>{/if}
				</ul>
			</div>
		{/if}

		{#if verif}
			<div class="mt-4 rounded-xl border p-4 text-sm {verif.ok ? (verif.avertissement ? 'border-warn/40 bg-warn/8' : 'border-ok/35 bg-ok/8') : 'border-bad/40 bg-bad/8'}" transition:slide={{ duration: 160 }}>
				<p class="flex items-start gap-2 font-medium">
					{#if !verif.ok}<CircleAlert size={17} class="mt-0.5 shrink-0 text-bad" />
					{:else if verif.avertissement}<TriangleAlert size={17} class="mt-0.5 shrink-0 text-warn" />
					{:else}<CircleCheck size={17} class="mt-0.5 shrink-0 text-ok" />{/if}
					<span>{t(verif.message)}</span>
				</p>
				{#if verif.fichiers !== undefined}
					<p class="mt-2 pl-6 text-xs text-muted">
						{tp(verif.fichiers, '{n} fichier BD dans ce dossier', '{n} fichiers BD dans ce dossier', { n: `${verif.fichiers}${verif.fichiers >= 3000 ? '+' : ''}` })}
						{#if verif.actifs}· {t('{trouves}/{echantillon} albums actuels retrouvés', { trouves: verif.trouves ?? 0, echantillon: verif.echantillon ?? 0 })}{/if}
						{#if verif.systeme?.length}· {t('dossiers NineReader présents : {liste}', { liste: verif.systeme.join(', ') })}{/if}
					</p>
				{/if}
				{#if verif.ok}
					<div class="mt-4 pl-6"><button class="btn-primary" onclick={() => (confirmer = true)}>{t('Utiliser ce dossier…')}</button></div>
				{/if}
			</div>
		{/if}
	</div>
</section>

<Modal bind:open={confirmer} title={t('Changer de bibliothèque ?')}>
	<div class="space-y-3 text-sm leading-relaxed text-muted">
		<p>{t('NineReader va utiliser')} <code class="text-fg">{verif?.path}</code> {t('au lieu de')} <code class="text-fg">{etat?.library}</code>.</p>
		<p>{t('Le serveur redémarre (quelques secondes), puis analyse le nouveau dossier. Les fichiers de l’ancien dossier ne sont ni déplacés ni supprimés.')}</p>
		{#if verif?.avertissement}<p class="text-warn">{tp(verif.estimation_absents ?? 0, 'Environ {n} album absent de ce dossier sera marqué « disparu » (et retiré de la tablette s’il y était téléchargé).', 'Environ {n} albums absents de ce dossier seront marqués « disparus » (et retirés de la tablette s’ils y étaient téléchargés).')}</p>{/if}
	</div>
	{#snippet actions()}
		<button class="btn-ghost" onclick={() => (confirmer = false)}>{t('Annuler')}</button>
		<button class="btn-primary" onclick={appliquer}>{t('Changer et redémarrer')}</button>
	{/snippet}
</Modal>

{#if redemarrage !== 'non'}
	<div class="fixed inset-0 z-[80] grid place-items-center bg-ink/85 backdrop-blur-sm">
		<div class="rounded-2xl border border-line bg-panel p-8 text-center">
			{#if redemarrage === 'attente'}
				<LoaderCircle size={32} class="mx-auto animate-spin text-gold" />
				<p class="mt-4 font-semibold">{t('Redémarrage du serveur…')}</p>
				<p class="mt-1 text-sm text-muted">{t('La page se rechargera toute seule.')}</p>
			{:else}
				<CircleAlert size={32} class="mx-auto text-bad" />
				<p class="mt-4 font-semibold">{t('Le serveur ne répond pas')}</p>
				<p class="mt-1 max-w-sm text-sm text-muted">{t('Le réglage est enregistré. Relancer NineReader sur le PC, puis recharger cette page.')}</p>
				<button class="btn-ghost mt-4" onclick={() => location.reload()}>{t('Recharger')}</button>

			{/if}
		</div>
	</div>
{/if}
