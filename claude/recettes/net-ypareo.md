# Recette navigateur : Net-YParéo (CFA)

Net-YParéo est le portail de beaucoup de CFA. Il n'a ni API ouverte aux apprentis ni export : Claude lit donc les
pages dans le navigateur de l'étudiant, **déjà connecté** (Claude in Chrome). Remplace `<BASE>` par l'`url` du connecteur.
Lecture seule : menus, liens de téléchargement et adresse de planning uniquement.

1. Ouvre `<BASE>/index.php/apprenant/accueil` dans un nouvel onglet. Si la page demande un identifiant, arrête-toi et dis
   « reconnecte-toi sur Net-YParéo » : ne tape rien.
2. Emploi du temps : `<BASE>/index.php/apprenant/planning/courant/?semaineDebut=AAAASS` (année + n° de semaine ISO),
   pour la semaine en cours puis la suivante. Note les séances (début, fin, matière, salle).
3. Documents : `<BASE>/index.php/pedagogie/apprenant/bilan/consultation-libre-cdt/`, puis lance ce JavaScript :
   ```js
   const opts=[...document.querySelectorAll('select option')].map(o=>o.innerText.trim());
   const subj=[...document.querySelectorAll('main *')].filter(e=>e.children.length===0&&opts.includes(e.innerText.trim()));
   const M={janvier:'01','février':'02',mars:'03',avril:'04',mai:'05',juin:'06',juillet:'07','août':'08',septembre:'09',octobre:'10',novembre:'11','décembre':'12'};
   JSON.stringify([...document.querySelectorAll('a[href*="/document/telecharger/"]')].map((a,i)=>{let s=a,t='';while(s&&!/Séance du/.test(t)){s=s.parentElement;t=s?s.innerText:''}const m=t.match(/Séance du \S+ (\d{2}) (\S+) (\d{4}) de (\S+) à (\S+) par (?:M\.|Mme) (\S+)/);let mat='?';for(const e of subj){if(e.compareDocumentPosition(a)&4)mat=e.innerText.trim()}return {i,nom:a.innerText.trim(),matiere:mat,date:m?`${m[3]}-${M[m[2]]}-${m[1]}`:'?',prof:m?m[6]:'?'}}))
   ```
4. Ne télécharge que les documents dont le trio (nom, matière, date) n'est pas dans `<dossier>/_suivi/deja-telecharges.csv` :
   `document.querySelectorAll('a[href*="/document/telecharger/"]')[i].click()`, un par un, en attendant chaque fichier
   dans le dossier Téléchargements.
5. Écris `<dossier>/_suivi/manifestes/AAAA-Sxx.json` (format : voir `cartable/connecteurs/navigateur.py`) avec les
   documents téléchargés, les séances et les « Travail à faire » lus dans les séances. Ferme l'onglet.

Testé sur un CFA en décembre 2026. Si ton portail diffère, corrige la recette et propose-la (voir CONTRIBUTING).
