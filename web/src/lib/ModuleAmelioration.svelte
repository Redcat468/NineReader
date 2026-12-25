<script lang="ts">
	import { Cpu, Download, LoaderCircle, Trash2, CheckCircle2, AlertTriangle } from '@lucide/svelte';
	import { moduleAmelioration as m } from './amelioration.svelte';
	import { taille } from './api';
	import Progression from './Progression.svelte';
	import { t } from './i18n.svelte';

	let { compact = false }: { compact?: boolean } = $props();
	const e = $derived(m.etat);
	let confirmer = $state(false);

	$effect(() => m.suivre());
</script>

<div class="rounded-2xl border border-line bg-panel/60 p-5">
	<div class="flex items-start gap-4">
		<span class="grid size-11 shrink-0 place-items-center rounded-xl bg-gold/10 text-gold"><Cpu size={20} /></span>
		<div class="min-w-0 flex-1">
			<h3 class="font-display font-bold">{t('Module d’amélioration des scans')}</h3>
			<p class="mt-1 text-xs leading-relaxed text-muted">
				{t('Complément facultatif : redonne du net aux scans basse définition (IllustrationJaNai + Real-ESRGAN), sur la carte graphique NVIDIA. Il s’installe et tourne à part ; NineReader fonctionne sans lui.')}
			</p>

			{#if !e}
				<p class="mt-4 flex items-center gap-2 text-sm text-muted"><LoaderCircle size={15} class="animate-spin" /> {t('Vérification…')}</p>
			{:else if !e.available}
				<p class="mt-4 text-sm text-warn">{t('Disponible uniquement sous Windows pour l’instant.')}</p>
			{:else if e.install.running}
				<div class="mt-4">
					<Progression valeur={e.install.progress} eta={e.install.eta} libelle={t('Installation en cours')} detail={e.install.message} />
				</div>
			{:else if e.installed}
				<p class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
					<span class="flex items-center gap-1.5 font-semibold text-ok"><CheckCircle2 size={15} /> {t('Installé')}</span>
					{#if e.device}<span class="text-muted">{e.device}</span>{/if}
					<span class="text-muted">{e.running ? t('en marche') : t('en veille (démarre à la demande)')}</span>
					{#if e.size}<span class="text-dim">{taille(e.size)}</span>{/if}
				</p>
				{#if !compact}
					<div class="mt-4">
						{#if confirmer}
							<span class="text-xs text-muted">{t('Supprimer le module ({taille}) ? Les albums déjà améliorés restent tels quels.', { taille: taille(e.size) })}</span>
							<button class="btn ml-2 !px-3 !py-1.5 !text-xs bg-bad text-white hover:bg-bad/80" onclick={() => { confirmer = false; m.desinstaller(); }}>{t('Désinstaller')}</button>
							<button class="btn-ghost !px-3 !py-1.5 !text-xs" onclick={() => (confirmer = false)}>{t('Annuler')}</button>
						{:else}
							<button class="btn-ghost !px-3 !py-1.5 !text-xs" disabled={e.busy} onclick={() => (confirmer = true)}><Trash2 size={13} /> {t('Désinstaller')}</button>
						{/if}
					</div>
				{/if}
			{:else}
				{#if e.install.error}
					<p class="mt-4 flex items-start gap-2 text-xs whitespace-pre-wrap text-bad"><AlertTriangle size={14} class="mt-0.5 shrink-0" /> {t(e.install.error)}</p>
				{/if}
				<p class="mt-4 text-xs text-muted">{t('Téléchargement d’environ 4 Go (PyTorch CUDA + modèles), 5 à 15 minutes selon la connexion.')}</p>
				<button class="btn-primary mt-3 !px-4 !py-2 !text-sm" onclick={() => m.installer()}><Download size={15} /> {t('Installer le module')}</button>

			{/if}
		</div>
	</div>
</div>
