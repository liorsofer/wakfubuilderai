// Wakfu AI Builder front end. Plain JavaScript, no build step.
"use strict";

// The community copy on GitHub (used by WakForge) comes first: it's cropped and the right way up, while
// Ankama's own 115px pictures are small and some (rings, weapons) are upside down. Ankama is the backup;
// it refuses requests with another site's Referer, so images load with referrerpolicy="no-referrer".
const ICON_URLS = (gfx) => [
  `https://tmktahu.github.io/WakfuAssets/items/${gfx}.png`,
  `https://static.ankama.com/wakfu/portal/game/item/115/${gfx}.png`,
];
const ELEMENTS = ["fire", "water", "earth", "air"];
const SECONDARIES = ["melee", "distance", "rear", "berserk", "crit"];
const GOALS = [
  ["min_crit", "critMinGoal", 0, 100],
  ["max_crit", "critMaxGoal", 0, 100],
  ["min_res", "res", 0, 90],
  ["min_ap", "ap", 0, 20],
  ["min_mp", "mp", 0, 12],
  ["min_range", "range", 0, 10],
  ["min_wp", "wp", 0, 20],
  ["min_mastery", "masteryGoal", 0, 30000],
  ["min_lock", "lockGoal", 0, 5000],
  ["min_dodge", "dodgeGoal", 0, 5000],
  ["min_block", "block", 0, 100],
  ["min_initiative", "iniGoal", 0, 5000],
];

