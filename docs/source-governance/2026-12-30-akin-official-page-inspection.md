# Akin official-page inspection

## Purpose

Akin can discover candidate pages through a search provider, but search-provider
snippets are not treated as source evidence. The internal inspection route lets
Akin request a bounded read of a candidate official provider page and receive
only explicitly labelled, source-attributed facts.

This workflow is category-neutral: it is not tied to scholarships, training,
internships, or one named programme. The deterministic extractor covers organizer,
application deadline and URL, eligible countries, eligibility description and age,
study level, funding, location, duration, programme content and dates, required
application documents, and contact details. French and English labels are supported.

## Internal API

POST /api/v1/official-pages/inspect-for-akin

The caller supplies only page_url. The endpoint:

1. Requires the existing Opportunity Agent service bearer token.
2. Validates the HTTPS URL and resolves its exact hostname against
   OFFICIAL_OPPORTUNITY_PROVIDERS.
3. Resolves the operator-controlled source ID server-side; callers cannot choose
   a source ID, hostname, purpose, or access method.
4. Preflights the exact PUBLIC_WEB_PAGE / text/html /
   opportunity_official_provider_verification scopes for FETCH_DETAILS,
   ANALYZE_CONTENT, and STORE_CONTENT before the first network request.
5. Uses the bounded official page fetcher and deterministic fact extractor.
6. Returns field values with the visible quote, source URL, observation time,
   and page-local locator.

A missing provider mapping returns 404; a governance denial returns 403.
No HTTP request is made before the hostname mapping and the three usage scopes
have passed. Redirects remain disallowed by the existing fetcher.

## Data handling

The endpoint does not persist raw HTML or full visible page text. It returns a
bounded set of extracted facts and source attribution. Akin retains those facts
in its normal result/conversation workflow only when the caller is permitted to
use the page for STORE_CONTENT. Unknown or conflicting fields remain missing
or conflicting; they are never filled by title inference or model guesses.

The separate RSS review workflow remains unchanged. RSS-feed permissions are
not reused to authorize an organizer's website.

## Operator activation

The provider mapping is operator-managed and exact-host only. Its environment
setting is OFFICIAL_OPPORTUNITY_PROVIDERS, containing JSON objects with
source_id and hostname fields, for example:

    [
      {
        "source_id": "<registered-and-reviewed-source-uuid>",
        "hostname": "<exact-approved-hostname>"
      }
    ]

Registration and hostname mapping do not grant any usage permission. The source
owner must separately approve all three required operations for the exact
PUBLIC_WEB_PAGE, text/html, and
opportunity_official_provider_verification tuple. Do not copy an RSS grant or
a search-provider grant to an official website.

Akin's call site is separately feature-gated by
OPPORTUNITY_AGENT_OFFICIAL_PAGE_INSPECTION_ENABLED (default false). Keep it
disabled until the provider mappings and all three grants have been reviewed
and approved. No provider host or grant is enabled by this code change.

## Docker Compose configuration

The API service receives `OFFICIAL_OPPORTUNITY_PROVIDERS` from the private
project `.env` file. The template defaults this setting to an empty JSON array;
therefore no hostname is authorized by configuration in a fresh or existing
installation. Add a binding only after the exact official host is reviewed and
the matching registered source has all three required scopes. Do not put a
search-provider source ID in this setting.

## Query-time limits

Akin inspects at most three unique, ranked Tavily-discovered URLs per turn.
Other discovery providers remain link-only. An unregistered host, missing scope,
unavailable service, or invalid response leaves the candidate as
WEB_LINK_ONLY; only a successful official-page response promotes it to
OFFICIAL_PAGE_INSPECTED.

## Compact financial facts returned to Akin

The Akin reportable-field allowlist includes `funding.description` only as a
source-attributed, compact factual projection. The inspection route never relays
the extracted funding phrase or its quotation verbatim. It may return only a
normalized currency amount (including a supported currency code or symbol and,
when explicit, a month/year/week/day basis) and allowlisted benefit signals:
full/partial funding, tuition, stipend/living allowance, travel, accommodation,
and health insurance. Explicitly negated benefits are omitted. Unsupported
financial prose is omitted rather than truncated or paraphrased by this API.

This projection remains behind the same source-level
`PUBLIC_WEB_PAGE / REDISTRIBUTE_CONTENT / text/html /
opportunity_official_provider_verification` decision as the other reportable
facts. When redistribution is not approved, field statuses may be returned but
all field facts, including financial facts, are withheld. An explicit funding
assessment with no compact reportable fact is not evidence of a funding benefit;
Akin must retain it as unverified. These compact observations do not on their
own prove that an opportunity is fully funded or that all applicant expenses
are covered.


### Langues et distinction entre aides et frais candidats

La projection compacte des faits financiers reconnaît également les libellés
français courants (financement intégral/partiel, allocation, frais de scolarité,
transport, hébergement, assurance) et les périodicités exprimées en français.
Les montants associés à des frais de dossier, d'inscription, de candidature ou
de participation ne sont pas présentés comme des aides. Les négations locales
(« non pris en charge », « à la charge du candidat », « aucun financement »)
sont contrôlées au niveau de la proposition afin de ne pas supprimer une aide
distincte mentionnée après une opposition, ni d'inverser le sens d'une restriction.

Cette normalisation reste volontairement limitée : elle ne convertit pas une
allocation en financement intégral, ne calcule pas la valeur totale d'un soutien
et ne déduit aucun coût non mentionné. Les expressions non reconnues restent
absentes de la réponse plutôt que d'être interprétées.

### Vérifications supplémentaires du point d'entrée HTTP

Les tests de route couvrent désormais également les jetons Bearer incorrects,
les URL non HTTPS, les identifiants intégrés, les hôtes locaux et les adresses
IP privées, ainsi que les sous-domaines ou noms ressemblants qui ne sont pas
explicitement enregistrés. Un refus de gouvernance est traduit en HTTP 403 ;
une allowlist ou un service d'inspection absent est traduit en HTTP 503.
La résolution du fournisseur normalise la casse DNS et le point terminal sans
élargir la correspondance aux sous-domaines.

### Montants bornés ou ambigus

La projection financière ne réduit plus une plage de montants à l'une de ses
bornes. Les formulations telles que « between ... and ... », « de ... à ... »,
« USD 20,000–30,000 », « up to », « jusqu'à », « minimum », « starting at » ou
« à partir de » ne produisent pas de montant normalisé présenté comme exact.
Lorsque plusieurs montants en devises sont présents dans la même observation,
ils sont tous omis du champ compact, car leur rôle respectif ne peut pas être
conservé sans reprendre la prose source. Les indicateurs qualitatifs de soutien
(tuition, stipend, transport, hébergement, assurance) restent éligibles à la
projection lorsqu'ils sont explicitement mentionnés.

### Autorisations distinctes pour l'historique Akin

La réponse de l'inspection expose désormais deux indicateurs séparés. `storage_allowed`
est vrai uniquement lorsqu'une inspection a abouti après le précontrôle obligatoire
`STORE_CONTENT` (ainsi que `FETCH_DETAILS` et `ANALYZE_CONTENT`). `reporting_allowed`
reste le résultat indépendant du contrôle `REDISTRIBUTE_CONTENT`. EventLink ne peut
conserver un instantané de faits dans l'historique que lorsque les deux autorisations
sont positives. Un refus de redistribution conserve donc la possibilité d'expliquer
que la page a été consultée, mais ne transmet ni ne persiste les valeurs extraites.
