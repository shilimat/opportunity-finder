"""Countries and regions, and finding them in text."""

import re
from functools import lru_cache

# code|name, other names|demonyms|capital|regions
# Regions: E W C N S = parts of Africa, eu = EU, e = rest of Europe, a = Asia, m = Middle East,
# n = North America, l = Latin America and Caribbean, o = Oceania, c = Commonwealth, d = developing
_TABLE = """
AF|Afghanistan|Afghan|Kabul|a d
AL|Albania|Albanian|Tirana|e d
DZ|Algeria|Algerian|Algiers|N m d
AO|Angola|Angolan|Luanda|S C d
AR|Argentina|Argentinian,Argentine|Buenos Aires|l d
AM|Armenia|Armenian|Yerevan|a d
AU|Australia|Australian|Canberra|o c
AT|Austria,Österreich|Austrian|Vienna|eu
AZ|Azerbaijan|Azerbaijani|Baku|a d
BH|Bahrain|Bahraini|Manama|m
BD|Bangladesh|Bangladeshi|Dhaka|a c d
BY|Belarus|Belarusian|Minsk|e d
BE|Belgium|Belgian|Brussels|eu
BZ|Belize|Belizean|Belmopan|l c d
BJ|Benin|Beninese|Porto-Novo|W d
BT|Bhutan|Bhutanese|Thimphu|a d
BO|Bolivia|Bolivian|La Paz|l d
BA|Bosnia and Herzegovina,Bosnia|Bosnian|Sarajevo|e d
BW|Botswana|Motswana,Batswana|Gaborone|S c d
BR|Brazil,Brasil|Brazilian|Brasília|l d
BG|Bulgaria|Bulgarian|Sofia|eu
BF|Burkina Faso|Burkinabe|Ouagadougou|W d
BI|Burundi|Burundian|Gitega|E C d
KH|Cambodia|Cambodian|Phnom Penh|a d
CM|Cameroon|Cameroonian|Yaoundé|C c d
CA|Canada|Canadian|Ottawa|n c
CV|Cape Verde,Cabo Verde|Cape Verdean|Praia|W d
CF|Central African Republic||Bangui|C d
TD|Chad|Chadian|N'Djamena|C d
CL|Chile|Chilean|Santiago|l
CN|China|Chinese|Beijing|a d
CO|Colombia|Colombian|Bogotá|l d
KM|Comoros|Comorian|Moroni|E d
CD|Democratic Republic of the Congo,DR Congo,DRC|Congolese|Kinshasa|C d
CG|Republic of the Congo,Congo||Brazzaville|C d
CR|Costa Rica|Costa Rican|San José|l d
CI|Côte d'Ivoire,Cote d'Ivoire,Ivory Coast|Ivorian|Abidjan|W d
HR|Croatia|Croatian|Zagreb|eu
CU|Cuba|Cuban|Havana|l d
CY|Cyprus|Cypriot|Nicosia|eu c
CZ|Czechia,Czech Republic|Czech|Prague|eu
DK|Denmark|Danish|Copenhagen|eu
DJ|Djibouti|Djiboutian||E d
DO|Dominican Republic||Santo Domingo|l d
EC|Ecuador|Ecuadorian|Quito|l d
EG|Egypt|Egyptian|Cairo|N m d
SV|El Salvador|Salvadoran|San Salvador|l d
GQ|Equatorial Guinea||Malabo|C d
ER|Eritrea|Eritrean|Asmara|E d
EE|Estonia|Estonian|Tallinn|eu
SZ|Eswatini,Swaziland|Swazi|Mbabane|S c d
ET|Ethiopia|Ethiopian|Addis Ababa|E d
FJ|Fiji|Fijian|Suva|o c d
FI|Finland|Finnish|Helsinki|eu
FR|France|French|Paris|eu
GA|Gabon|Gabonese|Libreville|C c d
GM|Gambia|Gambian|Banjul|W c d
GE|Georgia|Georgian|Tbilisi|a d
DE|Germany,Deutschland|German|Berlin|eu
GH|Ghana|Ghanaian|Accra|W c d
GR|Greece|Greek|Athens|eu
GT|Guatemala|Guatemalan||l d
GN|Guinea|Guinean|Conakry|W d
GW|Guinea-Bissau||Bissau|W d
GY|Guyana|Guyanese|Georgetown|l c d
HT|Haiti|Haitian|Port-au-Prince|l d
HN|Honduras|Honduran|Tegucigalpa|l d
HK|Hong Kong|||a
HU|Hungary|Hungarian|Budapest|eu
IS|Iceland|Icelandic|Reykjavik|e
IN|India|Indian|New Delhi|a c d
ID|Indonesia|Indonesian|Jakarta|a d
IR|Iran|Iranian|Tehran|m d
IQ|Iraq|Iraqi|Baghdad|m d
IE|Ireland|Irish|Dublin|eu
IL|Israel|Israeli|Jerusalem|m
IT|Italy|Italian|Rome|eu
JM|Jamaica|Jamaican|Kingston|l c d
JP|Japan|Japanese|Tokyo|a
JO|Jordan|Jordanian|Amman|m d
KZ|Kazakhstan|Kazakh|Astana|a d
KE|Kenya|Kenyan|Nairobi|E c d
KW|Kuwait|Kuwaiti||m
KG|Kyrgyzstan|Kyrgyz|Bishkek|a d
LA|Laos,Lao People's Democratic Republic|Laotian|Vientiane|a d
LV|Latvia|Latvian|Riga|eu
LB|Lebanon|Lebanese|Beirut|m d
LS|Lesotho|Basotho|Maseru|S c d
LR|Liberia|Liberian|Monrovia|W d
LY|Libya|Libyan|Tripoli|N m d
LT|Lithuania|Lithuanian|Vilnius|eu
LU|Luxembourg|Luxembourgish||eu
MG|Madagascar|Malagasy|Antananarivo|E S d
MW|Malawi|Malawian|Lilongwe|E S c d
MY|Malaysia|Malaysian|Kuala Lumpur|a c d
MV|Maldives|Maldivian|Malé|a c d
ML|Mali|Malian|Bamako|W d
MT|Malta|Maltese|Valletta|eu c
MR|Mauritania|Mauritanian|Nouakchott|W N d
MU|Mauritius|Mauritian|Port Louis|E S c d
MX|Mexico|Mexican|Mexico City|n l d
MD|Moldova|Moldovan|Chișinău|e d
MN|Mongolia|Mongolian|Ulaanbaatar|a d
ME|Montenegro|Montenegrin|Podgorica|e d
MA|Morocco|Moroccan|Rabat|N m d
MZ|Mozambique|Mozambican|Maputo|E S c d
MM|Myanmar,Burma|Burmese|Yangon|a d
NA|Namibia|Namibian|Windhoek|S c d
NP|Nepal|Nepalese,Nepali|Kathmandu|a d
NL|Netherlands,Nederland|Dutch|Amsterdam|eu
NZ|New Zealand|New Zealander|Wellington|o c
NI|Nicaragua|Nicaraguan|Managua|l d
NE|Niger|Nigerien|Niamey|W d
NG|Nigeria|Nigerian|Abuja|W c d
MK|North Macedonia|Macedonian|Skopje|e d
NO|Norway|Norwegian|Oslo|e
OM|Oman|Omani|Muscat|m
PK|Pakistan|Pakistani|Islamabad|a c d
PS|Palestine|Palestinian|Ramallah|m d
PA|Panama|Panamanian||l
PG|Papua New Guinea||Port Moresby|o c d
PY|Paraguay|Paraguayan|Asunción|l d
PE|Peru|Peruvian|Lima|l d
PH|Philippines|Filipino,Philippine|Manila|a d
PL|Poland|Polish|Warsaw|eu
PT|Portugal|Portuguese|Lisbon|eu
QA|Qatar|Qatari|Doha|m
RO|Romania|Romanian|Bucharest|eu
RU|Russia,Russian Federation|Russian|Moscow|e
RW|Rwanda|Rwandan|Kigali|E c d
SA|Saudi Arabia|Saudi|Riyadh|m
SN|Senegal|Senegalese|Dakar|W d
RS|Serbia|Serbian|Belgrade|e d
SC|Seychelles|Seychellois||E c
SL|Sierra Leone|Sierra Leonean|Freetown|W c d
SG|Singapore|Singaporean||a c
SK|Slovakia|Slovak|Bratislava|eu
SI|Slovenia|Slovenian|Ljubljana|eu
SO|Somalia|Somali|Mogadishu|E d
ZA|South Africa|South African|Pretoria|S c d
KR|South Korea,Korea|Korean|Seoul|a
SS|South Sudan|South Sudanese|Juba|E d
ES|Spain|Spanish|Madrid|eu
LK|Sri Lanka|Sri Lankan|Colombo|a c d
SD|Sudan|Sudanese|Khartoum|N E d
SE|Sweden|Swedish|Stockholm|eu
CH|Switzerland,Schweiz,Suisse|Swiss|Bern|e
SY|Syria,Syrian Arab Republic|Syrian|Damascus|m d
TW|Taiwan|Taiwanese|Taipei|a
TJ|Tajikistan|Tajik|Dushanbe|a d
TZ|Tanzania|Tanzanian|Dar es Salaam|E c d
TH|Thailand|Thai|Bangkok|a d
TG|Togo|Togolese|Lomé|W c d
TT|Trinidad and Tobago|Trinidadian|Port of Spain|l c
TN|Tunisia|Tunisian|Tunis|N m d
TR|Turkey,Türkiye|Turkish|Ankara|m e d
TM|Turkmenistan|Turkmen|Ashgabat|a d
UG|Uganda|Ugandan|Kampala|E c d
UA|Ukraine|Ukrainian|Kyiv|e d
AE|United Arab Emirates,UAE|Emirati|Dubai|m
GB|United Kingdom,UK,U.K.,Great Britain,England,Scotland|British|London|e c
US|United States,United States of America,USA,US,U.S.,U.S|American|Washington|n
UY|Uruguay|Uruguayan|Montevideo|l
UZ|Uzbekistan|Uzbek|Tashkent|a d
VE|Venezuela|Venezuelan|Caracas|l d
VN|Vietnam,Viet Nam|Vietnamese|Hanoi|a d
YE|Yemen|Yemeni|Sana'a|m d
ZM|Zambia|Zambian|Lusaka|E S c d
ZW|Zimbabwe|Zimbabwean|Harare|E S d
"""
CODES: dict[str, str] = {}  # name -> code
CAPITALS: dict[str, str] = {}
_groups: dict[str, frozenset[str]] = {}  # any place name -> the countries it covers
_people: dict[str, str] = {}  # demonym -> place name
_by_region: dict[str, set[str]] = {}

