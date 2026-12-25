<script lang="ts">
	import { onMount } from 'svelte';
	import { Sparkles, Download, LoaderCircle, CheckCircle2, AlertTriangle, LogIn, LogOut, FlaskConical, ExternalLink, PenLine } from '@lucide/svelte';
	import { req } from './api';
	import { t } from './i18n.svelte';
	import { session } from './session.svelte';
	import { toasts } from './toast.svelte';

	interface Etat {
		installed: boolean;
		version: string | null;
		installing: boolean;
		install_error: string;
		install_log: string[];
		logged_in: boolean;
		method: string | null;
		account: string | null;
		api_key_in_env: boolean;
		test?: { ok: boolean; message: string };
	}

	let e = $state<Etat | null>(null);
	let test = $state<{ ok: boolean; message: string } | null>(null);
	let teste = $state(false);
	let attente = $state(false);

	async function charger() {
		const r = await req<Etat>('/api/claude/status');
		if (r.ok) e = r.data;
	}
	onMount(() => {
		charger();
		const minuteur = setInterval(() => (e?.installing || attente) && charger(), 2000);
		return () => clearInterval(minuteur);
	});
	$effect(() => {
		if (attente && e?.logged_in) {
			attente = false;
			toasts.push(t('Claude Code est connecté'));
		}
	});

	async function installer() {
		await req('/api/claude/install', 'POST');
		charger();
	}
	async function connecter() {
		const r = await req('/api/claude/login', 'POST');
		if (r.ok) {
			attente = true;
			toasts.push(t('Une fenêtre de connexion s’est ouverte sur le PC serveur'), 'info');
		} else toasts.push(t(r.data.detail || 'Échec'), 'error');
	}
	async function tester() {
		teste = true;
		test = null;
		const r = await req<Etat>('/api/claude/status?test=true');
		teste = false;
		if (r.ok) {
			e = r.data;
			test = r.data.test ?? null;
		}
	}
	async function deconnecter() {
		e = (await req<Etat>('/api/claude/logout', 'POST')).data;
	}

	const local = $derived(session.etat?.local ?? false);
	const methode = $derived(
		e?.method === 'claude.ai' ? t('abonnement claude.ai') : e?.method === 'oauth_token' ? t('jeton d’abonnement (variable d’environnement)') : e?.method
	);
</script>

<div class="rounded-2xl border border-line bg-panel/60 p-5">
	<div class="flex items-start gap-4">
		<span class="grid size-11 shrink-0 place-items-center rounded-xl bg-gold/10 text-gold"><Sparkles size={20} /></span>
		<div class="min-w-0 flex-1">
			<h3 class="font-display font-bold">{t('Identification par Claude Code')}</h3>
			<p class="mt-1 text-xs leading-relaxed text-muted">
				{t('Module complémentaire : Claude Code reconnaît chaque album déposé dans l’inbox (série, tome, auteurs, résumé) en cherchant sur le web. Il utilise ton propre abonnement Claude (Pro ou Max), jamais une clé API. Sans lui, l’ingest manuel reste disponible.')}
			</p>

			{#if !e}
				<p class="mt-4 flex items-center gap-2 text-sm text-muted"><LoaderCircle size={15} class="animate-spin" /> {t('Vérification…')}</p>
			{:else if e.installing}
				<p class="mt-4 flex items-center gap-2 text-sm"><LoaderCircle size={15} class="animate-spin text-gold" /> {t('Installation de Claude Code…')}</p>
				{#if e.install_log.length}<pre class="mt-2 max-h-28 overflow-auto rounded-lg bg-black/40 p-2 text-[11px] text-white/60">{e.install_log.join('\n')}</pre>{/if}
			{:else if !e.installed}
				{#if e.install_error}<p class="mt-4 flex items-start gap-2 text-xs whitespace-pre-wrap text-bad"><AlertTriangle size={14} class="mt-0.5 shrink-0" /> {e.install_error}</p>{/if}
				<p class="mt-4 text-xs text-muted">{t('Claude Code n’est pas installé sur le PC serveur. L’installeur officiel d’Anthropic s’exécute sans droits administrateur.')}</p>
				<div class="mt-3 flex flex-wrap gap-2">
					<button class="btn-primary !px-4 !py-2 !text-sm" onclick={installer}><Download size={15} /> {t('Installer Claude Code')}</button>
					<a class="btn-ghost !px-4 !py-2 !text-sm" href="https://code.claude.com/docs/en/setup" target="_blank" rel="noreferrer"><ExternalLink size={14} /> {t('Documentation')}</a>
				</div>
			{:else if !e.logged_in}
				<p class="mt-4 flex items-center gap-1.5 text-sm text-warn"><AlertTriangle size={15} /> {t('Installé (version {v}), mais pas connecté.', { v: e.version ?? '?' })}</p>
				{#if local}
					<p class="mt-2 text-xs text-muted">{t('Clique sur « Se connecter » : une fenêtre s’ouvre et ton navigateur te demande de te connecter à ton compte Claude.')}</p>
					<button class="btn-primary mt-3 !px-4 !py-2 !text-sm" onclick={connecter} disabled={attente}>
						{#if attente}<LoaderCircle size={15} class="animate-spin" /> {t('En attente de la connexion…')}{:else}<LogIn size={15} /> {t('Se connecter')}{/if}
					</button>
				{:else}
					<p class="mt-2 text-xs leading-relaxed text-muted">
						{t('La connexion se fait sur le PC serveur : ouvre NineReader sur ce PC (http://localhost:8420) et clique sur « Se connecter », ou tape « claude auth login » dans un terminal.')}
					</p>
				{/if}
			{:else}
				<p class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
					<span class="flex items-center gap-1.5 font-semibold text-ok"><CheckCircle2 size={15} /> {t('Connecté')}</span>
					{#if methode}<span class="text-muted">{methode}</span>{/if}
					{#if e.account}<span class="text-muted">{e.account}</span>{/if}
					<span class="text-dim">v{e.version}</span>
				</p>
				<div class="mt-3 flex flex-wrap gap-2">
					<button class="btn-ghost !px-3 !py-1.5 !text-xs" onclick={tester} disabled={teste}>
						{#if teste}<LoaderCircle size={13} class="animate-spin" />{:else}<FlaskConical size={13} />{/if} {t('Tester')}
					</button>
					{#if e.method === 'claude.ai'}<button class="btn-ghost !px-3 !py-1.5 !text-xs" onclick={deconnecter}><LogOut size={13} /> {t('Se déconnecter')}</button>{/if}
				</div>
				{#if test}<p class="mt-2 text-xs {test.ok ? 'text-ok' : 'text-bad'}">{t(test.message)}</p>{/if}
			{/if}

			{#if e?.api_key_in_env}
				<p class="mt-3 flex items-start gap-2 text-xs text-warn"><AlertTriangle size={14} class="mt-0.5 shrink-0" />
					{t('Une clé API Anthropic est définie dans l’environnement : NineReader l’ignore volontairement et passe par ton abonnement.')}</p>
			{/if}
			<p class="mt-4 flex items-center gap-1.5 text-[11px] text-dim"><PenLine size={12} /> {t('NineReader ne voit ni ne stocke jamais tes identifiants Claude.')}</p>
		</div>
	</div>
</div>