const T = {
  en: {
    character: "Character", class: "Class", level: "Level", elements: "Elements", secondary: "Secondary masteries", goals: "Goals",
    epicSub: "Epic sublimation", relicSub: "Relic sublimation", none: "None", excludeShop: "Leave out shop items", useSubs: "Normal sublimations (crit, AP/MP, block…)", allowLowDi: "Damage inflicted may drop (allows Swiftness)", askDi: "Do you care about damage inflicted? If not, Swiftness can be used: +1 MP for −20% damage inflicted.", diYes: "Yes, keep my damage", critMinGoal: "Crit min %", critMaxGoal: "Crit max %", popTitle: (c, lv) => `Common sublimations · ${c} ${lv}`, popMinimize: "Minimize", popShow: "Show", popIgnore: "Ignore", popIgnoreHint: "Hide these suggestions for this class and level", popToggle: "Suggest common sublimations (Wakfuli)", indirectDamage: "Indirect damage", unravelNote: (n) => `${n} turned into elemental by Unraveling`, rangeHint: "Empty: no goal (items with negative range allowed). 0: never below 0.", popKind: { normal: "Sublimations", epic: "Epic", relic: "Relic" }, popIntro: (c, lv, n) => `Common for ${c} at level ${lv} on Wakfuli (${n} public builds). Pick any you want in the build, or use them all:`, popIntroAll: (c, lv, n) => `Too few ${c} builds at level ${lv} on Wakfuli, so this is what all classes use there (${n} public builds). Pick any you want, or use them all:`, popAll: "Use them all", popRebuild: "Rebuild with my picks", popNote: "Suggestions only: nothing here is used unless you pick it. Picked sublimations show as Must use chips; a picked epic or relic fills the Epic / Relic fields.", popTooMany: (n) => `${n} scrolls picked: more than most builds can carry. Drop a few if no set is found.`, pinMust: "Must use", fxNotCounted: "you asked for it; its effect isn't counted in the stats", freeSpots: (s) => `Free for your own sublimation (e.g. a damage one): ${s}. The builder leaves a spot empty when a scroll would add too little.`, whiteSocket: "white socket", useWhite: "Use white sockets (up to 2) on items with a sublimation", askCarapace: "Berserk: do you need Blood Carapace to get below 50% HP? If yes, the build carries it at level 6 (2 × Blood Carapace III).", carapaceYes: "Yes, I need it", carapaceNo: "No, I get berserk another way", needCarapace: "Berserk needs Blood Carapace (level 6)", armorFromHp: (p) => `${p}% of current HP → Armor each turn`, fullHp: "Count sublimations that need HP above 90%", fullWp: "Count sublimations that need full WP", diNo: "No, MP matters more", secondaryShort: "secondary masteries", subCond: { hp_above_90: "(when HP is above 90%)", hp_below_50: "(when HP is below 50%)", full_wp: "(when starting the turn with full WP)", no_secondary: "(needs every secondary mastery at 0 or below)", light_weapons: "(no off-hand, no two-handed weapon)" }, extras: "Extras", pinsTitle: "Your choices (re-run to apply)", pinLocked: "Always", pinBanned: "Never", pinRemove: "Remove", pointsTipEmpty: "Find a build to see where these points go", change: "Change", close: "Close", usePet: "Pet (level 50) or Lucky Charm", valuesNeeded: "values not filled in yet", statShort: { mastery_all: "mastery", res_all: "res", hp: "HP" },
    findGear: "Find the best gear", promptLabel: "Describe the build you want", buildIt: "Build it", stats: "Stats",
    items: "Items", sublimations: "Sublimations", spells: "Class spells", rules: "Rules", ruleBroken: "Breaks a game rule:", ruleOn: "Checked on every build", rulePlanned: "Not checked yet",
    promptPlaceholder: "e.g. level 200 Sram, 100 crit, 75% resistance on every element, max melee mastery, epic Elementalism, relic Alternation 2",
    crit: "Crit %", res: "Res %", ap: "AP", mp: "MP", range: "Range", wp: "WP", masteryGoal: "Mastery", lockGoal: "Lock", dodgeGoal: "Dodge", iniGoal: "Initiative", elementsTitle: "Masteries and resistances", combatTitle: "Combat", secondaryTitle: "Secondary masteries", defenceTitle: "Defence", notPlayed: "not played", totalRes: "Total resistance", damageInflicted: "Damage inflicted", countedHint: "Highlighted: counted in this build. The rest is ignored.", anyElement: "Any element", resPerElement: "Res % per element (optional, overrides the one above):", chooseRes: "Resistance in", chooseMastery: "Mastery in", pickForMe: "How many (best ones picked for you):", iChoose: "Off", iChooseHint: "Off: you pick the elements above", damageMastery: (sec) => `Mastery (elemental${sec ? ` + ${sec}` : ""})`, closest: "No build reaches every goal. This is the closest one. Missed:", notUnderstood: "Not understood:", goalShort: { min_crit: "crit %", min_ap: "AP", min_mp: "MP", min_range: "range", min_wp: "WP", min_res: "res %", min_mastery: "mastery", min_lock: "lock", min_dodge: "dodge", min_block: "block %", min_initiative: "initiative" }, ofAsked: (got, asked) => `${got} of ${asked}`,
    melee: "Melee", distance: "Distance", rear: "Rear", berserk: "Berserk", critSec: "Critical", secondaryHint: "Count only these. The rest is ignored, so items with negative values there can still be picked.", askFocus: "Which secondary masteries should the build count? Anything you leave off is ignored, so items with minus Berserk (for example) can still be used. You can also type it, like \"focus on melee, rear, crit, ignore zerk\".", buildWith: "Build with these", elementalOnly: "elemental only",
    fire: "Fire", water: "Water", earth: "Earth", air: "Air",
    int: "Int", str: "Str", agi: "Agi", fort: "Fortune", major: "Major",
    reading: "Reading your request…", searching: "Searching every item combination…",
    found: (s, n, st) => `Best set found in ${s}s out of ${n} candidate items${st === "OPTIMAL" ? " (proven best)" : ""}.`,
    noSet: "No set meets every goal at this level.", timeOut: "The search ran out of time before finding a set. Try again, or loosen a goal.", tradeIntro: "Keeping your other goals, the most you can reach is:",
    use: (goal, v) => ({ min_crit: `Lower crit to ${v}%`, min_res: `Lower resistance to ${v}%`, min_ap: `Lower AP to ${v}`, min_mp: `Lower MP to ${v}` })[goal],
    emptyDoll: "Pick a class and goals, or describe your build above, then find the best gear.",
    hp: "HP", block: "Block %", critMastery: "Critical mastery", masteries: "Elemental mastery", resistances: "Resistances",
    secondaryM: "Secondary masteries", points: "Characteristic points", majors: "Major points", notCounted: "Not counted yet: most epic and relic sublimation effects (Unraveling is counted), and effects that depend on play (per WP spent, per spell...). Normal sublimations are counted.", runes: "Runes", condition: "Condition", doubled: "doubled", doubledNote: (a, b) => `doubled on this slot: ${a} → ${b} each`, runeLvl: "rune lvl",
    search: "Search", allSlots: "All slots", allRarities: "All rarities", sort: "Sort", showMore: "Show more", lock: "Keep in build",
    unlock: "Stop keeping", ban: "Never use", unban: "Allow again", close: "Close", lvl: "lvl", noItems: "No items match these filters.",
    epic: "Epic", relic: "Relic", normal: "Normal", noEffect: "No effect text yet.", unofficial: "unofficial translation",
    startOfCombat: "Start of combat", resource: "Resource", passives: "Passives", spellsTitle: "Spells", stub: "No data on the wiki yet.",
    aiOn: "AI reading on", aiFailed: "The AI didn\u2019t answer, so only the built-in rules read this (hover for the error)", aiOff: "Rule-based reading", majorNames: { major_ap: "+1 AP", major_mp: "+1 MP & 20 mastery", major_range: "+1 range & 40 mastery", major_wp: "+2 WP", major_damage: "+10% damage", major_res: "+50 resistance", major_indirect: "+10% indirect & 40 mastery" },
    pointNames: { int_res: "Int: resistance", int_hp: "Int: % HP", str_em: "Str: elemental mastery", str_melee: "Str: melee", str_distance: "Str: distance", str_hp: "Str: HP", fort_crit: "Fortune: crit", fort_block: "Fortune: block", fort_crit_mastery: "Fortune: crit mastery", fort_rear: "Fortune: rear", fort_berserk: "Fortune: berserk" },
    slotNames: { HEAD: "Helmet", NECK: "Amulet", CHEST: "Breastplate", BACK: "Cloak", SHOULDERS: "Epaulettes", BELT: "Belt", LEGS: "Boots", LEFT_HAND: "Ring", RIGHT_HAND: "Ring", FIRST_WEAPON: "Weapon", SECOND_WEAPON: "Off-hand", ACCESSORY: "Emblem", PET: "Pet / Lucky Charm" },
    rarities: { common: "Common", unusual: "Unusual", rare: "Rare", mythical: "Mythical", legendary: "Legendary", relic: "Relic", souvenir: "Souvenir", epic: "Epic" },
    sorts: { level: "Level", mastery: "Mastery", crit: "Crit", res_all: "Resistance", ap: "AP", mp: "MP", name: "Name" },
    statNames: { hp: "HP", ap: "AP", mp: "MP", wp: "WP", range: "Range", crit: "% Crit", block: "% Block", mastery_all: "Elemental mastery", res_all: "Elemental resistance", melee: "Melee mastery", distance: "Distance mastery", rear: "Rear mastery", berserk: "Berserk mastery", crit_mastery: "Critical mastery", heal_mastery: "Healing mastery", lock: "Lock", dodge: "Dodge", initiative: "Initiative", fow: "Force of will", crit_res: "Critical resistance", rear_res: "Rear resistance", armor_given: "% Armor given", armor_received: "% Armor received", mastery_fire: "Fire mastery", mastery_water: "Water mastery", mastery_earth: "Earth mastery", mastery_air: "Air mastery", res_fire: "Fire resistance", res_water: "Water resistance", res_earth: "Earth resistance", res_air: "Air resistance", wisdom: "Wisdom", prospecting: "Prospecting" },
    randomMastery: (v, n) => `${v} mastery in ${n} element${n > 1 ? "s" : ""}`, randomRes: (v, n) => `${v} resistance in ${n} element${n > 1 ? "s" : ""}`,
  },
  fr: {
    character: "Personnage", class: "Classe", level: "Niveau", elements: "Éléments", secondary: "Maîtrises secondaires", goals: "Objectifs",
    epicSub: "Sublimation épique", relicSub: "Sublimation relique", none: "Aucune", excludeShop: "Exclure les objets de la boutique", useSubs: "Sublimations normales (crit, PA/PM, parade…)", allowLowDi: "Les dommages infligés peuvent baisser (autorise Rapidité)", askDi: "Les dommages infligés comptent-ils pour vous ? Sinon, Rapidité peut être utilisée : +1 PM pour −20 % de dommages infligés.", diYes: "Oui, garder mes dommages", critMinGoal: "Crit min %", critMaxGoal: "Crit max %", popTitle: (c, lv) => `Sublimations courantes · ${c} ${lv}`, popMinimize: "Réduire", popShow: "Afficher", popIgnore: "Ignorer", popIgnoreHint: "Masquer ces suggestions pour cette classe et ce niveau", popToggle: "Suggérer les sublimations courantes (Wakfuli)", indirectDamage: "Dommages indirects", unravelNote: (n) => `${n} converties en élémentaire par Dénouement`, rangeHint: "Vide : pas d'objectif (objets à portée négative permis). 0 : jamais en dessous de 0.", popKind: { normal: "Sublimations", epic: "Épique", relic: "Relique" }, popIntro: (c, lv, n) => `Courant pour ${c} au niveau ${lv} sur Wakfuli (${n} builds publics). Choisissez celles à mettre dans le build, ou prenez-les toutes :`, popIntroAll: (c, lv, n) => `Trop peu de builds ${c} au niveau ${lv} sur Wakfuli : voici ce qu'utilisent toutes les classes (${n} builds publics). Choisissez, ou prenez-les toutes :`, popAll: "Toutes les utiliser", popRebuild: "Relancer avec mes choix", popNote: "Simples suggestions : rien n'est utilisé sans votre choix. Les sublimations choisies apparaissent dans les puces « À utiliser » ; l'épique ou la relique choisie remplit les champs Épique / Relique.", popTooMany: (n) => `${n} parchemins choisis : plus que la plupart des builds ne peuvent porter. Retirez-en si aucun ensemble n'est trouvé.`, pinMust: "À utiliser", fxNotCounted: "demandée ; son effet n'est pas compté dans les stats", freeSpots: (s) => `Libre pour votre propre sublimation (ex. une de dommages) : ${s}. Le builder laisse une place vide quand un parchemin apporterait trop peu.`, whiteSocket: "châsse blanche", useWhite: "Utiliser des châsses blanches (jusqu'à 2) sur les objets sublimés", askCarapace: "Berserk : avez-vous besoin de Carapace sanguine pour passer sous 50 % PV ? Si oui, le build la porte au niveau 6 (2 × Carapace sanguine III).", carapaceYes: "Oui, j'en ai besoin", carapaceNo: "Non, je passe berserk autrement", needCarapace: "Le berserk a besoin de Carapace sanguine (niveau 6)", armorFromHp: (p) => `${p} % des PV actuels → Armure chaque tour`, fullHp: "Compter les sublimations à plus de 90 % PV", fullWp: "Compter les sublimations à PW pleins", diNo: "Non, les PM comptent plus", secondaryShort: "maîtrises secondaires", subCond: { hp_above_90: "(PV au-dessus de 90 %)", hp_below_50: "(PV sous 50 %)", full_wp: "(début de tour avec tous ses PW)", no_secondary: "(toutes les maîtrises secondaires à 0 ou moins)", light_weapons: "(pas de seconde main ni d'arme à deux mains)" }, extras: "Extras", pinsTitle: "Vos choix (relancez pour appliquer)", pinLocked: "Toujours", pinBanned: "Jamais", pinRemove: "Retirer", pointsTipEmpty: "Lancez une recherche pour voir où vont ces points", change: "Changer", close: "Fermer", usePet: "Familier (niveau 50) ou Porte-bonheur", valuesNeeded: "valeurs pas encore saisies", statShort: { mastery_all: "maîtrise", res_all: "rés", hp: "PV" },
    findGear: "Trouver le meilleur équipement", promptLabel: "Décrivez le build que vous voulez", buildIt: "Construire", stats: "Caractéristiques",
    items: "Objets", sublimations: "Sublimations", spells: "Sorts de classe", rules: "Règles", ruleBroken: "Enfreint une règle du jeu :", ruleOn: "Vérifiée sur chaque build", rulePlanned: "Pas encore vérifiée",
    promptPlaceholder: "ex. Sram niveau 200, 100 crit, 75 % de résistance partout, maîtrise mêlée max, épique Élémentalisme, relique Alternance 2",
    crit: "Crit %", res: "Rés %", ap: "PA", mp: "PM", range: "Portée", wp: "PW", masteryGoal: "Maîtrise", lockGoal: "Tacle", dodgeGoal: "Esquive", iniGoal: "Initiative", elementsTitle: "Maîtrises et résistances", combatTitle: "Combat", secondaryTitle: "Maîtrises secondaires", defenceTitle: "Défense", notPlayed: "non joué", totalRes: "Résistance totale", damageInflicted: "Dommages infligés", countedHint: "En surbrillance : comptées dans ce build. Le reste est ignoré.", anyElement: "Tout élément", resPerElement: "Rés % par élément (facultatif, remplace celle du dessus) :", chooseRes: "Résistance en", chooseMastery: "Maîtrise en", pickForMe: "Combien (les meilleurs choisis pour vous) :", iChoose: "Non", iChooseHint: "Non : vous choisissez les éléments ci-dessus", damageMastery: (sec) => `Maîtrise (élémentaire${sec ? ` + ${sec}` : ""})`, closest: "Aucun build n'atteint tous les objectifs. Voici le plus proche. Manqué :", notUnderstood: "Non compris :", goalShort: { min_crit: "crit %", min_ap: "PA", min_mp: "PM", min_range: "portée", min_wp: "PW", min_res: "rés %", min_mastery: "maîtrise", min_lock: "tacle", min_dodge: "esquive", min_block: "parade %", min_initiative: "initiative" }, ofAsked: (got, asked) => `${got} sur ${asked}`,
    melee: "Mêlée", distance: "Distance", rear: "Dos", berserk: "Berserk", critSec: "Critique", secondaryHint: "Seules celles-ci comptent. Le reste est ignoré : des objets avec des valeurs négatives dessus restent possibles.", askFocus: "Quelles maîtrises secondaires le build doit-il compter ? Ce que vous ne cochez pas est ignoré : des objets avec du Berserk négatif (par exemple) restent possibles. Vous pouvez aussi l'écrire, comme « focus mêlée, dos, crit, ignore berserk ».", buildWith: "Construire avec celles-ci", elementalOnly: "élémentaire seule",
    fire: "Feu", water: "Eau", earth: "Terre", air: "Air",
    int: "Int", str: "Force", agi: "Agi", fort: "Chance", major: "Majeur",
    reading: "Lecture de votre demande…", searching: "Recherche parmi toutes les combinaisons…",
    found: (s, n, st) => `Meilleur ensemble trouvé en ${s} s parmi ${n} objets${st === "OPTIMAL" ? " (optimum prouvé)" : ""}.`,
    noSet: "Aucun ensemble ne remplit tous les objectifs à ce niveau.", timeOut: "La recherche a manqué de temps avant de trouver un ensemble. Réessayez ou assouplissez un objectif.", tradeIntro: "En gardant vos autres objectifs, le maximum atteignable est :",
    use: (goal, v) => ({ min_crit: `Baisser le crit à ${v} %`, min_res: `Baisser la résistance à ${v} %`, min_ap: `Baisser les PA à ${v}`, min_mp: `Baisser les PM à ${v}` })[goal],
    emptyDoll: "Choisissez une classe et des objectifs, ou décrivez votre build ci-dessus, puis lancez la recherche.",
    hp: "PV", block: "Parade %", critMastery: "Maîtrise critique", masteries: "Maîtrise élémentaire", resistances: "Résistances",
    secondaryM: "Maîtrises secondaires", points: "Points de caractéristique", majors: "Points majeurs", notCounted: "Pas encore pris en compte : la plupart des sublimations épiques et reliques (Dénouement est compté) et les effets qui dépendent du jeu (par PW dépensé, par sort...). Les sublimations normales sont comptées.", runes: "Runes", condition: "Condition", doubled: "doublé", doubledNote: (a, b) => `doublé sur cet emplacement : ${a} → ${b} chacune`, runeLvl: "rune niv.",
    search: "Rechercher", allSlots: "Tous les emplacements", allRarities: "Toutes les raretés", sort: "Trier", showMore: "Afficher plus", lock: "Garder dans le build",
    unlock: "Ne plus garder", ban: "Ne jamais utiliser", unban: "Autoriser", close: "Fermer", lvl: "niv.", noItems: "Aucun objet ne correspond.",
    epic: "Épique", relic: "Relique", normal: "Normale", noEffect: "Pas encore de texte d'effet.", unofficial: "traduction non officielle",
    startOfCombat: "Début de combat", resource: "Ressource", passives: "Passifs", spellsTitle: "Sorts", stub: "Pas encore de données sur le wiki.",
    aiOn: "Lecture par IA", aiFailed: "L\u2019IA n\u2019a pas répondu : seules les règles intégrées ont lu ceci (survolez pour l\u2019erreur)", aiOff: "Lecture par règles", majorNames: { major_ap: "+1 PA", major_mp: "+1 PM et 20 maîtrise", major_range: "+1 portée et 40 maîtrise", major_wp: "+2 PW", major_damage: "+10 % dommages", major_res: "+50 résistance", major_indirect: "+10 % indirects et 40 maîtrise" },
    pointNames: { int_res: "Int : résistance", int_hp: "Int : % PV", str_em: "Force : maîtrise élém.", str_melee: "Force : mêlée", str_distance: "Force : distance", str_hp: "Force : PV", fort_crit: "Chance : crit", fort_block: "Chance : parade", fort_crit_mastery: "Chance : maîtrise crit.", fort_rear: "Chance : dos", fort_berserk: "Chance : berserk" },
    slotNames: { HEAD: "Coiffe", NECK: "Amulette", CHEST: "Plastron", BACK: "Cape", SHOULDERS: "Épaulettes", BELT: "Ceinture", LEGS: "Bottes", LEFT_HAND: "Anneau", RIGHT_HAND: "Anneau", FIRST_WEAPON: "Arme", SECOND_WEAPON: "Seconde main", ACCESSORY: "Emblème", PET: "Familier / Porte-bonheur" },
    rarities: { common: "Commun", unusual: "Inhabituel", rare: "Rare", mythical: "Mythique", legendary: "Légendaire", relic: "Relique", souvenir: "Souvenir", epic: "Épique" },
    sorts: { level: "Niveau", mastery: "Maîtrise", crit: "Crit", res_all: "Résistance", ap: "PA", mp: "PM", name: "Nom" },
    statNames: { hp: "PV", ap: "PA", mp: "PM", wp: "PW", range: "Portée", crit: "% Coup critique", block: "% Parade", mastery_all: "Maîtrise élémentaire", res_all: "Résistance élémentaire", melee: "Maîtrise mêlée", distance: "Maîtrise distance", rear: "Maîtrise dos", berserk: "Maîtrise berserk", crit_mastery: "Maîtrise critique", heal_mastery: "Maîtrise soin", lock: "Tacle", dodge: "Esquive", initiative: "Initiative", fow: "Volonté", crit_res: "Résistance critique", rear_res: "Résistance dos", armor_given: "% Armure donnée", armor_received: "% Armure reçue", mastery_fire: "Maîtrise feu", mastery_water: "Maîtrise eau", mastery_earth: "Maîtrise terre", mastery_air: "Maîtrise air", res_fire: "Résistance feu", res_water: "Résistance eau", res_earth: "Résistance terre", res_air: "Résistance air", wisdom: "Sagesse", prospecting: "Prospection" },
    randomMastery: (v, n) => `${v} maîtrise sur ${n} élément${n > 1 ? "s" : ""}`, randomRes: (v, n) => `${v} résistance sur ${n} élément${n > 1 ? "s" : ""}`,
  },
  es: {
    character: "Personaje", class: "Clase", level: "Nivel", elements: "Elementos", secondary: "Dominios secundarios", goals: "Objetivos",
    epicSub: "Sublimación épica", relicSub: "Sublimación reliquia", none: "Ninguna", excludeShop: "Excluir objetos de la tienda", useSubs: "Sublimaciones normales (crít., PA/PM, anticipación…)", allowLowDi: "Los daños infligidos pueden bajar (permite Rapidez)", askDi: "¿Te importan los daños infligidos? Si no, se puede usar Rapidez: +1 PM a cambio de −20 % de daños infligidos.", diYes: "Sí, mantener mis daños", critMinGoal: "Crít. mín %", critMaxGoal: "Crít. máx %", popTitle: (c, lv) => `Sublimaciones comunes · ${c} ${lv}`, popMinimize: "Minimizar", popShow: "Mostrar", popIgnore: "Ignorar", popIgnoreHint: "Ocultar estas sugerencias para esta clase y nivel", popToggle: "Sugerir sublimaciones comunes (Wakfuli)", indirectDamage: "Daños indirectos", unravelNote: (n) => `${n} convertidos en elemental por Desenlace`, rangeHint: "Vacío: sin objetivo (se permiten objetos con alcance negativo). 0: nunca por debajo de 0.", popKind: { normal: "Sublimaciones", epic: "Épica", relic: "Reliquia" }, popIntro: (c, lv, n) => `Común para ${c} a nivel ${lv} en Wakfuli (${n} builds públicas). Elige las que quieras en la build, o úsalas todas:`, popIntroAll: (c, lv, n) => `Muy pocas builds de ${c} a nivel ${lv} en Wakfuli: esto es lo que usan todas las clases (${n} builds públicas). Elige, o úsalas todas:`, popAll: "Usarlas todas", popRebuild: "Rehacer con mi selección", popNote: "Solo sugerencias: nada se usa si no lo eliges. Las sublimaciones elegidas aparecen en las fichas «Usar»; la épica o reliquia elegida rellena los campos Épica / Reliquia.", popTooMany: (n) => `${n} pergaminos elegidos: más de lo que la mayoría de builds puede llevar. Quita algunos si no se encuentra ningún conjunto.`, pinMust: "Usar", fxNotCounted: "la pediste; su efecto no se cuenta en las stats", freeSpots: (s) => `Libre para tu propia sublimación (p. ej. una de daños): ${s}. El builder deja un hueco vacío cuando un pergamino aportaría muy poco.`, whiteSocket: "engarce blanco", useWhite: "Usar engarces blancos (hasta 2) en objetos con sublimación", askCarapace: "Berserker: ¿necesitas Carapazón sangriento para bajar del 50 % de PdV? Si es así, la build lo lleva a nivel 6 (2 × Carapazón sangriento III).", carapaceYes: "Sí, lo necesito", carapaceNo: "No, llego a berserker de otra forma", needCarapace: "El berserker necesita Carapazón sangriento (nivel 6)", armorFromHp: (p) => `${p} % de los PdV actuales → Armadura cada turno`, fullHp: "Contar sublimaciones con PdV por encima del 90 %", fullWp: "Contar sublimaciones con PW completos", diNo: "No, los PM importan más", secondaryShort: "dominios secundarios", subCond: { hp_above_90: "(PdV por encima del 90 %)", hp_below_50: "(PdV por debajo del 50 %)", full_wp: "(empezar el turno con todos los PW)", no_secondary: "(todos los dominios secundarios a 0 o menos)", light_weapons: "(sin segunda mano ni arma a dos manos)" }, extras: "Extras", pinsTitle: "Tus elecciones (vuelve a buscar para aplicar)", pinLocked: "Siempre", pinBanned: "Nunca", pinRemove: "Quitar", pointsTipEmpty: "Busca una build para ver dónde van estos puntos", change: "Cambiar", close: "Cerrar", usePet: "Mascota (nivel 50) o amuleto de la suerte", valuesNeeded: "valores aún sin rellenar", statShort: { mastery_all: "dominio", res_all: "res", hp: "PdV" },
    findGear: "Buscar el mejor equipo", promptLabel: "Describe el build que quieres", buildIt: "Construir", stats: "Características",
    items: "Objetos", sublimations: "Sublimaciones", spells: "Hechizos de clase", rules: "Reglas", ruleBroken: "Rompe una regla del juego:", ruleOn: "Se comprueba en cada build", rulePlanned: "Aún no se comprueba",
    promptPlaceholder: "p. ej. Sram nivel 200, 100 crit, 75 % de resistencia en todo, dominio de melé máximo, épica Elementalismo, reliquia Alternancia 2",
    crit: "Crit %", res: "Res %", ap: "PA", mp: "PM", range: "Alcance", wp: "PW", masteryGoal: "Dominio", lockGoal: "Placaje", dodgeGoal: "Esquiva", iniGoal: "Iniciativa", elementsTitle: "Dominios y resistencias", combatTitle: "Combate", secondaryTitle: "Dominios secundarios", defenceTitle: "Defensa", notPlayed: "no jugado", totalRes: "Resistencia total", damageInflicted: "Daños infligidos", countedHint: "Resaltados: cuentan en esta build. El resto se ignora.", anyElement: "Cualquier elemento", resPerElement: "Res % por elemento (opcional, reemplaza la de arriba):", chooseRes: "Resistencia en", chooseMastery: "Dominio en", pickForMe: "Cuántos (elegimos los mejores):", iChoose: "No", iChooseHint: "No: eliges tú los elementos de arriba", damageMastery: (sec) => `Dominio (elemental${sec ? ` + ${sec}` : ""})`, closest: "Ninguna build alcanza todos los objetivos. Esta es la más cercana. Faltó:", notUnderstood: "No entendido:", goalShort: { min_crit: "crit %", min_ap: "PA", min_mp: "PM", min_range: "alcance", min_wp: "PW", min_res: "res %", min_mastery: "dominio", min_lock: "placaje", min_dodge: "esquiva", min_block: "anticipación %", min_initiative: "iniciativa" }, ofAsked: (got, asked) => `${got} de ${asked}`,
    melee: "Melé", distance: "Distancia", rear: "Espalda", berserk: "Berserker", critSec: "Crítico", secondaryHint: "Solo cuentan estos. El resto se ignora: los objetos con valores negativos ahí siguen siendo válidos.", askFocus: "¿Qué dominios secundarios debe contar la build? Lo que no marques se ignora: los objetos con Berserker negativo (por ejemplo) siguen siendo válidos. También puedes escribirlo, como «focus melé, espalda, crit, ignora berserker».", buildWith: "Construir con estos", elementalOnly: "solo elemental",
    fire: "Fuego", water: "Agua", earth: "Tierra", air: "Aire",
    int: "Int", str: "Fuerza", agi: "Agi", fort: "Suerte", major: "Mayor",
    reading: "Leyendo tu petición…", searching: "Buscando entre todas las combinaciones…",
    found: (s, n, st) => `Mejor conjunto encontrado en ${s} s entre ${n} objetos${st === "OPTIMAL" ? " (óptimo demostrado)" : ""}.`,
    noSet: "Ningún conjunto cumple todos los objetivos en este nivel.", timeOut: "La búsqueda se quedó sin tiempo antes de encontrar un conjunto. Inténtalo de nuevo o relaja un objetivo.", tradeIntro: "Manteniendo tus otros objetivos, lo máximo que puedes alcanzar es:",
    use: (goal, v) => ({ min_crit: `Bajar el crítico a ${v} %`, min_res: `Bajar la resistencia a ${v} %`, min_ap: `Bajar los PA a ${v}`, min_mp: `Bajar los PM a ${v}` })[goal],
    emptyDoll: "Elige una clase y objetivos, o describe tu build arriba, y busca el mejor equipo.",
    hp: "PdV", block: "Anticipación %", critMastery: "Dominio crítico", masteries: "Dominio elemental", resistances: "Resistencias",
    secondaryM: "Dominios secundarios", points: "Puntos de característica", majors: "Puntos mayores", notCounted: "Aún no se cuentan: la mayoría de sublimaciones épicas y reliquia (Desenlace sí se cuenta) y los efectos que dependen del juego (por PW gastado, por hechizo...). Las sublimaciones normales sí se cuentan.", runes: "Runas", condition: "Condición", doubled: "doble", doubledNote: (a, b) => `doble en esta ranura: ${a} → ${b} cada una`, runeLvl: "runa niv.",
    search: "Buscar", allSlots: "Todas las ranuras", allRarities: "Todas las rarezas", sort: "Ordenar", showMore: "Mostrar más", lock: "Mantener en el build",
    unlock: "Dejar de mantener", ban: "No usar nunca", unban: "Permitir", close: "Cerrar", lvl: "niv.", noItems: "Ningún objeto coincide.",
    epic: "Épica", relic: "Reliquia", normal: "Normal", noEffect: "Aún no hay texto de efecto.", unofficial: "traducción no oficial",
    startOfCombat: "Inicio del combate", resource: "Recurso", passives: "Pasivos", spellsTitle: "Hechizos", stub: "Aún no hay datos en la wiki.",
    aiOn: "Lectura con IA", aiFailed: "La IA no respondió: solo las reglas integradas leyeron esto (pasa el ratón para ver el error)", aiOff: "Lectura por reglas", majorNames: { major_ap: "+1 PA", major_mp: "+1 PM y 20 dominio", major_range: "+1 alcance y 40 dominio", major_wp: "+2 PW", major_damage: "+10 % daños", major_res: "+50 resistencia", major_indirect: "+10 % indirectos y 40 dominio" },
    pointNames: { int_res: "Int: resistencia", int_hp: "Int: % PdV", str_em: "Fuerza: dominio elem.", str_melee: "Fuerza: melé", str_distance: "Fuerza: distancia", str_hp: "Fuerza: PdV", fort_crit: "Suerte: crítico", fort_block: "Suerte: anticipación", fort_crit_mastery: "Suerte: dominio crítico", fort_rear: "Suerte: espalda", fort_berserk: "Suerte: berserker" },
    slotNames: { HEAD: "Casco", NECK: "Amuleto", CHEST: "Coraza", BACK: "Capa", SHOULDERS: "Hombreras", BELT: "Cinturón", LEGS: "Botas", LEFT_HAND: "Anillo", RIGHT_HAND: "Anillo", FIRST_WEAPON: "Arma", SECOND_WEAPON: "Segunda mano", ACCESSORY: "Emblema", PET: "Mascota / Amuleto de la suerte" },
    rarities: { common: "Común", unusual: "Inusual", rare: "Raro", mythical: "Mítico", legendary: "Legendario", relic: "Reliquia", souvenir: "Recuerdo", epic: "Épico" },
    sorts: { level: "Nivel", mastery: "Dominio", crit: "Crítico", res_all: "Resistencia", ap: "PA", mp: "PM", name: "Nombre" },
    statNames: { hp: "PdV", ap: "PA", mp: "PM", wp: "PW", range: "Alcance", crit: "% Golpe crítico", block: "% Anticipación", mastery_all: "Dominio elemental", res_all: "Resistencia elemental", melee: "Dominio de melé", distance: "Dominio distancia", rear: "Dominio espalda", berserk: "Dominio berserker", crit_mastery: "Dominio crítico", heal_mastery: "Dominio cura", lock: "Placaje", dodge: "Esquiva", initiative: "Iniciativa", fow: "Voluntad", crit_res: "Resistencia crítica", rear_res: "Resistencia espalda", armor_given: "% Armadura dada", armor_received: "% Armadura recibida", mastery_fire: "Dominio de fuego", mastery_water: "Dominio de agua", mastery_earth: "Dominio de tierra", mastery_air: "Dominio de aire", res_fire: "Resistencia al fuego", res_water: "Resistencia al agua", res_earth: "Resistencia a la tierra", res_air: "Resistencia al aire", wisdom: "Sabiduría", prospecting: "Prospección" },
    randomMastery: (v, n) => `${v} dominio en ${n} elemento${n > 1 ? "s" : ""}`, randomRes: (v, n) => `${v} resistencia en ${n} elemento${n > 1 ? "s" : ""}`,
  },
};

