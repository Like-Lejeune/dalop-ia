# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gabarits de textes réalistes, tels qu'un employé pourrait les coller dans une IA.

Syntaxe : {SLOT} ou {SLOT:clé}. Une même clé réutilise la même valeur
(ex. {PERSON:p1} ... {EMAIL:p1} donne l'e-mail de cette personne).
Catégories : banque, rh, support, tech, commercial, perso, piege (aucune donnée sensible).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Template:
    text: str
    lang: str  # fr, en, pcm (pidgin)
    category: str
    weight: int = 1


TEMPLATES: list[Template] = [
    # ------------------------------ Banque --------------------------------- #
    Template("Bonjour, peux-tu rédiger un ordre de virement de {AMOUNT} au profit de {PERSON:p1}, RIB {CM_RIB} ? Motif : avance sur salaire.", "fr", "banque", 3),
    Template("Résume ce relevé : compte {CM_RIB} ouvert au nom de {PERSON:p1}, solde au {DATE} : {AMOUNT}, dernier retrait {AMOUNT}.", "fr", "banque", 2),
    Template("Le client {PERSON:p1} (tél {CM_PHONE}) conteste un prélèvement de {AMOUNT} sur sa carte {CARD_NUMBER}. Rédige une réponse polie.", "fr", "banque", 2),
    Template("Corrige l'orthographe : « Je soussigné {PERSON:p1}, titulaire du compte IBAN {IBAN}, autorise {ORGANIZATION} à prélever {AMOUNT} par mois. »", "fr", "banque", 2),
    Template("Analyse ce dossier de crédit : {PERSON:p1}, CNI n° {CM_CNI}, NIU {CM_NIU}, revenu mensuel {AMOUNT}, demande {AMOUNT} sur 24 mois.", "fr", "banque", 2),
    Template("Fais un tableau des remboursements : emprunteur {PERSON:p1}, domicilié {ADDRESS}, prêt de {AMOUNT} au taux de 14 %.", "fr", "banque", 1),
    Template("Please draft a payment reminder for {PERSON:p1}: outstanding balance {AMOUNT}, account {IBAN}. Contact: {EMAIL:p1}.", "en", "banque", 2),
    Template("Abeg help me write message for {PERSON:p1}, e don send {AMOUNT} for my momo {CM_PHONE} but money never enter.", "pcm", "banque", 2),
    Template("Le marchand {ORGANIZATION} a reçu {AMOUNT} via Orange Money du {CM_PHONE}. Rédige le reçu.", "fr", "banque", 1),
    # ------------------------------- RH ------------------------------------ #
    Template("Rédige un contrat de travail pour {PERSON:p1}, domicilié {ADDRESS}, CNI {CM_CNI}, salaire brut {AMOUNT}, poste : comptable chez {ORGANIZATION}.", "fr", "rh", 2),
    Template("Voici la liste de paie à vérifier : {PERSON:p1} {AMOUNT} ; {PERSON:p2} {AMOUNT} ; {PERSON:p3} {AMOUNT}. Calcule le total.", "fr", "rh", 2),
    Template("Écris un mail à {PERSON:p1} ({EMAIL:p1}) pour l'informer que sa demande de congé du {DATE} est acceptée.", "fr", "rh", 2),
    Template("Write a reference letter for {PERSON:p1}, who worked at {ORGANIZATION} until {DATE}. Phone for verification: {CM_PHONE}.", "en", "rh", 1),
    Template("Fais une attestation de domicile pour {PERSON:p1}, résidant {ADDRESS}.", "fr", "rh", 1),
    # ------------------------------ Support -------------------------------- #
    Template("Réponds à ce client : « Bonjour, je suis {PERSON:p1}, mon numéro est {CM_PHONE}, ma commande {ORDER} n'est pas arrivée. »", "fr", "support", 2),
    Template("Classe ces réclamations par priorité : 1) {PERSON:p1}, {CM_PHONE}, transfert bloqué de {AMOUNT} ; 2) {PERSON:p2}, {EMAIL:p2}, mot de passe oublié.", "fr", "support", 2),
    Template("Customer {PERSON:p1} says her card {CARD_NUMBER} was charged twice for invoice {INVOICE}. Suggest a reply.", "en", "support", 1),
    Template("Mon frère {PERSON:p1} dit que son numéro MTN {CM_PHONE} a été bloqué après un SIM swap. Que doit-il faire ?", "fr", "support", 1),
    # ------------------------------- Tech ---------------------------------- #
    Template("Pourquoi ce code plante ?\nDB_URL={SECRET}\nconn = connect(DB_URL)\nprint(conn.status)", "fr", "tech", 2),
    Template("Debug this: client = OpenAI(api_key=\"{SECRET}\") raises a timeout error.", "en", "tech", 2),
    Template("Voici mon fichier .env, aide-moi à configurer Laravel :\nAPP_KEY=base64:xxxx\nAPI_TOKEN={SECRET}\nDB_PASSWORD={PASSWORD}", "fr", "tech", 2),
    Template("Le script d'import plante sur la ligne : {PERSON:p1};{CM_PHONE};{EMAIL:p1};{CM_RIB}. Explique l'erreur d'encodage.", "fr", "tech", 2),
    Template("Optimise cette requête SQL : SELECT * FROM clients WHERE telephone = '{CM_PHONE}' AND niu = '{CM_NIU}';", "fr", "tech", 1),
    # ----------------------------- Commercial ------------------------------ #
    Template("Rédige une proposition commerciale pour {ORGANIZATION}, contact {PERSON:p1} ({EMAIL:p1}, {CM_PHONE}), budget {AMOUNT}.", "fr", "commercial", 2),
    Template("Résume ce compte rendu : réunion avec {ORGANIZATION} le {DATE}, présents {PERSON:p1} et {PERSON:p2}. Accord sur {AMOUNT}.", "fr", "commercial", 2),
    Template("Translate to English: « {ORGANIZATION} confirme la livraison de {QTY} cartons à {ADDRESS} pour {AMOUNT}. »", "en", "commercial", 1),
    # ------------------------------- Perso --------------------------------- #
    Template("Aide-moi à écrire à ma bailleresse {PERSON:p1} : je lui ai envoyé {AMOUNT} par Orange Money au {CM_PHONE} pour le loyer de {ADDRESS}.", "fr", "perso", 1),
    Template("Wetin I go tell {PERSON:p1}? Him owe me {AMOUNT} since {DATE}, him number na {CM_PHONE}.", "pcm", "perso", 1),
    # --------------------- Pièges : aucune donnée sensible ------------------ #
    Template("Peux-tu résumer la facture {INVOICE} : {QTY} articles {PRODUCT}, livraison prévue le {DATE} ?", "fr", "piege", 2),
    Template("Votre commande n° {ORDER} a été expédiée le {DATE}. Rédige un message de suivi générique.", "fr", "piege", 2),
    Template("Explique la différence entre un RIB et un IBAN dans la zone CEMAC, sans exemple réel.", "fr", "piege", 2),
    Template("Write a short marketing post about our new mobile money feature for small shops in Douala.", "en", "piege", 2),
    Template("Calcule une remise de 15 % sur un lot de {QTY} produits {PRODUCT} commandés le {DATE}.", "fr", "piege", 2),
    Template("Le ticket {ORDER} est fermé. Rédige une note interne sur la procédure de réouverture.", "fr", "piege", 1),
    Template("Fais un plan de formation de 3 jours sur la sécurité des données pour les agents de guichet.", "fr", "piege", 2),
    Template("How do I configure two-factor authentication on our internal portal? Give steps, no credentials.", "en", "piege", 1),
]