for _line in _TABLE.strip().splitlines():
    _code, _names, _demonyms, _capital, _regions = (_line.split("|") + [""])[:5]
    _name, *_others = _names.split(",")
    CODES[_name] = _code
    CAPITALS[_name] = _capital or _name
    for _n in (_name, *_others):
        _groups[_n] = frozenset({_name})
    for _d in filter(None, _demonyms.split(",")):
        _people[_d] = _name
    for _r in _regions.split():
        _by_region.setdefault(_r, set()).add(_name)


def _join(regions: str) -> frozenset[str]:
    return frozenset().union(*(_by_region[r] for r in regions.split()))


_AFRICA = _join("E W C N S")
_EUROPE = _join("eu e")
_groups |= {
    "Africa": _AFRICA, "African Union countries": _AFRICA,
    "Sub-Saharan Africa": _AFRICA - _by_region["N"] | {"Sudan"},
    "East Africa": _join("E"), "Eastern Africa": _join("E"), "Horn of Africa": frozenset(
        {"Ethiopia", "Somalia", "Eritrea", "Djibouti"}),
    "West Africa": _join("W"), "Central Africa": _join("C"),
    "North Africa": _join("N"), "Southern Africa": _join("S"),
    "Europe": _EUROPE, "European Union": _join("eu"), "EU": _join("eu"), "EEA": _join("eu") | {"Norway", "Iceland"},
    "Asia": _join("a m"), "Asia-Pacific": _join("a o"), "APAC": _join("a o"), "ASEAN": frozenset(
        {"Indonesia", "Malaysia", "Philippines", "Singapore", "Thailand", "Vietnam", "Laos", "Cambodia", "Myanmar"}),
    "Middle East": _join("m"), "MENA": _join("m N"), "EMEA": _EUROPE | _AFRICA | _join("m"),
    "North America": _join("n"), "South America": _join("l"), "Latin America": _join("l"),
    "LATAM": _join("l"), "Caribbean": _join("l"), "America": _join("n l"), "Americas": _join("n l"),
    "Oceania": _join("o"), "Commonwealth": _join("c"),
    "developing countries": _join("d"), "Developing Countries": _join("d"), "Global South": _join("d"),
    "low- and middle-income countries": _join("d"),
}  # fmt: skip
# Names that contain a country's name but lie elsewhere.
_groups |= {
    "New Mexico": frozenset({"United States"}), "New England": frozenset({"United States"}),
    "Northern Ireland": frozenset({"United Kingdom"}),
    "South Georgia": frozenset(), "US Virgin Islands": frozenset(), "U.S. Virgin Islands": frozenset(),
    "United States Virgin Islands": frozenset(), "United States Minor Outlying Islands": frozenset(),
}  # fmt: skip
_people |= {
    "African": "Africa", "West African": "West Africa", "East African": "East Africa",
    "European": "Europe", "Asian": "Asia", "Latin American": "Latin America",
}  # fmt: skip