const state = {
  lang: localStorageGet("lang") || "en",
  meta: null,
  form: {
    char_class: "sram", level: 200, elements: ["fire", "water", "air"], secondary: ["melee"],
    min_crit: 0, max_crit: 100, min_res: 0, min_ap: 0, min_mp: 0, min_range: null, min_wp: 0, min_mastery: 0, min_res_el: {}, min_lock: 0, min_dodge: 0, min_block: 0, min_initiative: 0,
    bonuses: null, use_sublimations: true, full_hp: true, full_wp: true, care_di: null, blood_carapace: null, white_sockets: null, banned_subs: [], required_subs: {},
    epic_sublimation: null, relic_sublimation: null, locked: [], banned: [],
  },
  result: null,
  items: { slot: "", q: "", rarity: "", sort: "level", offset: 0, rows: [], total: 0 },
  subs: { type: "epic", q: "" },
  tab: "items",
};

function t(key) { return (T[state.lang] && T[state.lang][key]) ?? T.en[key] ?? key; }
function localStorageGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
function localStorageSet(k, v) { try { localStorage.setItem(k, v); } catch { /* storage unavailable */ } }
const $ = (sel) => document.querySelector(sel);
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "html") node.innerHTML = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) node.append(c.nodeType ? c : document.createTextNode(c));
  return node;
}
async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json();
}
function icon(gfx, label) {
  const urls = ICON_URLS(gfx);
  const img = el("img", { referrerpolicy: "no-referrer", alt: "", loading: "lazy", width: 60, height: 60, src: urls.shift() });
  const wrap = el("span", { class: "icon-wrap" }, img);
  if ((state.meta?.rotateIcons || []).includes(gfx)) wrap.classList.add("turned");  // source art is upside down
  img.addEventListener("error", () => {
    if (urls.length) {
      img.src = urls.shift();
      wrap.classList.add("ankama");  // Ankama's pictures leave a wide empty border: zoom in so all items look the same size
    } else wrap.replaceWith(el("span", { class: "icon-fallback" }, label || ""));
  });
  return wrap;
}

