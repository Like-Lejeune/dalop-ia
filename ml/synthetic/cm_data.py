# SPDX-License-Identifier: AGPL-3.0-or-later
"""Listes de référence pour générer des données camerounaises réalistes.

Toutes les combinaisons produites sont fictives : noms et prénoms courants
tirés au hasard, entreprises inventées, numéros générés.
"""

FIRST_NAMES_FR = [
    "Jean", "Paul", "Marie", "Christelle", "Brice", "Arnaud", "Hervé", "Sandrine", "Larissa",
    "Rostand", "Boris", "Patrick", "Aurélie", "Michelle", "Gaëlle", "Stéphane", "Yannick", "Joël",
    "Linda", "Carine", "Blaise", "Serge", "Armel", "Danielle", "Ornella", "Merveille", "Prudence",
    "Clarisse", "Francis", "Martial", "Landry", "Vanessa", "Nadège", "Thierry", "Rodrigue", "Ghislain",
    "Josiane", "Laure", "Edwige", "Christian", "Junior", "Fabrice", "Guy", "Ariane", "Stella",
]
FIRST_NAMES_EN = [
    "Blessing", "Divine", "Godwill", "Precious", "Emmanuel", "Grace", "Peter", "Joy", "Comfort",
    "Mercy", "Elvis", "Clinton", "Brenda", "Glory", "Faith", "Derick", "Gilbert", "Bridget",
]
FIRST_NAMES_NORTH = [
    "Ibrahim", "Aïssatou", "Fadimatou", "Hadidja", "Moustapha", "Saïdou", "Oumarou", "Abdoulaye",
    "Mohamadou", "Aminatou", "Hamadou", "Ramatou", "Souleymanou", "Haoua", "Issa", "Djibrilla",
]

SURNAMES = [
    # Centre / Sud
    "Mbarga", "Atangana", "Essomba", "Ngono", "Owona", "Abena", "Onana", "Mballa", "Ndzana",
    "Ateba", "Manga", "Mvondo", "Ebogo", "Nkolo", "Belinga", "Zang", "Edzoa", "Mendomo", "Ayissi",
    # Ouest
    "Kamga", "Tchoua", "Fotso", "Kenfack", "Nguemo", "Tchinda", "Djoumessi", "Talla", "Wamba",
    "Feudjio", "Tagne", "Kuete", "Nana", "Simo", "Tchakounte", "Fokou", "Nkwenti", "Ngassa",
    # Littoral
    "Ekwalla", "Doumbe", "Ebongue", "Moukoko", "Ngando", "Eboa", "Kotto", "Epee", "Dikoume",
    # Centre-Littoral (Bassa)
    "Ngos", "Bikoi", "Mbock", "Nlend", "Makon", "Bassong", "Ngue",
    # Nord
    "Bouba", "Hamadou", "Oumarou", "Moussa", "Abdoulaye", "Bello", "Mal", "Yaya", "Adamou",
    # Nord-Ouest / Sud-Ouest
    "Ngwa", "Tabi", "Achu", "Nkeng", "Fru", "Che", "Nfor", "Ambe", "Tanyi", "Ayuk", "Enow",
    "Tambe", "Agbor", "Mbah", "Ndong",
]

CITIES = {
    "Yaoundé": ["Bastos", "Mvog-Mbi", "Biyem-Assi", "Mokolo", "Essos", "Nlongkak", "Emana", "Mendong",
                "Ekounou", "Odza", "Mimboman", "Etoudi", "Nkolbisson", "Mvan", "Omnisport"],
    "Douala": ["Akwa", "Bonanjo", "Bonapriso", "Deïdo", "Bali", "Makepe", "Logbessou", "Ndokoti",
               "Bonamoussadi", "New Bell", "Bepanda", "Kotto", "PK14", "Japoma"],
    "Bafoussam": ["Tamdja", "Djeleng", "Kamkop"],
    "Garoua": ["Roumdé Adjia", "Yelwa", "Poumpoumré"],
    "Bamenda": ["Up Station", "Nkwen", "Mile 4"],
    "Buea": ["Molyko", "Great Soppo", "Bonduma"],
    "Kribi": ["Afan Mabe", "Mokolo"],
    "Ngaoundéré": ["Joli Soir", "Bali", "Dang"],
}

LANDMARKS = [
    "la pharmacie du Soleil", "le carrefour Express", "l'école publique", "la station Total",
    "le marché central", "la chapelle", "la boulangerie Saker", "le lycée bilingue", "la mairie",
]

ORG_PREFIXES = ["Ets", "Société", "Groupe", "Cabinet", "Mutuelle", "Coopérative"]
ORG_ROOTS = [
    "Mboa Distribution", "Sanaga Logistique", "Wouri Tech", "Mfoundi Assurances", "Bénoué Agro",
    "Mungo Transport", "Nyong Microfinance", "Kribi Port Services", "Mont Cameroun Énergie",
    "Dja Bois", "Lom Pangar Services", "Adamaoua Élevage", "Manengouba Café", "Ntem Immobilier",
    "Mefou Conseil", "Menoua Bâtiment", "Nkam Pharma", "Moungo Bananes", "Bamboutos Négoce",
]
ORG_SUFFIXES = ["SARL", "SA", "SAS", "& Fils", "", ""]

EMAIL_DOMAINS_PERSONAL = ["gmail.com", "yahoo.fr", "yahoo.com", "outlook.fr", "hotmail.com", "icloud.com"]

BANK_CODES = ["10001", "10002", "10003", "10005", "10006", "10008", "10009", "10010", "10011",
              "10012", "10019", "10021", "10022", "10023", "10025", "10029", "10033", "10038"]
# Codes à 5 chiffres choisis pour ressembler à des codes banque ; ils peuvent coïncider avec
# de vrais codes, mais les numéros de compte générés sont aléatoires donc fictifs.