def _any(words) -> str:
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


# Capital letters have to match, which keeps "us" and "turkey" out.
_PLACE = re.compile(rf"(?<![\w-])(?:{_any(_groups)})(?!\w)")
_PEOPLE_NOUNS = (
    "citizens?|nationals?|nationality|residents?|passports?|students?|undergraduates?|graduates?|applicants?|youths?"
    "|women|girls|men|people|professionals?|entrepreneurs?|journalists?|researchers?|leaders?|founders?|startups?"
    "|countr(?:y|ies)|innovators?|scholars?|creatives|farmers"
)
_PERSON = re.compile(
    rf"(?<![\w-])({_any(_people)})(?:(?:[ -]\w+){{0,2}} (?i:{_PEOPLE_NOUNS})\b|s\b)"
)


# US states and Canadian provinces. Without Georgia and Washington, which are also a country and a capital.
_STATE = (
    "(?:Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Hawaii|Idaho|Illinois|Indiana"
    "|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana"
    "|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon"
    "|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|West Virginia"
    "|Wisconsin|Wyoming|Alberta|British Columbia|Manitoba|New Brunswick|Nova Scotia|Ontario|Quebec|Saskatchewan)"
)
_STATES = re.compile(rf"(?<!\w){_STATE}(?!\w)")
_GEORGIA_US = re.compile(
    r"Georgia,? \(?(?:USA?\b|U\.S\.|United States)|(?:Atlanta|Savannah|Augusta|Macon|Columbus|Athens|Alpharetta), Georgia"
)