/* ---------- static text ---------- */
function applyI18n() {
  document.documentElement.lang = state.lang;
  document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = t(n.dataset.i18n); });
  document.querySelectorAll("[data-i18n-tip]").forEach((n) => { n.dataset.tip = t(n.dataset.i18nTip); n.setAttribute("aria-label", n.dataset.tip); });
  $("#promptInput").placeholder = t("promptPlaceholder");
  document.querySelectorAll(".lang-switch button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === state.lang)));
  const chip = $("#aiChip");
  const prov = { gemini: "Gemini", groq: "Groq", anthropic: "Claude" }[state.meta?.aiProvider] || "";
  chip.textContent = state.meta?.ai ? `${t("aiOn")}: ${prov}` : t("aiOff");
  chip.classList.toggle("on", !!state.meta?.ai);
}

/* ---------- character panel ---------- */
function renderClasses() {
  const grid = $("#classGrid");
  const c = state.meta.classes.find((x) => x.id === state.form.char_class);
  // closed: the chosen class and a "Change" button; open: every class, picking one closes the list
  const current = el("div", { class: "class-current" },
    el("span", { class: "class-tile", "aria-checked": "true" }, c?.name || ""),
    el("button", { type: "button", class: "ghost small", "aria-expanded": String(!!state.classOpen),
      onclick: () => { state.classOpen = !state.classOpen; renderClasses(); } }, state.classOpen ? t("close") : t("change")));
  const list = state.classOpen ? el("div", { class: "class-grid", role: "radiogroup" }, ...state.meta.classes.map((x) =>
    el("button", {
      class: "class-tile" + (x.stub ? " stub" : ""), role: "radio", "aria-checked": String(x.id === state.form.char_class),
      title: x.name, "aria-label": x.name, onclick: () => { state.classOpen = false; selectClass(x.id); },
    }, x.name))) : null;
  grid.replaceChildren(current, ...(list ? [list] : []));
  const note = $("#classNote");
  note.replaceChildren(el("strong", {}, c.name), c.startOfCombat.length ? ` ${t("startOfCombat")}: ${c.startOfCombat.join(", ")}` : (c.stub ? ` ${t("stub")}` : ""));
}
function selectClass(id) {
  state.form.char_class = id;
  const c = state.meta.classes.find((x) => x.id === id);
  if (c && c.elements.length) state.form.elements = c.elements.slice(0, 3);
  renderClasses(); renderElements();
  if (state.tab === "class") renderClassTab();
}
const pointsCache = {};
function pointsTip(cat) {
  // where the current build puts this category's points (hover / keyboard focus)
  const ch = state.result?.ok && state.result.request?.level === state.form.level ? state.result.characteristics : null;
  if (!ch) return t("pointsTipEmpty");
  const c = ch[cat];
  if (cat === "major") {
    const on = c.options.filter((o) => o.on).map((o) => `• ${gt("majors")[o.id] || o.id}`);
    return [...on, c.available - c.used > 0 ? gt("free")(c.available - c.used) : null].filter(Boolean).join("\n") || "–";
  }
  const lines = c.options.filter((o) => o.points).map((o) => `${o.points} ${gt("opts")[o.id] || o.id}  (+${o.total})`);
  if (c.available - c.used > 0) lines.push(gt("free")(c.available - c.used));
  return lines.join("\n") || "–";
}
async function renderPoints() {
  const lvl = state.form.level;
  const p = pointsCache[lvl] || (pointsCache[lvl] = await api(`/api/points?level=${lvl}`));
  $("#pointsRow").replaceChildren(
    ...[["intelligence", "int"], ["strength", "str"], ["agility", "agi"], ["fortune", "fort"], ["major", "major"]].map(([k, label]) => {
      const tip = pointsTip(k);
      return el("div", { class: "pt-tip", tabindex: "0", "data-tip": tip, "aria-label": `${t(label)} ${p[k]}: ${tip}` }, el("b", {}, p[k]), t(label));
    }));
}
function renderElements() {
  const auto = state.form.element_count ?? null;
  $("#elementCount").replaceChildren(el("span", { class: "field-hint inline" }, t("pickForMe")),
    ...[null, 0, 1, 2, 3, 4].map((n) => el("button", { type: "button", "aria-pressed": String(auto === n),
      onclick: () => { state.form.element_count = n; renderElements(); },
      title: n === null ? t("iChooseHint") : null }, n === null ? t("iChoose") : String(n))));
  $("#elementRow").classList.toggle("dimmed", auto !== null);
  $("#elementRow").replaceChildren(...ELEMENTS.map((e) =>
    el("button", {
      class: "element", "data-el": e, "aria-pressed": String(auto === null && state.form.elements.includes(e)),
      onclick: () => {
        if (auto !== null) { state.form.element_count = null; state.form.elements = [e]; renderElements(); return; }
        const on = state.form.elements.includes(e);
        state.form.elements = on ? state.form.elements.filter((x) => x !== e) : [...state.form.elements, e];
        if (!state.form.elements.length) state.form.elements = [e];
        renderElements();
      },
    }, t(e))));
}
const secLabel = (s) => (s === "crit" ? t("critSec") : t(s));
function focusToggles(selected, onChange) {
  return SECONDARIES.map((s) => el("button", { type: "button", "aria-pressed": String(selected.includes(s)), onclick: () => {
    const next = selected.includes(s) ? selected.filter((x) => x !== s) : [...selected, s];
    onChange(next);
  } }, secLabel(s)));
}
function asList(sec) { return Array.isArray(sec) ? sec : (sec && sec !== "none" ? [sec] : []); }
function renderSecondary() {
  state.form.secondary = asList(state.form.secondary);
  $("#secondaryRow").replaceChildren(...focusToggles(state.form.secondary, (next) => { state.form.secondary = next; renderSecondary(); }));
}
function renderGoals() {
  $("#goals").replaceChildren(...GOALS.map(([key, label, min, max]) => {
    // Range: empty = no goal (negative range allowed), 0 = never below 0
    const optional = key === "min_range";
    const shown = optional ? (state.form[key] ?? "") : key === "max_crit" ? (state.form[key] ?? 100) : (state.form[key] || 0);
    const input = el("input", { type: "number", min, max, value: shown, id: `goal-${key}`, "aria-label": t(label), placeholder: optional ? "–" : null, title: optional ? t("rangeHint") : null });
    input.addEventListener("change", () => {
      if (optional && input.value.trim() === "") { state.form[key] = null; return; }
      state.form[key] = Math.max(min, Math.min(max, Number(input.value) || 0)); input.value = state.form[key];
    });
    return el("label", { class: "goal", for: `goal-${key}` }, t(label), input);
  }), el("div", { class: "res-el" }, el("span", { class: "field-hint" }, t("resPerElement")),
    ...ELEMENTS.map((e) => {
      const cur = (state.form.min_res_el || {})[e];
      const input = el("input", { type: "number", min: 0, max: 90, value: cur ?? "", placeholder: "–", id: `res-${e}`, "aria-label": `${t(e)} ${t("res")}` });
      input.addEventListener("change", () => {
        const val = Math.max(0, Math.min(90, Number(input.value) || 0));
        state.form.min_res_el = { ...(state.form.min_res_el || {}) };
        if (val) state.form.min_res_el[e] = val; else delete state.form.min_res_el[e];
        input.value = val || "";
      });
      return el("label", { class: `res-el-input el-${e}`, for: `res-${e}` }, t(e), input);
    })));
}
async function renderSubSelects() {
  for (const kind of ["epic", "relic"]) {
    const subs = await api(`/api/sublimations?type=${kind}&lang=${state.lang}`);
    const sel = $(`#${kind}Select`);
    sel.replaceChildren(el("option", { value: "" }, t("none")), ...subs.map((s) => el("option", { value: s.id }, s.displayName)));
    sel.value = state.form[`${kind}_sublimation`] || "";
    sel.onchange = () => { state.form[`${kind}_sublimation`] = sel.value ? Number(sel.value) : null; };
  }
}
function syncForm() {
  $("#levelRange").value = state.form.level; $("#levelInput").value = state.form.level;
  renderClasses(); renderElements(); renderSecondary(); renderGoals(); renderPoints(); renderExtras(); renderPins();
  for (const kind of ["epic", "relic"]) $(`#${kind}Select`).value = state.form[`${kind}_sublimation`] || "";
}

/* ---------- solving ---------- */
async function runSolve() {
  const btn = $("#solveBtn"); const status = $("#status");
  btn.disabled = true; $("#promptBtn").disabled = true;
  status.className = "status"; status.textContent = t("searching");
  $("#tradeoffs").hidden = true;
  $("#question").hidden = true; state.pending = null;
  try {
    const result = await api("/api/solve", { ...state.form, lang: state.lang });
    state.result = result;
    if (result.ok && result.closest) {
      status.className = "status error";
      const goalName = (g) => (g.startsWith("min_res_") ? `${t(g.slice(8))} ${t("goalShort").min_res}` : t("goalShort")[g]);
      status.textContent = `${t("closest")} ${result.missed.map((m) => `${goalName(m.goal)} ${t("ofAsked")(m.got, m.asked)}`).join(", ")}.`;
      renderDoll(); renderStats(); renderGuide(); renderPoints(); renderPopular();
    } else if (result.ok) {
      status.textContent = t("found")(result.seconds, result.candidates, result.status);
      renderDoll(); renderStats(); renderGuide(); renderPoints(); renderPopular();
    } else {
      status.className = "status error";
      status.textContent = result.broken?.length ? `${t("ruleBroken")} ${result.broken.map((b) => b.detail).join("; ")}` : (result.status === "UNKNOWN" ? t("timeOut") : result.status === "BAD_REQUEST" ? result.message : t("noSet"));
      renderDoll(); renderStats(); renderGuide(); renderPoints();
      renderTradeoffs(result.tradeoffs || []);
      renderPopular();
    }
  } catch (err) {
    status.className = "status error"; status.textContent = String(err.message || err);
  } finally {
    btn.disabled = false; $("#promptBtn").disabled = false;
  }
}
// pets and Lucky Charms are always counted at their max level, so their level is not shown
const isPetItem = (it) => (it.slots || []).includes("PET");

/* ---------- common sublimations (Wakfuli public builds): suggestions only, the player picks ---------- */
async function loadPopular() {
  const key = `${state.form.char_class}:${state.form.level}`;
  if (state.popularKey !== key) {
    state.popularKey = key;
    state.popular = await api(`/api/popular?cls=${encodeURIComponent(state.form.char_class)}&level=${state.form.level}`).catch(() => null);
  }
  return state.popular;
}
const popularPicked = (kind, row) => kind === "normal"
  ? Boolean((state.form.required_subs || {})[row.name])
  : state.form[`${kind}_sublimation`] === row.id;
