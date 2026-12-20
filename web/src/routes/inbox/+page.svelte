<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { Sparkles, Square, Upload, FileArchive, Folder, FileText, AlertTriangle, RotateCcw, ChevronDown, FlaskConical, Inbox as InboxIcon, CheckCircle2, Terminal } from '@lucide/svelte';
	import { slide, fade } from 'svelte/transition';
	import { depuis, send, taille } from '$lib/api';
	import { tri } from '$lib/tri.svelte';

	let { data } = $props();

	let console_: HTMLDivElement | undefined = $state();
	let suivre = $state(true);
	let erreur = $state('');
	let survol = $state(false);
	let envois = $state<{ nom: string; pc: number; ok?: boolean; err?: string }[]>([]);
	let ouvert = $state<string | null>(null);
	let maintenant = $state(Date.now());

	const enCours = $derived(tri.actif);
	const etat = $derived(tri.state);

	$effect(() => {
		const t = setInterval(() => (maintenant = Date.now()), 1000);
		return () => clearInterval(t);
	});

	// rafraîchit les listes pendant et après un tri
	$effect(() => {
		if (!enCours) return;
		const t = setInterval(() => invalidateAll(), 4000);
		return () => clearInterval(t);
	});
	$effect(() => {
		if (tri.termine) invalidateAll();
	});

	// défilement automatique du journal
	$effect(() => {
		tri.lignes.length;
		if (suivre && console_) requestAnimationFrame(() => console_!.scrollTo({ top: console_!.scrollHeight, behavior: 'smooth' }));
	});

	async function lancer(simulation = false) {
		erreur = '';
		tri.nouveauTri();
		const r = await send('/api/tri/start', 'POST', { simulation });
		if (!r.ok) erreur = r.error ?? 'Impossible de lancer le tri.';
	}

	async function arreter() {
		await send('/api/tri/stop');
	}

	function duree(debut: number | null, fin: number | null) {
		if (!debut) return '';
		const s = Math.max(0, Math.round((fin ? fin * 1000 : maintenant) / 1000 - debut));
		return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`;
	}

	// ---------------------------------------------------------------- dépôt de fichiers
	const EXT = ['.cbz', '.zip', '.cbr', '.rar', '.cb7', '.7z', '.pdf'];
	let selecteur: HTMLInputElement;

	function deposer(fichiers: FileList | File[]) {
		for (const f of Array.from(fichiers)) {
			const ok = EXT.some((e) => f.name.toLowerCase().endsWith(e));
			const item = $state({ nom: f.name, pc: 0, ok: undefined as boolean | undefined, err: ok ? undefined : 'Format non pris en charge' });
			envois.unshift(item);
			if (!ok) continue;
			const fd = new FormData();
			fd.append('fichiers', f, f.name);
			const xhr = new XMLHttpRequest();
			xhr.upload.onprogress = (e) => (item.pc = e.lengthComputable ? Math.round((e.loaded / e.total) * 100) : 50);
			xhr.onload = () => {
				item.ok = xhr.status === 200;
				item.pc = 100;
				if (!item.ok) item.err = `Erreur ${xhr.status}`;
				invalidateAll();
			};
			xhr.onerror = () => (item.err = 'Envoi interrompu');
			xhr.open('POST', '/api/inbox/upload');
			xhr.send(fd);
		}
	}

	async function remettre(folder: string, name: string) {
		await send('/api/inbox/review/requeue', 'POST', { folder, name });
		invalidateAll();
	}

	function classeLigne(t: string) {
		const m = t.replace(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\s+/, '');
		if (m.startsWith('•')) return 'text-white font-semibold mt-2';
		if (m.includes('À VÉRIFIER') || m.includes('serait mis')) return 'text-warn';
		if (m.includes('!!') || m.toLowerCase().includes('erreur')) return 'text-bad';
		if (m.startsWith('Terminé') || m.startsWith('Rien à trier')) return 'text-gold font-semibold mt-2';
		if (m.includes('->')) return 'text-ok';
		if (m.includes('CHEVAUCHEMENT') || m.includes('chevauche')) return 'text-warn';
		return 'text-white/55';
	}
	const heure = (t: string) => t.match(/^\d{4}-\d\d-\d\d (\d\d:\d\d:\d\d)/)?.[1] ?? '';
	const texte = (t: string) => t.replace(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\s+/, '');

	const fichiersTraites = $derived(tri.lignes.filter((l) => texte(l.text).startsWith('•')).length);
</script>

<svelte:head><title>Inbox · ComicBase</title></svelte:head>

<svelte:window
	ondragover={(e) => {
		e.preventDefault();
		survol = true;
	}}
	ondragleave={(e) => {
		if (!e.relatedTarget) survol = false;
	}}
	ondrop={(e) => {
		e.preventDefault();
		survol = false;
		if (e.dataTransfer?.files.length) deposer(e.dataTransfer.files);
	}}
/>

{#if survol}
	<div class="pointer-events-none fixed inset-0 z-50 grid place-items-center bg-ink/85 backdrop-blur-md" transition:fade={{ duration: 120 }}>
		<div class="rounded-3xl border-2 border-dashed border-gold/70 px-16 py-14 text-center">
			<Upload size={40} class="mx-auto text-gold" />
			<p class="mt-4 font-display text-2xl font-bold">Lâche pour déposer dans l'inbox</p>
			<p class="mt-1 text-sm text-muted">CBZ, CBR, PDF, ZIP, RAR, 7Z</p>
		</div>
	</div>
{/if}

<div class="relative isolate overflow-hidden px-5 pt-28 pb-10 sm:px-10">
	<div class="pointer-events-none absolute -top-40 left-1/2 -z-10 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-gold/[0.07] blur-3xl"></div>

	<!-- en-tête + action principale -->
	<div class="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
		<div class="animate-fade-up">
			<p class="eyebrow">Inbox</p>
			<h1 class="mt-1 text-4xl font-extrabold sm:text-5xl">Analyser & ranger</h1>
			<p class="mt-3 max-w-xl text-sm leading-relaxed text-muted">
				Claude identifie chaque BD déposée, récupère ses infos, la convertit en CBZ et la range dans sa série.
				Les cas douteux sont mis de côté pour vérification.
			</p>
		</div>
		<div class="flex flex-wrap items-center gap-3 animate-fade-up" style="animation-delay: 60ms">
			{#if enCours}
				<div class="flex items-center gap-3 rounded-full border border-gold/30 bg-gold/10 py-2 pr-2 pl-5">
					<span class="relative flex size-2.5"><span class="absolute inline-flex size-full animate-ping rounded-full bg-gold opacity-75"></span><span class="relative inline-flex size-2.5 rounded-full bg-gold"></span></span>
					<span class="text-sm font-semibold text-gold">
						{etat?.external ? 'Tri lancé depuis le bureau…' : etat?.mode === 'simulation' ? 'Simulation en cours' : 'Analyse en cours'}
						{#if !etat?.external}<span class="ml-1 font-normal text-gold/70 tabular-nums">· {duree(etat?.started ?? null, null)}</span>{/if}
					</span>
					{#if !etat?.external}
						<button class="btn bg-white/10 !px-4 !py-2 text-fg hover:bg-bad/80" onclick={arreter}><Square size={14} fill="currentColor" /> Arrêter</button>
					{/if}
				</div>
			{:else}
				<button class="btn-ghost" onclick={() => lancer(true)} title="Identifie sans rien déplacer" disabled={!data.inbox.length}>
					<FlaskConical size={17} /> Simulation
				</button>
				<button class="btn-primary group !px-7 !py-3.5 !text-base" onclick={() => lancer(false)}>
					<Sparkles size={19} class="transition group-hover:rotate-12" /> Analyser l'inbox
				</button>
			{/if}
		</div>
	</div>
	{#if erreur}<p class="mt-4 text-sm text-bad" transition:slide>{erreur}</p>{/if}

	<div class="mt-10 grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
		<!-- colonne gauche : inbox + dépôt -->
		<div class="space-y-6">
			<button
				onclick={() => selecteur.click()}
				class="group flex w-full items-center gap-4 rounded-2xl border border-dashed border-white/15 bg-white/[0.02] p-5 text-left transition hover:border-gold/50 hover:bg-gold/[0.04]"
			>
				<span class="grid size-12 shrink-0 place-items-center rounded-xl bg-white/5 text-muted transition group-hover:bg-gold group-hover:text-ink"><Upload size={20} /></span>
				<span>
					<span class="block text-sm font-semibold">Déposer des BD</span>
					<span class="block text-xs text-muted">Glisse des fichiers n'importe où sur la page, ou clique ici</span>
				</span>
			</button>
			<input bind:this={selecteur} type="file" multiple accept={EXT.join(',')} class="hidden" onchange={(e) => deposer((e.target as HTMLInputElement).files ?? [])} />

			{#if envois.length}
				<ul class="space-y-2" transition:slide>
					{#each envois.slice(0, 8) as e, i (i + e.nom)}
						<li class="rounded-xl bg-panel px-4 py-3 text-xs">
							<div class="flex items-center justify-between gap-3">
								<span class="truncate font-medium">{e.nom}</span>
								<span class="shrink-0 {e.err ? 'text-bad' : e.ok ? 'text-ok' : 'text-muted'}">{e.err ?? (e.ok ? 'Déposé' : `${e.pc} %`)}</span>
							</div>
							{#if !e.err && !e.ok}<div class="mt-2 h-1 overflow-hidden rounded-full bg-white/10"><div class="h-full bg-gold transition-all" style:width="{e.pc}%"></div></div>{/if}
						</li>
					{/each}
				</ul>
			{/if}

			<div class="rounded-2xl border border-line bg-panel/60">
				<div class="flex items-center justify-between border-b border-line px-5 py-4">
					<h2 class="flex items-center gap-2 font-display font-bold"><InboxIcon size={17} class="text-gold" /> En attente</h2>
					<span class="text-xs text-muted">{data.inbox.length} élément{data.inbox.length > 1 ? 's' : ''}</span>
				</div>
				{#if data.inbox.length}
					<ul class="max-h-[420px] divide-y divide-line overflow-y-auto">
						{#each data.inbox as f (f.name)}
							<li class="flex items-center gap-3 px-5 py-3" transition:slide={{ duration: 200 }}>
								{#if f.dir}<Folder size={17} class="shrink-0 text-muted" />{:else}<FileArchive size={17} class="shrink-0 text-muted" />{/if}
								<span class="min-w-0 flex-1 truncate text-sm" title={f.name}>{f.name}</span>
								<span class="shrink-0 text-xs text-dim tabular-nums">{taille(f.size)}</span>
							</li>
						{/each}
					</ul>
				{:else}
					<div class="px-5 py-12 text-center">
						<CheckCircle2 size={28} class="mx-auto text-ok/70" />
						<p class="mt-3 text-sm font-semibold">Inbox vide</p>
						<p class="mt-1 text-xs text-muted">Tout est rangé. Dépose de nouvelles BD pour les analyser.</p>
					</div>
				{/if}
			</div>
		</div>

		<!-- colonne droite : journal en direct -->
		<div class="flex min-h-[420px] flex-col overflow-hidden rounded-2xl border border-line bg-[#07070a]">
			<div class="flex items-center justify-between border-b border-line px-5 py-4">
				<h2 class="flex items-center gap-2 font-display font-bold"><Terminal size={17} class="text-gold" /> Journal</h2>
				<div class="flex items-center gap-4 text-xs text-muted">
					{#if fichiersTraites}<span>{fichiersTraites} fichier{fichiersTraites > 1 ? 's' : ''} analysé{fichiersTraites > 1 ? 's' : ''}</span>{/if}
					{#if etat?.finished && !enCours}<span>{depuis(etat.finished)} · {duree(etat.started, etat.finished)}</span>{/if}
					<label class="flex cursor-pointer items-center gap-1.5"><input type="checkbox" bind:checked={suivre} class="accent-[var(--color-gold)]" /> Suivre</label>
				</div>
			</div>
			<div bind:this={console_} class="max-h-[560px] flex-1 overflow-y-auto px-5 py-4 font-mono text-[12.5px] leading-relaxed">
				{#if tri.lignes.length}
					{#each tri.lignes as l (l.n)}
						<div class="flex gap-3 {classeLigne(l.text)}" in:fade={{ duration: 200 }}>
							<span class="w-16 shrink-0 text-white/25 tabular-nums">{heure(l.text)}</span>
							<span class="min-w-0 break-words whitespace-pre-wrap">{texte(l.text)}</span>
						</div>
					{/each}
					{#if enCours}<div class="mt-2 ml-[76px] h-4 w-2 animate-pulse bg-gold/80"></div>{/if}
				{:else}
					<div class="grid h-full place-items-center text-center text-white/35">
						<div>
							<Sparkles size={26} class="mx-auto opacity-50" />
							<p class="mt-3 font-sans text-sm">Le suivi du tri s'affichera ici en direct.</p>
						</div>
					</div>
				{/if}
			</div>
			{#if etat?.summary && !enCours}
				<div class="border-t border-line bg-gold/[0.06] px-5 py-3 text-sm font-semibold text-gold" transition:slide>{etat.summary}</div>
			{/if}
		</div>
	</div>

	<!-- à vérifier -->
	{#if data.review.length || data.overlaps}
		<section class="mt-12">
			<h2 class="flex items-center gap-2.5 text-xl font-bold"><AlertTriangle size={20} class="text-warn" /> À vérifier <span class="text-sm font-medium text-dim">{data.review.length}</span></h2>
			<p class="mt-1 text-sm text-muted">Ces fichiers n'ont pas été rangés automatiquement. Renomme-les clairement dans <code class="text-fg/80">D:\COMICS\_A_VERIFIER</code> puis remets-les dans l'inbox, ou range-les à la main.</p>
			<div class="mt-5 grid gap-3 md:grid-cols-2">
				{#each data.review as r (r.folder + r.name)}
					<div class="rounded-2xl border border-line bg-panel/60 p-4" transition:slide>
						<div class="flex items-start gap-3">
							<FileText size={18} class="mt-0.5 shrink-0 text-warn" />
							<div class="min-w-0 flex-1">
								<p class="truncate text-sm font-semibold" title={r.name}>{r.name}</p>
								<p class="mt-1 text-xs leading-relaxed text-muted">{r.reason || 'Raison inconnue'}</p>
								<p class="mt-1 text-[11px] text-dim">{r.folder ? `${r.folder} · ` : ''}{taille(r.size)} · {depuis(r.mtime)}</p>
							</div>
						</div>
						<div class="mt-3 flex items-center gap-2">
							<button class="btn-ghost !px-3.5 !py-1.5 !text-xs" onclick={() => remettre(r.folder, r.name)}><RotateCcw size={13} /> Remettre dans l'inbox</button>
							{#if r.report}
								<button class="btn !px-3 !py-1.5 !text-xs text-muted hover:text-fg" onclick={() => (ouvert = ouvert === r.name ? null : r.name)}>
									Détails <ChevronDown size={13} class="transition {ouvert === r.name ? 'rotate-180' : ''}" />
								</button>
							{/if}
						</div>
						{#if ouvert === r.name}
							<pre class="mt-3 max-h-72 overflow-auto rounded-xl bg-black/40 p-3 font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-white/60" transition:slide>{r.report}</pre>
						{/if}
					</div>
				{/each}
			</div>
			{#if data.overlaps}
				<details class="mt-4 rounded-2xl border border-line bg-panel/60 p-4">
					<summary class="cursor-pointer text-sm font-semibold">Intégrales et tomes en double</summary>
					<pre class="mt-3 max-h-72 overflow-auto font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-white/60">{data.overlaps}</pre>
				</details>
			{/if}
		</section>
	{/if}
</div>