@lru_cache(maxsize=20_000)
def places_in(text: str) -> tuple[str, ...]:
    """Countries and regions named in the text, in order."""
    found = _PLACE.findall(text)
    if "Georgia" in found and (_GEORGIA_US.search(text) or _STATES.search(text)):
        found = ["US" if place == "Georgia" else place for place in found]
    return tuple(dict.fromkeys(found))


def names(text: str, place: str) -> bool:
    """Whole names only, so Lima is not found in Limassol."""
    return re.search(rf"(?<!\w){re.escape(place)}(?!\w)", text, re.IGNORECASE) is not None


def in_capital(location: str, country: str) -> bool:
    """Is this in the country's capital, and not in its namesake, such as London, Ontario?"""
    for found in re.finditer(rf"(?<!\w){re.escape(CAPITALS[country])}(?!\w)", location):
        part = re.match(r"\s*[,(]\s*([^,;/|()]+)", location[found.end() :])
        after = part[1].strip() if part else ""
        places = places_in(after)
        elsewhere = (
            (places and not covers(places, country))
            or (_STATES.fullmatch(after) and country not in ("United States", "Canada"))
            or (re.fullmatch("[A-Z]{2}", after) and not places and after != CODES[country] and country != "United States")
        )
        if not elsewhere:
            return True
    return False


@lru_cache(maxsize=20_000)
def people_in(text: str) -> tuple[str, ...]:
    """Places whose people are named: "Nigerian graduates" gives Nigeria, "French skills" nothing."""
    return tuple(dict.fromkeys(_people[m] for m in _PERSON.findall(text)))


def covers(places, country: str) -> bool:
    return any(country in _groups[p] for p in places)