function togglePopular(kind, row, on) {
  if (kind === "normal") {
    const subs = { ...(state.form.required_subs || {}) };
    if (on) subs[row.name] = row.copies; else delete subs[row.name];
    state.form.required_subs = subs;
  } else {
    state.form[`${kind}_sublimation`] = on ? row.id : null;  // one epic and one relic at most
  }
}
function usePopularAll(pop) {
  for (const row of pop.normal) togglePopular("normal", row, true);
  for (const kind of ["epic", "relic"]) if (pop[kind][0]) togglePopular(kind, pop[kind][0], true);
}
async function renderPopular() {
  const box = $("#popular");
  if (!state.form.char_class || state.form.use_sublimations === false) { box.hidden = true; return; }
  const pop = await loadPopular();
  if (!pop?.available || !(pop.normal.length || pop.epic.length || pop.relic.length)) { box.hidden = true; return; }
  const className = state.meta.classes.find((c) => c.id === state.form.char_class)?.name || state.form.char_class;
  const chip = (kind, row) => {
    const on = popularPicked(kind, row);
    const label = `${row.name}${kind === "normal" && row.copies > 1 ? ` ×${row.copies}` : ""} · ${Math.round(row.pct)}%`;
    return el("button", { type: "button", class: `pop-chip${on ? " on" : ""}`, "aria-pressed": on ? "true" : "false",
      onclick: () => { togglePopular(kind, row, !on); renderPins(); renderPopular(); } }, label);
  };
  const group = (kind) => pop[kind].length
    ? el("div", { class: "pop-group" }, el("span", { class: "pop-kind" }, t("popKind")[kind]), ...pop[kind].map((r) => chip(kind, r)))
    : null;
  const copies = Object.values(state.form.required_subs || {}).reduce((a, b) => a + b, 0);
  // Ignore: hidden for this class and level (comes back for another class or level, or from Extras).
  // Minimize: one line with a Show button; remembered between searches and visits.
  const ignoreKey = `${state.form.char_class}:${pop.bracket}`;
  const ignored = (localStorageGet("popIgnored") || "").split(",").filter(Boolean);
  if (ignored.includes(ignoreKey) || localStorageGet("popOff") === "1") { box.hidden = true; return; }
  const minimized = localStorageGet("popMin") === "1";
  const title = t("popTitle")(className, pop.bracket);
  const head = el("div", { class: "pop-head" },
    el("b", {}, title),
    el("div", { class: "pop-head-actions" },
      el("button", { type: "button", class: "ghost small", "aria-expanded": minimized ? "false" : "true",
        onclick: () => { localStorageSet("popMin", minimized ? "0" : "1"); renderPopular(); } }, minimized ? t("popShow") : t("popMinimize")),
      el("button", { type: "button", class: "ghost small", title: t("popIgnoreHint"),
        onclick: () => { localStorageSet("popIgnored", [...ignored, ignoreKey].join(",")); renderPopular(); renderExtras(); } }, t("popIgnore"))));
  box.hidden = false;
  box.classList.toggle("min", minimized);
  if (minimized) { box.replaceChildren(head); return; }
  box.replaceChildren(...[
    head,
    el("p", {}, pop.scope === "class" ? t("popIntro")(className, pop.bracket, pop.builds) : t("popIntroAll")(className, pop.bracket, pop.builds)),
    group("normal"), group("epic"), group("relic"),
    copies > 10 ? el("p", { class: "field-hint" }, t("popTooMany")(copies)) : null,
    el("div", { class: "toggle-row" },
      el("button", { type: "button", class: "ghost small", onclick: () => { usePopularAll(pop); renderPins(); renderPopular(); } }, t("popAll")),
      el("button", { type: "button", class: "primary small", onclick: () => runSolve() }, t("popRebuild"))),
    el("p", { class: "field-hint" }, t("popNote")),
  ].filter(Boolean));
}

function renderTradeoffs(tips) {
  const box = $("#tradeoffs");
  if (!tips.length) { box.hidden = true; return; }
  box.hidden = false;
  box.replaceChildren(
    el("p", {}, t("tradeIntro")),
    el("div", { class: "actions" }, ...tips.map((tip) =>
      el("button", { class: "ghost", onclick: () => { state.form[tip.goal] = tip.best; renderGoals(); runSolve(); } },
        t("use")(tip.goal, tip.best)))));
}

const SLOT_ORDER = ["HEAD", "NECK", "CHEST", "LEFT_HAND", "LEGS", "ACCESSORY", "BACK", "SHOULDERS", "BELT", "RIGHT_HAND", "FIRST_WEAPON", "SECOND_WEAPON", "PET"];
function bonusLabel(b) {
  const stats = Object.entries(b.stats).filter(([k]) => !HIDDEN_STATS.has(k)).map(([k, v]) => `+${v} ${(t("statShort") || {})[k] || (t("statNames") || {})[k] || k}`).join(", ");
  return stats ? `${b.name} ${stats}` : `${b.name} (${t("valuesNeeded")})`;
}
function activeBonusIds() {
  return state.form.bonuses ?? (state.meta?.bonuses || []).filter((b) => b.default).map((b) => b.id);
}
function bonusBadges() {
  const on = state.result?.ok ? (state.result.bonusesOn || []) : activeBonusIds();
  const list = (state.meta?.bonuses || []).filter((b) => on.includes(b.id) && Object.keys(b.stats).length);
  // short chips; the full list of stats is in the tooltip and in the Extras section
  return list.length ? el("div", { class: "bonus-badges" }, ...list.map((b) =>
    el("span", { class: `badge badge-${b.id}`, title: bonusLabel(b), tabindex: "0" }, b.name))) : null;
}
function renderExtras() {
  const on = activeBonusIds();
  const box = $("#extras");
  // pets / Lucky Charms are always used (pets at level 50); the pick shows in the Pet slot
  const subsToggle = el("label", { class: "toggle" }, el("input", { type: "checkbox", checked: state.form.use_sublimations !== false ? "" : null,
    onchange: (e) => { state.form.use_sublimations = e.target.checked; } }), el("span", {}, t("useSubs")));
  const diToggle = el("label", { class: "toggle" }, el("input", { type: "checkbox", checked: state.form.care_di === false ? "" : null,
    onchange: (e) => { state.form.care_di = e.target.checked ? false : true; } }), el("span", {}, t("allowLowDi")));
  // sublimations that only work at full HP / full WP: the player says whether they play that way
  const condToggle = (key, label) => el("label", { class: "toggle" }, el("input", { type: "checkbox", checked: state.form[key] !== false ? "" : null,
    onchange: (e) => { state.form[key] = e.target.checked; } }), el("span", {}, t(label)));
  box.replaceChildren(el("span", { class: "field-label" }, t("extras")), subsToggle, diToggle,
    condToggle("full_hp", "fullHp"), condToggle("full_wp", "fullWp"),
    el("label", { class: "toggle" }, el("input", { type: "checkbox", checked: localStorageGet("popOff") !== "1" ? "" : null,
      onchange: (e) => { localStorageSet("popOff", e.target.checked ? "0" : "1"); if (e.target.checked) localStorageSet("popIgnored", ""); renderPopular(); } }),
      el("span", {}, t("popToggle"))),
    el("label", { class: "toggle" }, el("input", { type: "checkbox", checked: state.form.white_sockets !== 0 ? "" : null,
      onchange: (e) => { state.form.white_sockets = e.target.checked ? null : 0; } }), el("span", {}, t("useWhite"))),
    el("label", { class: "toggle" }, el("input", { type: "checkbox", checked: state.form.blood_carapace === true ? "" : null,
      onchange: (e) => { state.form.blood_carapace = e.target.checked; } }), el("span", {}, t("needCarapace"))),
    ...(state.meta?.bonuses || []).map((b) => {
      const empty = !Object.keys(b.stats).length;
      const input = el("input", { type: "checkbox", disabled: empty ? "" : null, checked: on.includes(b.id) && !empty ? "" : null,
        onchange: (e) => {
          const cur = new Set(activeBonusIds());
          if (e.target.checked) cur.add(b.id); else cur.delete(b.id);
          state.form.bonuses = [...cur]; renderDoll();
        } });
      return el("label", { class: `toggle${empty ? " disabled" : ""}` }, input, el("span", {}, bonusLabel(b)));
    }));
}

function renderDoll() {
  const doll = $("#doll");
  const bySlot = {};
  for (const it of state.result?.items || []) bySlot[it.slot] = it;
  const c = state.meta.classes.find((x) => x.id === state.form.char_class);
  const figure = el("div", { class: "figure" },
    el("div", {}, el("div", { class: "figure-name" }, c?.name || ""), el("div", { class: "figure-sub" }, `${t("level")} ${state.form.level}`),
      state.result?.ok && state.result.sublimations ? el("div", { class: "figure-sub" }, Object.values(state.result.sublimations).map((s) => s.name).join(" + ")) : null,
      bonusBadges()));
  const slots = SLOT_ORDER.map((slot) => {
    const it = bySlot[slot];
    const area = { style: `grid-area: ${slot}` };
    if (!it) {
      return el("div", { class: "slot empty", ...area }, el("span", { class: "icon-fallback" }), el("div", { class: "slot-text" }, el("div", { class: "slot-name" }, t("slotNames")[slot])));
    }
    return el("button", { class: `slot filled r-${it.rarity}`, ...area, onclick: () => openItem(it) },
      icon(it.gfx, t("slotNames")[slot]),
      el("div", { class: "slot-text" },
        el("div", { class: "slot-name" }, it.name),
        el("div", { class: "slot-meta" }, `${t("slotNames")[slot]}${slot === "PET" ? "" : `, ${t("lvl")} ${it.level}`}${state.form.locked.includes(it.id) ? " 🔒" : ""}`),
        it.runes?.length ? runePips(it.runes) : null,
        subNote(it),
        (it.choices || []).some((c) => c.kind === "res" || c.n < 4) ? choicesNote(it) : null));
  });
  if (!state.result) $("#status").textContent = t("emptyDoll");
  doll.replaceChildren(figure, ...slots);
}

function renderStats() {
  const body = $("#statsBody");
  const r = state.result;
  if (!r || !r.ok) { body.replaceChildren(el("p", { class: "empty-state" }, t("emptyDoll"))); return; }
  const s = r.stats;
  const sn = t("statNames");
  const fmt = (v, pct) => (v == null ? "0" : `${v}${pct ? "%" : ""}`);
  const cls = (v) => (v < 0 ? "neg" : v === 0 || v == null ? "zero" : "");

  // vitals
  const vitals = el("div", { class: "vitals" }, ...[["hp", s.hp], ["ap", s.ap], ["mp", s.mp], ["wp", s.wp], ["range", s.range]].map(([k, v]) =>
    el("div", { class: `vital v-${k}` }, el("b", {}, v), el("span", {}, t(k)))));

  // elements: mastery on top, resistance below, one column per element
  const played = s.elementsPlayed?.length ? s.elementsPlayed : Object.keys(s.mastery).filter((e) => e !== "any");
  const all = s.masteryAll || s.mastery;
  const goalRes = state.form.min_res;
  const elGrid = el("div", { class: "el-grid" }, ...ELEMENTS.map((e) => {
    const on = played.includes(e);
    const pct = s.resPercent[e];
    return el("div", { class: `el-cell${on ? "" : " off"}` },
      el("span", { class: `el-name el-${e}` }, t(e)),
      el("b", { class: "el-mastery" }, all[e] ?? 0),
      el("span", { class: `el-res${pct < goalRes ? " goal-mark" : ""}` }, `${pct}%`, el("small", {}, ` ${s.resFlat[e]}`)),
      on ? null : el("small", { class: "el-off" }, t("notPlayed")));
  }));
  const totalRes = ELEMENTS.reduce((a, e) => a + (s.resFlat[e] || 0), 0);
  const focus = asList(state.form.secondary);
  const summary = el("dl", { class: "summary" },
    el("dt", {}, t("damageMastery")(focus.map((x) => secLabel(x).toLowerCase()).join(" + "))), el("dd", {}, s.damageMastery ?? 0),
    el("dt", {}, t("totalRes")), el("dd", {}, totalRes));

  // two-column rows
  const rows = (pairs) => el("div", { class: "stat-rows" }, ...pairs.map(([label, v, pct, mark]) =>
    el("div", { class: `stat-row ${cls(v)}${mark ? " counted" : ""}` }, el("span", {}, label), el("b", {}, fmt(v, pct)))));
  const isFocus = (k) => focus.includes(k);
  const combat = rows([
    [t("damageInflicted"), s.damage_inflicted, true], [sn.crit.replace("% ", ""), s.crit, true],
    [sn.block.replace("% ", ""), s.block, true], [sn.initiative, s.initiative],
    [sn.dodge, s.dodge], [sn.lock, s.lock],
    [sn.fow, s.fow], [t("indirectDamage"), s.indirect_damage || 0, true],
  ]);
  const secondary = rows([
    [s.critMasteryConverted ? `${sn.crit_mastery} (${t("unravelNote")(s.critMasteryConverted)})` : sn.crit_mastery, s.crit_mastery, false, isFocus("crit")], [sn.melee, s.melee, false, isFocus("melee")],
    [sn.distance, s.distance, false, isFocus("distance")], [sn.rear, s.rear, false, isFocus("rear")],
    [sn.berserk, s.berserk, false, isFocus("berserk")], [sn.heal_mastery, s.heal_mastery],
  ]);
  const defence = rows([
    [sn.crit_res, s.crit_res], [sn.rear_res, s.rear_res],
    [sn.armor_given.replace("% ", ""), s.armor_given, true], [sn.armor_received.replace("% ", ""), s.armor_received, true],
  ]);
  body.replaceChildren(
    vitals,
    el("h3", {}, t("elementsTitle")), elGrid, summary,
    el("h3", {}, t("combatTitle")), combat,
    el("h3", {}, t("secondaryTitle")), secondary,
    el("p", { class: "field-hint" }, t("countedHint")),
    el("h3", {}, t("defenceTitle")), defence,
    el("p", { class: "note" }, t("notCounted")),
  );
}

