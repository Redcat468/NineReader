// Vérifie que chaque texte passé à t() / tp() dans web/src a sa traduction dans src/lib/i18n/en.ts.
// Seuls les littéraux statiques sont vus (pas les variables ni les gabarits avec ${…}).
// Usage : node scripts/check-i18n.mjs   (code de sortie 1 s'il manque des clés)
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const racine = fileURLToPath(new URL('..', import.meta.url));
const src = join(racine, 'src');
const fichierEn = join(src, 'lib', 'i18n', 'en.ts');

// ---------------------------------------------------------------- dictionnaire anglais
function lireDictionnaire() {
	const texte = readFileSync(fichierEn, 'utf8');
	const debut = texte.indexOf('{', texte.indexOf('='));
	const fin = texte.lastIndexOf('}');
	return new Function(`return (${texte.slice(debut, fin + 1)});`)();
}

// ---------------------------------------------------------------- fichiers sources
function lister(dossier) {
	const out = [];
	for (const nom of readdirSync(dossier)) {
		const p = join(dossier, nom);
		if (statSync(p).isDirectory()) out.push(...lister(p));
		else if (/\.(svelte|ts|js)$/.test(nom) && p !== fichierEn) out.push(p);
	}
	return out;
}

/** Lit un littéral de chaîne à la position i ; renvoie { valeur, fin } ou null si ce n'en est pas un statique. */
function litteral(s, i) {
	while (/\s/.test(s[i])) i++;
	const q = s[i];
	if (q !== "'" && q !== '"' && q !== '`') return null;
	let v = '';
	for (let j = i + 1; j < s.length; j++) {
		const c = s[j];
		if (c === '\\') {
			const e = s[++j];
			v += e === 'n' ? '\n' : e === 't' ? '\t' : e;
		} else if (c === q) return { valeur: v, fin: j + 1 };
		else if (q === '`' && c === '$' && s[j + 1] === '{') return null;
		else v += c;
	}
	return null;
}

/** Avance jusqu'à la première virgule de premier niveau (premier argument de tp). */
function apresPremierArgument(s, i) {
	let prof = 0;
	for (; i < s.length; i++) {
		const c = s[i];
		if (c === "'" || c === '"' || c === '`') {
			const l = litteral(s, i);
			if (!l) return -1;
			i = l.fin - 1;
		} else if ('([{'.includes(c)) prof++;
		else if (')]}'.includes(c)) {
			if (prof === 0) return -1;
			prof--;
		} else if (c === ',' && prof === 0) return i + 1;
	}
	return -1;
}

/** Littéraux de repli dans le premier argument : t(r.data.error ?? 'Échec'), t(x || 'Échec'). */
function replis(s, i) {
	const out = [];
	let prof = 0;
	for (; i < s.length; i++) {
		const c = s[i];
		if (c === "'" || c === '"' || c === '`') {
			const l = litteral(s, i);
			if (!l) return out;
			const avant = s.slice(Math.max(0, i - 4), i).trim();
			if (prof === 0 && (avant.endsWith('??') || avant.endsWith('||'))) out.push(l.valeur);
			i = l.fin - 1;
		} else if ('([{'.includes(c)) prof++;
		else if (')]}'.includes(c)) {
			if (prof === 0) return out;
			prof--;
		} else if (c === ',' && prof === 0) return out;
	}
	return out;
}

function cles(s) {
	const out = [];
	for (const m of s.matchAll(/(?<![\w$.])(tp?)\(/g)) {
		const i = m.index + m[0].length;
		if (m[1] === 't') {
			const l = litteral(s, i);
			if (l) out.push(l.valeur);
			else out.push(...replis(s, i)); // t(x ?? 'texte par défaut')
		} else {
			const j = apresPremierArgument(s, i);
			if (j < 0) continue;
			const un = litteral(s, j);
			if (!un) continue;
			let k = un.fin;
			while (/\s/.test(s[k])) k++;
			if (s[k] !== ',') continue;
			const plusieurs = litteral(s, k + 1);
			out.push(un.valeur);
			if (plusieurs) out.push(plusieurs.valeur);
		}
	}
	return out;
}

const en = lireDictionnaire();
const manquantes = new Map();
let total = 0;
const vues = new Set();
for (const f of lister(src)) {
	for (const c of cles(readFileSync(f, 'utf8'))) {
		total++;
		vues.add(c);
		if (!(c in en)) {
			if (!manquantes.has(c)) manquantes.set(c, new Set());
			manquantes.get(c).add(relative(racine, f).replaceAll('\\', '/'));
		}
	}
}

if (manquantes.size) {
	console.log(`${manquantes.size} clé(s) sans traduction anglaise :`);
	for (const [c, fs] of manquantes) console.log(`  ${JSON.stringify(c)}  ← ${[...fs].join(', ')}`);
	process.exit(1);
}
console.log(`i18n : ${vues.size} clés utilisées (${total} appels), ${Object.keys(en).length} entrées dans en.ts, aucune manquante.`);