/* ---------- item dialog ---------- */
// Not useful in combat, so never shown (they stay in the data)
const HIDDEN_STATS = new Set(["wisdom", "prospecting"]);

function statLines(it) {
  const names = t("statNames");
  const lines = Object.entries(it.stats).filter(([k, v]) => v && !HIDDEN_STATS.has(k)).map(([k, v]) => `${v > 0 ? "+" : ""}${v} ${names[k] || k}`);
  for (const m of it.randomMastery) lines.push(t("randomMastery")(m.value, m.elements));
  for (const r of it.randomRes) lines.push(t("randomRes")(r.value, r.elements));
  return lines;
}
function choiceText(c) {
  const els = c.elements.map((e) => t(e)).join(" + ");
  return `${c.kind === "res" ? t("chooseRes") : t("chooseMastery")} (${c.n}): ${els || "-"} +${c.value}`;
}
function choicesNote(it) {
  const list = (it.choices || []).filter((c) => c.elements.length);
  return list.length ? el("div", { class: "choice-note" }, ...list.map((c) => el("span", {}, choiceText(c)))) : null;
}
function subEffects(f) {
  const sn = t("statNames") || {};
  const name = { crit: "% crit", block: "% block", ap: t("ap"), mp: t("mp"), wp: t("wp"), range: t("range"), res_all: (t("statShort") || {}).res_all || "res",
    hp_percent: "% HP", mastery_all: (t("statShort") || {}).mastery_all || "mastery", mastery_secondary_all: t("secondaryShort"),
    di: `% ${t("damageInflicted")}`, lock: sn.lock || "lock", dodge: sn.dodge || "dodge", fow: sn.fow || "FoW" };
  const list = Object.entries(f.effects).filter(([, v]) => v).map(([k, v]) => `${v > 0 ? "+" : ""}${v} ${name[k] || k}`);
  if (!list.length && f.family === "Blood Carapace") list.push(t("armorFromHp")(f.level * 10));
  if (!list.length) list.push(t("fxNotCounted"));
  return list.join(", ");
}
function subNote(it) {
  const sb = it.sublimation;
  return sb ? el("div", { class: "sub-note" }, runePips(sb.pattern.map((c) => ({ color: c, count: 1, names: { en: sb.name } }))), ` ${sb.name}`) : null;
}
function condNote(it) {
  return it.conditions?.length ? el("p", { class: "cond-note" }, `${t("condition")}: ${it.conditions.join("; ")}`) : null;
}
function runePips(runes) {
  return el("span", { class: "sockets", "aria-hidden": "true" }, ...runes.flatMap((r) =>
    Array.from({ length: r.count }, () => el("span", { class: `socket ${r.color}`, title: r.names[state.lang] || r.names.en }))));
}
function openItem(it) {
  state.itemNames[it.id] = it.name;
  const dlg = $("#itemDialog");
  const locked = state.form.locked.includes(it.id); const banned = state.form.banned.includes(it.id);
  dlg.className = `item-dialog r-${it.rarity}`;
  dlg.replaceChildren(...[
    el("div", { class: "card-head" }, icon(it.gfx), el("div", {},
      el("div", { class: "card-title" }, it.name),
      el("div", { class: "card-meta" }, `${t("rarities")[it.rarity] || it.rarity}${isPetItem(it) ? "" : `, ${t("lvl")} ${it.level}`}${it.twoHanded ? ", 2H" : ""}`))),
    el("ul", {}, ...statLines(it).map((l) => el("li", {}, l))),
    condNote(it),
    choicesNote(it),
    subNote(it),
    it.runes?.length ? el("div", {}, el("h3", {}, t("runes")), el("ul", { class: "rune-list" }, ...it.runes.map((r) =>
      el("li", {}, runePips([r]), ` ${r.count} × +${r.value} ${r.names[state.lang] || r.names.en}${r.white ? ` (${t("whiteSocket")})` : ""}`)))) : null,
    el("div", { class: "actions" },
      el("button", { class: "ghost", onclick: () => { toggleList("locked", it.id); dlg.close(); runSolve(); } }, locked ? t("unlock") : t("lock")),
      el("button", { class: "ghost", onclick: () => { toggleList("banned", it.id); dlg.close(); runSolve(); } }, banned ? t("unban") : t("ban")),
      el("button", { class: "ghost", onclick: () => dlg.close() }, t("close")))].filter(Boolean));  // no "null" text for empty parts
  dlg.showModal();
}
state.itemNames = {};  // id -> name, for the locked / never-used list
function renderPins() {
  const box = $("#pins");
  const chips = [];
  for (const [list, cls, label] of [["locked", "pin-lock", t("pinLocked")], ["banned", "pin-ban", t("pinBanned")]]) {
    for (const id of state.form[list] || []) {
      const name = state.itemNames[id] || `#${id}`;
      chips.push(el("span", { class: `pin ${cls}` }, `${label}: ${name}`,
        el("button", { type: "button", class: "pin-x", "aria-label": `${t("pinRemove")} ${name}`,
          onclick: () => { state.form[list] = state.form[list].filter((x) => x !== id); renderPins(); } }, "×")));
    }
  }
  for (const [name, n] of Object.entries(state.form.required_subs || {})) {
    chips.push(el("span", { class: "pin pin-lock" }, `${t("pinMust")}: ${name}${n > 1 ? ` ×${n}` : ""}`,
      el("button", { type: "button", class: "pin-x", "aria-label": `${t("pinRemove")} ${name}`,
        onclick: () => { const c = { ...state.form.required_subs }; delete c[name]; state.form.required_subs = c; renderPins(); } }, "×")));
  }
  for (const name of state.form.banned_subs || []) {
    chips.push(el("span", { class: "pin pin-ban" }, `${t("pinBanned")}: ${name}`,
      el("button", { type: "button", class: "pin-x", "aria-label": `${t("pinRemove")} ${name}`,
        onclick: () => { state.form.banned_subs = state.form.banned_subs.filter((x) => x !== name); renderPins(); } }, "×")));
  }
  box.hidden = !chips.length;
  box.replaceChildren(...(chips.length ? [el("span", { class: "field-label" }, t("pinsTitle")), el("div", { class: "pin-row" }, ...chips)] : []));
}
function toggleList(name, id) {
  const list = state.form[name];
  state.form[name] = list.includes(id) ? list.filter((x) => x !== id) : [...list, id];
  const other = name === "locked" ? "banned" : "locked";
  state.form[other] = state.form[other].filter((x) => x !== id);
  renderPins();
}

/* ---------- build guide: what to do in game ---------- */
const GT = {
  en: {
    title: "How to set up this build", copy: "Copy as text", copied: "Copied",
    sheet: "Characteristics", runes: "Runes", subs: "Sublimations",
    cats: { intelligence: "Intelligence", strength: "Strength", agility: "Agility", fortune: "Fortune", major: "Major" },
    free: (n) => `${n} free: not needed for this build, put them where you like`,
    opts: { hp_percent: "% Health Points", elemental_resistance: "Elemental Resistance", barrier: "Barrier", heals_received_percent: "% Heals Received", armor_hp_percent: "% HP as Armor",
      elemental_mastery: "Elemental Mastery", melee_mastery: "Melee Mastery", distance_mastery: "Distance Mastery", hp: "Health Points",
      lock: "Lock", dodge: "Dodge", initiative: "Initiative", lock_and_dodge: "Lock and Dodge", force_of_will: "Force of Will",
      critical_hit_percent: "% Critical Hit", block_percent: "% Block", critical_mastery: "Critical Mastery", rear_mastery: "Rear Mastery",
      berserk_mastery: "Berserk Mastery", healing_mastery: "Healing Mastery", rear_resistance: "Rear Resistance", critical_resistance: "Critical Resistance" },
    majors: { ap: "+1 AP", mp_and_damage: "+1 MP, +20 Elemental Mastery", range_and_damage: "+1 Range, +40 Elemental Mastery", wp: "+2 WP",
      armor_given_percent: "+20% Armor given", damage_inflicted_percent: "+10% Damage inflicted", elemental_resistance: "+50 Elemental Resistance",
      heals_performed_percent: "+10% Heals performed", indirect_damage: "+10% Indirect damage, +40 Elemental Mastery" },
    runeTotal: "Total from runes", runeNote: "Planned with 4 sockets per item. The dot color is the socket color the rune needs. A white dot is a white socket: it takes any rune and counts as any color for the sublimation.",
    noRunes: "No runes in this build.", subOn: (kind, item) => `${kind} sublimation: put it on ${item}`, noSubs: "No epic or relic sublimation chosen.",
    epic: "Epic", relic: "Relic", lvl: "lvl", doubled: "doubled",
  },
  fr: {
    title: "Comment monter ce build", copy: "Copier en texte", copied: "Copié",
    sheet: "Caractéristiques", runes: "Runes", subs: "Sublimations",
    cats: { intelligence: "Intelligence", strength: "Force", agility: "Agilité", fortune: "Chance", major: "Majeur" },
    free: (n) => `${n} libres : inutiles pour ce build, à placer où vous voulez`,
    opts: { hp_percent: "% Points de Vie", elemental_resistance: "Résistance élémentaire", barrier: "Barrière", heals_received_percent: "% Soins reçus", armor_hp_percent: "% PV en Armure",
      elemental_mastery: "Maîtrise élémentaire", melee_mastery: "Maîtrise Mêlée", distance_mastery: "Maîtrise Distance", hp: "Points de Vie",
      lock: "Tacle", dodge: "Esquive", initiative: "Initiative", lock_and_dodge: "Tacle et Esquive", force_of_will: "Volonté",
      critical_hit_percent: "% Coup critique", block_percent: "% Parade", critical_mastery: "Maîtrise Critique", rear_mastery: "Maîtrise Dos",
      berserk_mastery: "Maîtrise Berserk", healing_mastery: "Maîtrise Soin", rear_resistance: "Résistance Dos", critical_resistance: "Résistance Critique" },
    majors: { ap: "+1 PA", mp_and_damage: "+1 PM, +20 Maîtrise élémentaire", range_and_damage: "+1 Portée, +40 Maîtrise élémentaire", wp: "+2 PW",
      armor_given_percent: "+20 % Armure donnée", damage_inflicted_percent: "+10 % Dommages infligés", elemental_resistance: "+50 Résistance élémentaire",
      heals_performed_percent: "+10 % Soins réalisés", indirect_damage: "+10 % Dommages indirects, +40 Maîtrise élémentaire" },
    runeTotal: "Total des runes", runeNote: "Prévu avec 4 châsses par objet. La couleur du point est celle de la châsse demandée. Un point blanc est une châsse blanche : elle accepte toute rune et compte comme n'importe quelle couleur pour la sublimation.",
    noRunes: "Aucune rune dans ce build.", subOn: (kind, item) => `Sublimation ${kind.toLowerCase()} : à poser sur ${item}`, noSubs: "Aucune sublimation épique ou relique choisie.",
    epic: "Épique", relic: "Relique", lvl: "niv.", doubled: "doublé",
  },
  es: {
    title: "Cómo montar esta build", copy: "Copiar como texto", copied: "Copiado",
    sheet: "Características", runes: "Runas", subs: "Sublimaciones",
    cats: { intelligence: "Inteligencia", strength: "Fuerza", agility: "Agilidad", fortune: "Suerte", major: "Mayor" },
    free: (n) => `${n} libres: no hacen falta para esta build, ponlos donde quieras`,
    opts: { hp_percent: "% Puntos de Vida", elemental_resistance: "Resistencia elemental", barrier: "Barrera", heals_received_percent: "% Curas recibidas", armor_hp_percent: "% PdV en armadura",
      elemental_mastery: "Dominio elemental", melee_mastery: "Dominio de melé", distance_mastery: "Dominio a distancia", hp: "Puntos de Vida",
      lock: "Placaje", dodge: "Esquiva", initiative: "Iniciativa", lock_and_dodge: "Placaje y Esquiva", force_of_will: "Voluntad",
      critical_hit_percent: "% Golpe crítico", block_percent: "% Anticipación", critical_mastery: "Dominio crítico", rear_mastery: "Dominio espalda",
      berserk_mastery: "Dominio berserker", healing_mastery: "Dominio cura", rear_resistance: "Resistencia espalda", critical_resistance: "Resistencia crítica" },
    majors: { ap: "+1 PA", mp_and_damage: "+1 PM, +20 Dominio elemental", range_and_damage: "+1 Alcance, +40 Dominio elemental", wp: "+2 PW",
      armor_given_percent: "+20 % Armadura dada", damage_inflicted_percent: "+10 % Daños infligidos", elemental_resistance: "+50 Resistencia elemental",
      heals_performed_percent: "+10 % Curas realizadas", indirect_damage: "+10 % Daños indirectos, +40 Dominio elemental" },
    runeTotal: "Total de runas", runeNote: "Planeado con 4 engarces por objeto. El color del punto es el del engarce que pide la runa. Un punto blanco es un engarce blanco: acepta cualquier runa y cuenta como cualquier color para la sublimación.",
    noRunes: "No hay runas en esta build.", subOn: (kind, item) => `Sublimación ${kind.toLowerCase()}: ponla en ${item}`, noSubs: "No se eligió sublimación épica ni reliquia.",
    epic: "Épica", relic: "Reliquia", lvl: "niv.", doubled: "doble",
  },
};
function gt(key) { return (GT[state.lang] || GT.en)[key] ?? GT.en[key]; }
const statLabel = (stat) => (t("statNames") || {})[stat] || stat;

function guideData() {
  const r = state.result;
  const ch = r.characteristics;
  const sheet = ["intelligence", "strength", "agility", "fortune"].map((cat) => ({
    cat, ...ch[cat], free: ch[cat].available - ch[cat].used,
  }));
  const items = SLOT_ORDER.map((slot) => r.items.find((i) => i.slot === slot)).filter((i) => i && (i.runes?.length || i.choices?.some((c) => c.elements.length)));
  const totals = {};
  for (const it of items) for (const ru of it.runes) totals[ru.stat] = (totals[ru.stat] || 0) + ru.count * ru.value;
  const subs = [];
  for (const kind of ["epic", "relic"]) {
    const s = r.sublimations?.[kind];
    const holder = r.items.find((i) => i[kind]);
    if (s) subs.push({ kind, name: s.name, item: holder?.name || "?" });
  }
  const normal = (r.normalSublimations || []).map((f) => ({
    ...f, items: r.items.filter((i) => i.sublimation?.family === f.family).map((i) => `${i.sublimation.name} → ${t("slotNames")[i.slot]}`),
  }));
  return { sheet, major: ch.major, items, totals, subs, normal };
}

function renderGuide() {
  const box = $("#guide");
  const r = state.result;
  if (!r || !r.ok || !r.characteristics) { box.hidden = true; return; }
  box.hidden = false;
  const g = guideData();
  const r0 = state.result;
  const runeName = (ru) => ru.names[state.lang] || ru.names.en;

  const sheet = el("div", { class: "sheet" },
    ...g.sheet.map((c) => el("div", { class: "sheet-col" },
      el("h4", {}, gt("cats")[c.cat], el("span", { class: "count" }, `${c.used} / ${c.available}`)),
      el("ul", {}, ...c.options.map((o) => el("li", { class: o.points ? "on" : "" },
        el("span", { class: "opt" }, gt("opts")[o.id] || o.id),
        el("span", { class: "pts" }, o.points ? `${o.points}${o.max ? `/${o.max}` : ""}` : "0"),
        el("span", { class: "gives" }, o.points ? `+${o.total}` : "")))),
      c.free > 0 ? el("p", { class: "free" }, gt("free")(c.free)) : null)),
    el("div", { class: "sheet-col" },
      el("h4", {}, gt("cats").major, el("span", { class: "count" }, `${g.major.used} / ${g.major.available}`)),
      el("ul", {}, ...g.major.options.map((o) => el("li", { class: o.on ? "on" : "" },
        el("span", { class: "check", "aria-hidden": "true" }, o.on ? "●" : "○"),
        el("span", { class: "opt" }, gt("majors")[o.id] || o.id)))),
      g.major.available - g.major.used > 0 ? el("p", { class: "free" }, gt("free")(g.major.available - g.major.used)) : null));

  const runes = g.items.length ? el("div", {},
    el("table", { class: "rune-table" },
      el("tbody", {}, ...g.items.map((it) => el("tr", {},
        el("th", { scope: "row" }, t("slotNames")[it.slot], el("small", {}, it.name)),
        el("td", {}, ...it.runes.map((ru) => el("div", { class: "rune-line" }, runePips([ru]),
          ` ${ru.count} × ${runeName(ru)} +${ru.value}${ru.white ? ` (${t("whiteSocket")})` : ""}`)),
          ...(it.choices || []).filter((c) => c.elements.length).map((c) => el("div", { class: "choice-line" }, choiceText(c)))))))),
    el("p", { class: "rune-total" }, el("strong", {}, `${gt("runeTotal")}: `),
      Object.entries(g.totals).map(([k, v]) => `+${v} ${statLabel(k)}`).join(", ")),
    el("p", { class: "note" }, gt("runeNote"))) : el("p", { class: "note" }, gt("noRunes"));

  const subs = el("div", {}, ...[
    g.subs.length ? el("ul", { class: "sub-list" }, ...g.subs.map((s) =>
      el("li", {}, el("strong", {}, s.name), ": ", gt("subOn")(gt(s.kind), s.item)))) : el("p", { class: "note" }, gt("noSubs")),
    g.normal.length ? el("ul", { class: "sub-list" }, ...g.normal.map((f) => el("li", {},
      el("strong", {}, `${f.family} ${gt("lvl")} ${f.level}`), ` (${subEffects(f)})`,
      f.condition ? el("span", { class: "note" }, ` ${t("subCond")[f.condition] || ""}`) : null,
      el("div", { class: "note" }, f.items.join(", "))))) : null,
    (r0.freeSubSpots || []).length ? el("p", { class: "note" }, t("freeSpots")((r0.freeSubSpots || []).map((sl) => t("slotNames")[sl] || sl).join(", "))) : null,
  ].filter(Boolean));

  const copyBtn = el("button", { class: "ghost", type: "button", onclick: async () => {
    try { await navigator.clipboard.writeText(guideText()); copyBtn.textContent = gt("copied"); setTimeout(() => (copyBtn.textContent = gt("copy")), 1500); } catch { /* clipboard blocked */ }
  } }, gt("copy"));

  box.replaceChildren(
    el("div", { class: "guide-head" }, el("h2", {}, gt("title")), copyBtn),
    el("section", { class: "guide-block" }, el("h3", {}, gt("sheet")), sheet),
    el("div", { class: "guide-row" },
      el("section", { class: "guide-block" }, el("h3", {}, gt("runes")), runes),
      el("section", { class: "guide-block" }, el("h3", {}, gt("subs")), subs)));
}

function guideText() {
  const r = state.result; const g = guideData();
  const c = state.meta.classes.find((x) => x.id === state.form.char_class);
  const lines = [`${c?.name || ""} ${t("lvl")} ${state.form.level}`, ""];
  for (const slot of SLOT_ORDER) {
    const it = r.items.find((i) => i.slot === slot);
    if (it) lines.push(`${t("slotNames")[slot]}: ${it.name} (${t("rarities")[it.rarity] || it.rarity})`);
  }
  lines.push("", `${gt("sheet")}:`);
  for (const s of g.sheet) {
    const on = s.options.filter((o) => o.points).map((o) => `${o.points} ${gt("opts")[o.id]}`);
    lines.push(`  ${gt("cats")[s.cat]}: ${on.join(", ") || "-"}${s.free > 0 ? ` (${s.free} free)` : ""}`);
  }
  lines.push(`  ${gt("cats").major}: ${g.major.options.filter((o) => o.on).map((o) => gt("majors")[o.id]).join(", ")}`);
  lines.push("", `${gt("runes")}:`);
  for (const it of g.items) {
    const parts = (it.runes || []).map((ru) => `${ru.count}x ${ru.names[state.lang] || ru.names.en} +${ru.value}${ru.white ? ` (${t("whiteSocket")})` : ""}`);
    parts.push(...(it.choices || []).filter((c) => c.elements.length).map(choiceText));
    lines.push(`  ${t("slotNames")[it.slot]}: ${parts.join(", ")}`);
  }
  if (g.subs.length || g.normal.length) {
    lines.push("", `${gt("subs")}:`);
    for (const s of g.subs) lines.push(`  ${s.name} -> ${s.item}`);
    for (const f of g.normal) lines.push(`  ${f.family} lvl ${f.level} (${subEffects(f)}): ${f.items.join(", ")}`);
  }
  return lines.join("\n");
}

/* ---------- library tabs ---------- */
function setTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  for (const name of ["items", "subs", "class", "rules"]) $(`#tab-${name}`).hidden = name !== tab;
  if (tab === "items") renderItemsTab();
  if (tab === "subs") renderSubsTab();
  if (tab === "class") renderClassTab();
  if (tab === "rules") renderRulesTab();
}
async function loadItems(append = false) {
  const f = state.items;
  if (!append) f.offset = 0;
  const qs = new URLSearchParams({ lang: state.lang, q: f.q, sort: f.sort, limit: 60, offset: f.offset, max_level: state.form.level });
  if (f.slot) qs.set("slot", f.slot);
  if (f.rarity) qs.set("rarity", f.rarity);
  const data = await api(`/api/items?${qs}`);
  f.total = data.total;
  f.rows = append ? [...f.rows, ...data.items] : data.items;
  renderItemCards();
}
function renderItemsTab() {
  const f = state.items;
  const search = el("input", { type: "search", placeholder: t("search"), value: f.q, "aria-label": t("search") });
  let timer; search.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => { f.q = search.value; loadItems(); }, 250); });
  const slotSel = el("select", { "aria-label": t("allSlots") }, el("option", { value: "" }, t("allSlots")),
    ...["HEAD", "NECK", "CHEST", "BACK", "SHOULDERS", "BELT", "LEGS", "LEFT_HAND", "FIRST_WEAPON", "SECOND_WEAPON", "ACCESSORY"].map((s) => el("option", { value: s }, t("slotNames")[s])));
  slotSel.value = f.slot; slotSel.onchange = () => { f.slot = slotSel.value; loadItems(); };
  const rSel = el("select", { "aria-label": t("allRarities") }, el("option", { value: "" }, t("allRarities")),
    ...Object.keys(T.en.rarities).map((r) => el("option", { value: r }, t("rarities")[r])));
  rSel.value = f.rarity; rSel.onchange = () => { f.rarity = rSel.value; loadItems(); };
  const sortSel = el("select", { "aria-label": t("sort") }, ...Object.keys(T.en.sorts).map((s) => el("option", { value: s }, `${t("sort")}: ${t("sorts")[s]}`)));
  sortSel.value = f.sort; sortSel.onchange = () => { f.sort = sortSel.value; loadItems(); };
  $("#tab-items").replaceChildren(el("div", { class: "filters" }, search, slotSel, rSel, sortSel), el("div", { class: "cards", id: "itemCards" }), el("div", { id: "itemMore" }));
  loadItems();
}
function renderItemCards() {
  const f = state.items;
  const cards = $("#itemCards"); if (!cards) return;
  if (!f.rows.length) { cards.replaceChildren(el("p", { class: "empty-state" }, t("noItems"))); $("#itemMore").replaceChildren(); return; }
  cards.replaceChildren(...f.rows.map((it) => el("button", { class: `card r-${it.rarity}`, onclick: () => openItem(it) },
    el("div", { class: "card-head" }, icon(it.gfx), el("div", {}, el("div", { class: "card-title" }, it.name),
      el("div", { class: "card-meta" }, `${t("rarities")[it.rarity] || it.rarity} ${(state.meta.itemTypes[it.type] || "").toLowerCase()}${isPetItem(it) ? "" : `, ${t("lvl")} ${it.level}`}`))),
    el("ul", {}, ...statLines(it).slice(0, 6).map((l) => el("li", {}, l))),
    condNote(it))));
  $("#itemMore").replaceChildren(f.rows.length < f.total
    ? el("button", { class: "ghost more", onclick: () => { f.offset += 60; loadItems(true); } }, `${t("showMore")} (${f.rows.length}/${f.total})`) : "");
}
async function renderSubsTab() {
  const f = state.subs;
  const typeSel = el("div", { class: "segmented", role: "radiogroup" }, ...["epic", "relic", "normal"].map((k) =>
    el("button", { role: "radio", "aria-checked": String(f.type === k), onclick: () => { f.type = k; renderSubsTab(); } }, t(k))));
  const search = el("input", { type: "search", placeholder: t("search"), value: f.q, "aria-label": t("search") });
  let timer; search.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => { f.q = search.value; fill(); }, 250); });
  const cards = el("div", { class: "cards" });
  $("#tab-subs").replaceChildren(el("div", { class: "filters" }, typeSel, search), cards);
  async function fill() {
    const subs = await api(`/api/sublimations?type=${f.type}&lang=${state.lang}&q=${encodeURIComponent(f.q)}`);
    cards.replaceChildren(...subs.map((s) => el("div", { class: `card r-${s.rarity?.toLowerCase()}` },
      el("div", { class: "card-title" }, s.displayName),
      el("div", { class: "card-meta" },
        s.slotColors?.length ? el("span", { class: "sockets" }, ...s.slotColors.map((c) => el("span", { class: `socket ${c}`, title: c }))) : null,
        s.state?.maxLevel ? ` max ${s.state.maxLevel}` : "",
        s.translation ? el("span", { class: "badge", style: "margin-left:6px" }, t("unofficial")) : null),
      s.effects?.length ? el("ul", {}, ...s.effects.map((l) => el("li", {}, l))) : el("p", { class: "note" }, t("noEffect")),
      s.perLevel ? el("p", { class: "note" }, s.perLevel) : null,
      s.obtainedFrom ? el("p", { class: "note" }, s.obtainedFrom) : null)));
  }
  fill();
}
async function renderClassTab() {
  const box = $("#tab-class");
  const data = await api(`/api/classes/${state.form.char_class}?lang=${state.lang}`);
  const c = data.class; const sp = data.spells;
  const group = (title, rows, fmt) => el("div", { class: "spell-group" }, el("h3", {}, title),
    rows.length ? el("div", { class: "cards" }, ...rows.map(fmt)) : el("p", { class: "note" }, t("stub")));
  box.replaceChildren(...[
    el("p", {}, el("strong", {}, `${t("resource")}: `), c.resource || "–"),
    c.startOfCombat?.length ? el("p", {}, el("strong", {}, `${t("startOfCombat")}: `), c.startOfCombat.join(", ")) : null,
    group(t("spellsTitle"), sp.spells || [], (s) => el("div", { class: "card" },
      el("div", { class: "card-title" }, s.name),
      el("div", { class: "card-meta" }, [s.element ? t(s.element) : null, s.cost, s.level ? `${t("lvl")} ${s.level}` : null].filter(Boolean).join(", ")),
      el("p", { class: "note" }, s.effect))),
    group(t("passives"), sp.passives || [], (p) => el("div", { class: "card" },
      el("div", { class: "card-title" }, p.name),
      el("div", { class: "card-meta" }, p.level ? `${t("lvl")} ${p.level}` : ""),
      el("p", { class: "note" }, p.effect))),
  ].filter(Boolean));
}

async function renderRulesTab() {
  const rules = await api(`/api/rules?lang=${state.lang}`);
  const row = (r) => el("li", { class: `rule ${r.status}` }, el("span", {}, r.text),
    el("span", { class: "note" }, r.status === "enforced" ? t("ruleOn") : t("rulePlanned")));
  $("#tab-rules").replaceChildren(el("ul", { class: "rules" }, ...rules.map(row)));
}

/* ---------- prompt ---------- */
// Swiftness (+1 MP, -20% damage inflicted) only helps builds that want a lot of MP: ask first
function needsDiQuestion() {
  return state.form.care_di == null && state.form.use_sublimations !== false && (state.form.min_mp || 0) >= 6;
}
function askDi(out) {
  state.pending = out;
  const box = $("#question");
  const answer = (care) => { state.form.care_di = care; state.pending = null; box.hidden = true; renderExtras(); runSolve(); };
  box.replaceChildren(el("p", {}, t("askDi")),
    el("div", { class: "toggle-row" },
      el("button", { type: "button", class: "primary small", onclick: () => answer(true) }, t("diYes")),
      el("button", { type: "button", class: "ghost small", onclick: () => answer(false) }, t("diNo"))));
  box.hidden = false;
  $("#status").className = "status"; $("#status").textContent = "";
}
// berserk: some players reach < 50% HP before the fight, others need Blood Carapace (forced to level 6)
function needsCarapaceQuestion() {
  return state.form.blood_carapace == null && state.form.use_sublimations !== false && asList(state.form.secondary).includes("berserk");
}
function askCarapace(out) {
  state.pending = out;
  const box = $("#question");
  const answer = (need) => { state.form.blood_carapace = need; state.pending = null; box.hidden = true; renderExtras(); nextQuestionOrSolve(out); };
  box.replaceChildren(el("p", {}, t("askCarapace")),
    el("div", { class: "toggle-row" },
      el("button", { type: "button", class: "primary small", onclick: () => answer(true) }, t("carapaceYes")),
      el("button", { type: "button", class: "ghost small", onclick: () => answer(false) }, t("carapaceNo"))));
  box.hidden = false;
  $("#status").className = "status"; $("#status").textContent = "";
}
// follow-up questions, one at a time, then search
async function nextQuestionOrSolve(out) {
  if (state.applyPopular) {
    state.applyPopular = false;
    const pop = await loadPopular();
    if (pop?.available) { usePopularAll(pop); renderPins(); }
  }
  if (needsCarapaceQuestion()) { askCarapace(out); return; }
  if (needsDiQuestion()) { askDi(out); return; }
  $("#question").hidden = true;
  return runSolve();
}
function askFocus(out) {
  state.lastOut = out;
  // the prompt didn't say which secondary masteries count: ask before searching
  state.pending = out;
  let picked = asList(state.form.secondary);
  const box = $("#question");
  const draw = () => box.replaceChildren(
    el("p", {}, t("askFocus")),
    el("div", { class: "toggle-row" }, ...focusToggles(picked, (next) => { picked = next; draw(); })),
    el("button", { class: "primary small", type: "button", onclick: () => {
      state.form.secondary = picked; state.pending = null; box.hidden = true; renderSecondary();
      nextQuestionOrSolve(state.lastOut || {});
    } }, t("buildWith")));
  draw();
  box.hidden = false;
  $("#status").className = "status"; $("#status").textContent = "";
  $("#promptInput").value = ""; $("#promptInput").focus();
}
async function runPrompt(ev) {
  ev.preventDefault();
  const text = $("#promptInput").value.trim();
  if (!text) { $("#promptInput").focus(); return; }
  const portal = $("#promptForm");
  portal.classList.add("thinking"); $("#status").className = "status"; $("#status").textContent = t("reading");
  try {
    const out = await api("/api/parse", { prompt: text });
    if (state.pending) {
      // the text answers our question: keep the earlier request, add what this reply says
      out.request = { ...state.pending.request, ...out.request };
      out.understood = [...state.pending.understood, ...out.understood];
      if (!("secondary" in out.request)) out.request.secondary = asList(state.form.secondary);
      state.pending = null;
    } else {
      // a new request starts from a clean slate, then takes what was understood
      Object.assign(state.form, { element_count: null, care_di: null, blood_carapace: null, banned_subs: [], required_subs: {}, min_res_el: {}, min_lock: 0, min_dodge: 0, min_block: 0, min_initiative: 0, min_crit: 0, max_crit: 100, min_res: 0, min_ap: 0, min_mp: 0, min_range: null, min_wp: 0, min_mastery: 0, epic_sublimation: null, relic_sublimation: null });
    }
    // "use the common sublimations": take every suggestion for this class and level before searching
    if (out.request.use_popular) {
      delete out.request.use_popular;
      state.applyPopular = true;
    }
    // items named in the prompt join the locked / never-used lists (those lists stay between prompts)
    Object.assign(state.itemNames, out.itemNames || {});
    for (const key of ["locked", "banned"]) {
      if (out.request[key]) {
        const other = key === "locked" ? "banned" : "locked";
        state.form[other] = (state.form[other] || []).filter((id) => !out.request[key].includes(id));
        out.request[key] = [...new Set([...(state.form[key] || []), ...out.request[key]])];
      }
    }
    if (out.request.char_class) selectClass(out.request.char_class);
    if (out.request.elements) out.request.element_count = null;
    Object.assign(state.form, out.request);
    $("#understood").replaceChildren(...out.understood.map((u) => el("span", { class: "chip" }, u)),
      ...(out.notUnderstood?.length ? [el("span", { class: "chip chip-warn" }, `${t("notUnderstood")} ${out.notUnderstood.join(", ")}`)] : []),
      ...(out.aiError ? [el("span", { class: "chip chip-warn", title: out.aiError }, t("aiFailed"))] : []));
    syncForm();
    if (!("secondary" in out.request)) { askFocus(out); return; }
    await nextQuestionOrSolve(out);
  } catch (err) {
    $("#status").className = "status error"; $("#status").textContent = String(err.message || err);
  } finally {
    portal.classList.remove("thinking");
  }
}

/* ---------- start ---------- */
async function init() {
  state.meta = await api(`/api/meta?lang=${state.lang}`);
  $("#gameVersion").textContent = `game data ${state.meta.gameVersion}`;
  applyI18n(); syncForm(); renderDoll(); renderStats(); renderGuide(); renderPoints(); await renderSubSelects(); setTab("items");

  $("#levelRange").addEventListener("input", (e) => { state.form.level = Number(e.target.value); $("#levelInput").value = state.form.level; });
  $("#levelRange").addEventListener("change", renderPoints);
  $("#levelInput").addEventListener("change", (e) => {
    state.form.level = Math.max(1, Math.min(245, Number(e.target.value) || 200)); syncForm();
  });
  $("#solveBtn").addEventListener("click", runSolve);
  $("#promptForm").addEventListener("submit", runPrompt);
  $("#promptInput").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) runPrompt(e); });
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.tab)));
  document.querySelectorAll(".lang-switch button").forEach((b) => b.addEventListener("click", async () => {
    state.lang = b.dataset.lang; localStorageSet("lang", state.lang);
    state.meta = await api(`/api/meta?lang=${state.lang}`);
    applyI18n(); syncForm(); await renderSubSelects(); setTab(state.tab);
    if (state.result?.ok) runSolve(); else { renderDoll(); renderStats(); renderGuide(); renderPoints(); }
  }));
}
init().catch((err) => { $("#status").className = "status error"; $("#status").textContent = String(err.message || err); });
