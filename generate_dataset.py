"""
Generate synthetic Polish-language sentences with embedded PII.
Outputs a JSON file with text + ground truth annotations for benchmarking.

Each record: {
    "text": "Klient Jan Kowalski, PESEL 44051401359, prosi o...",
    "entities": [
        {"type": "PERSON", "start": 7, "end": 20, "value": "Jan Kowalski"},
        {"type": "PL_PESEL", "start": 29, "end": 40, "value": "44051401359"},
    ]
}
"""

import json
import random
import string
from typing import List, Dict, Tuple

# ── FAKE DATA POOLS ──

FIRST_NAMES_M = [
    "Jan", "Andrzej", "Piotr", "Krzysztof", "Tomasz", "Paweł", "Marcin",
    "Marek", "Michał", "Grzegorz", "Adam", "Łukasz", "Jakub", "Rafał",
    "Kamil", "Robert", "Dariusz", "Wojciech", "Maciej", "Sławomir",
]
FIRST_NAMES_F = [
    "Anna", "Maria", "Katarzyna", "Małgorzata", "Agnieszka", "Barbara",
    "Ewa", "Krystyna", "Elżbieta", "Magdalena", "Joanna", "Monika",
    "Dorota", "Aleksandra", "Natalia", "Karolina", "Justyna", "Beata",
    "Zofia", "Patrycja",
]
LAST_NAMES = [
    "Nowak", "Kowalski", "Wiśniewski", "Wójcik", "Kowalczyk", "Kamiński",
    "Lewandowski", "Zieliński", "Szymański", "Woźniak", "Dąbrowski",
    "Kozłowski", "Jankowski", "Mazur", "Kwiatkowski", "Krawczyk",
    "Piotrowski", "Grabowski", "Nowakowski", "Pawłowski",
]
CITIES = [
    "Warszawa", "Kraków", "Łódź", "Wrocław", "Poznań", "Gdańsk",
    "Szczecin", "Bydgoszcz", "Lublin", "Białystok", "Katowice",
    "Gdynia", "Częstochowa", "Radom", "Sosnowiec", "Toruń",
]
STREETS = [
    "Marszałkowska", "Piłsudskiego", "Kościuszki", "Mickiewicza",
    "Słowackiego", "Sienkiewicza", "Polna", "Leśna", "Ogrodowa",
    "Lipowa", "Krótka", "Długa", "Główna", "Kolejowa", "Parkowa",
]
EMAIL_DOMAINS = [
    "gmail.com", "wp.pl", "onet.pl", "interia.pl", "o2.pl",
    "outlook.com", "poczta.fm", "yahoo.com",
]
BANK_SORT_CODES = [
    "1090", "1020", "1050", "1160", "1140", "2490", "1240", "1060",
    "1540", "1870",
]


def _generate_valid_pesel(year: int = None, month: int = None, female: bool = False) -> str:
    """Generate a valid PESEL with correct checksum."""
    if year is None:
        year = random.randint(1950, 2005)
    if month is None:
        month = random.randint(1, 12)
    day = random.randint(1, 28)

    yy = year % 100
    if 2000 <= year <= 2099:
        mm = month + 20
    elif 1900 <= year <= 1999:
        mm = month
    else:
        mm = month

    serial = random.randint(0, 999)
    sex_digit = random.choice([0, 2, 4, 6, 8]) if female else random.choice([1, 3, 5, 7, 9])

    digits = [
        yy // 10, yy % 10,
        mm // 10, mm % 10,
        day // 10, day % 10,
        serial // 100, (serial // 10) % 10, serial % 10,
        sex_digit,
    ]

    weights = [1, 3, 7, 9, 1, 3, 7, 9, 1, 3]
    checksum = sum(d * w for d, w in zip(digits, weights)) % 10
    check_digit = (10 - checksum) % 10
    digits.append(check_digit)

    return "".join(str(d) for d in digits)


def _generate_valid_nip() -> str:
    """Generate a valid NIP with correct checksum."""
    weights = [6, 5, 7, 2, 3, 4, 5, 6, 7]

    while True:
        digits = [random.randint(0, 9) for _ in range(9)]
        checksum = sum(d * w for d, w in zip(digits, weights)) % 11
        if checksum != 10:
            digits.append(checksum)
            return "".join(str(d) for d in digits)


def _generate_valid_iban_pl() -> str:
    """Generate a valid Polish IBAN with correct checksum."""
    bank_code = random.choice(BANK_SORT_CODES)
    branch = f"{random.randint(0, 9999):04d}"
    account = f"{random.randint(0, 9999999999999999):016d}"
    bban = bank_code + branch + account

    # Calculate check digits: rearrange PL00 + bban → bban + PL00
    # PL = 25 21, 00 = 00
    numeric = bban + "252100"
    remainder = int(numeric) % 97
    check_digits = 98 - remainder

    return f"PL{check_digits:02d}{bban}"


def _generate_phone() -> str:
    """Generate a Polish mobile phone number."""
    prefix = random.choice(["5", "6", "7", "8"])
    rest = "".join([str(random.randint(0, 9)) for _ in range(8)])
    number = prefix + rest
    fmt = random.choice(["international", "spaced", "dashed"])
    if fmt == "international":
        return f"+48 {number[:3]} {number[3:6]} {number[6:]}"
    elif fmt == "spaced":
        return f"{number[:3]} {number[3:6]} {number[6:]}"
    else:
        return f"{number[:3]}-{number[3:6]}-{number[6:]}"


def _generate_email(first: str, last: str) -> str:
    """Generate a plausible email."""
    first_norm = first.lower().replace("ł", "l").replace("ó", "o").replace("ą", "a").replace("ę", "e").replace("ś", "s").replace("ż", "z").replace("ź", "z").replace("ć", "c").replace("ń", "n")
    last_norm = last.lower().replace("ł", "l").replace("ó", "o").replace("ą", "a").replace("ę", "e").replace("ś", "s").replace("ż", "z").replace("ź", "z").replace("ć", "c").replace("ń", "n")
    domain = random.choice(EMAIL_DOMAINS)
    fmt = random.choice([
        f"{first_norm}.{last_norm}@{domain}",
        f"{first_norm[0]}{last_norm}@{domain}",
        f"{first_norm}{random.randint(1, 99)}@{domain}",
    ])
    return fmt


# ── SENTENCE TEMPLATES ──
# {name}, {pesel}, {iban}, {nip}, {phone}, {email}, {city}, {street}, {street_num}

TEMPLATES = [
    # Banking context
    "Klient {name} (PESEL: {pesel}) złożył wniosek o kredyt hipoteczny na kwotę 450 000 PLN.",
    "Proszę o przelew na konto {iban} dla klienta {name}.",
    "Weryfikacja tożsamości klienta {name}, numer PESEL {pesel}, zakończona pozytywnie.",
    "Numer NIP firmy klienta: {nip}. Kontakt telefoniczny: {phone}.",
    "Dane do przelewu: {name}, IBAN: {iban}, tytuł: opłata za usługę doradztwa.",
    "Klient {name} zamieszkały przy ul. {street} {street_num}, {city}, prosi o zmianę limitu karty.",
    "Rachunek bankowy {iban} należy do {name} (PESEL {pesel}).",
    "Faktura VAT wystawiona na NIP {nip} dla {name}, adres email: {email}.",
    "Zgłoszenie reklamacji od klienta {name}, tel. {phone}, dotyczące transakcji z dnia 15.03.2026.",
    "Proszę o kontakt z {name} pod numerem {phone} w sprawie wniosku kredytowego nr 2026/03/1847.",
    # Compliance / risk context
    "W ramach procesu KYC zweryfikowano dane klienta {name}, PESEL {pesel}, adres: ul. {street} {street_num}, {city}.",
    "Alert AML: transakcja na konto {iban} od klienta {name} przekracza próg raportowania.",
    "Raport do GIIF: klient {name} (NIP: {nip}) wykonał serię transakcji gotówkowych.",
    "Audytor prosi o udostępnienie danych klienta {name}: PESEL {pesel}, nr konta {iban}.",
    "Dokumentacja DORA: dostawca AI przetwarza dane klientów, w tym {name}, PESEL {pesel}.",
    # Mixed / conversational
    "Dzień dobry, jestem {name} i chciałbym otworzyć rachunek bieżący. Mój PESEL to {pesel}.",
    "Proszę wysłać potwierdzenie na adres {email} lub zadzwonić pod numer {phone}.",
    "Notatka: klient {name} z {city} potrzebuje nowego tokenu do bankowości elektronicznej.",
    "Wpłata gotówkowa 15 000 PLN od klienta {name} (PESEL {pesel}) na rachunek {iban}.",
    "Wniosek o kartę kredytową: {name}, ul. {street} {street_num}, {city}, NIP {nip}, tel. {phone}.",
    # Sentences WITHOUT PII (negative examples for false positive testing)
    "Stopa procentowa kredytu wynosi 7.5% w skali roku, a prowizja 2% od kwoty kredytu.",
    "Regulamin promocji obowiązuje od 1 stycznia 2026 do 31 marca 2026 roku.",
    "Bank oferuje konto oszczędnościowe z oprocentowaniem 4.5% dla nowych klientów.",
    "Godziny otwarcia oddziału: poniedziałek-piątek 9:00-17:00, sobota 9:00-13:00.",
    "System bankowości elektronicznej będzie niedostępny w dniach 25-26 marca z powodu prac serwisowych.",
    "Kurs EUR/PLN na dzień 20.03.2026 wynosi 4.2850, a USD/PLN 3.9120.",
    "Nowa polityka zarządzania ryzykiem operacyjnym wchodzi w życie z dniem 1 kwietnia 2026.",
    "Raport kwartalny wskazuje na wzrost aktywów o 12% rok do roku.",
]


def _build_record(text: str, entity_specs: List[Tuple[str, str]]) -> Dict:
    entities = []
    search_start = 0
    for entity_type, value in entity_specs:
        start = text.find(value, search_start)
        if start < 0:
            start = text.find(value)
        if start < 0:
            raise ValueError(f"Could not locate entity value '{value}' in text: {text}")
        entities.append({
            "type": entity_type,
            "start": start,
            "end": start + len(value),
            "value": value,
        })
        search_start = start + len(value)
    return {"text": text, "entities": entities}


def _curated_examples() -> List[Dict]:
    return [
        _build_record(
            "Proszę obciążyć kartę 4111 1111 1111 1111 do dnia 15.04.2026 i wysłać potwierdzenie na portal https://platnosci.bank.pl/potwierdzenie.",
            [
                ("CREDIT_CARD", "4111 1111 1111 1111"),
                ("DATE_TIME", "15.04.2026"),
                ("URL", "https://platnosci.bank.pl/potwierdzenie"),
            ],
        ),
        _build_record(
            "Spotkanie z klientem odbędzie się 2026-05-21 o 14:30 w Warszawie przy ul. Marszałkowska 10.",
            [
                ("DATE_TIME", "2026-05-21"),
                ("DATE_TIME", "14:30"),
                ("LOCATION", "Warszawie"),
                ("LOCATION", "ul. Marszałkowska 10"),
            ],
        ),
        _build_record(
            "Dokumentację medyczną podpisała dr Anna Nowak, numer prawa wykonywania zawodu 1234567, w oddziale Kraków.",
            [
                ("PERSON", "Anna Nowak"),
                ("MEDICAL_LICENSE", "1234567"),
                ("LOCATION", "Kraków"),
            ],
        ),
        _build_record(
            "W formularzu referencyjnym wpisano NRP A1B2C3D4E5 oraz adres strony http://intranet.bank.local/pomoc.",
            [
                ("NRP", "A1B2C3D4E5"),
                ("URL", "http://intranet.bank.local/pomoc"),
            ],
        ),
        _build_record(
            "Brytyjski numer NHS 943 476 5919 został przekazany konsultantowi John Smith 12/03/2026.",
            [
                ("UK_NHS", "943 476 5919"),
                ("PERSON", "John Smith"),
                ("DATE_TIME", "12/03/2026"),
            ],
        ),
        _build_record(
            "Klient z USA okazał prawo jazdy D123-456-78-901-0 oraz podał adres email: michael.brown@example.com.",
            [
                ("US_DRIVER_LICENSE", "D123-456-78-901-0"),
                ("EMAIL_ADDRESS", "michael.brown@example.com"),
            ],
        ),
        _build_record(
            "Rezerwacja wizyty dla Katarzyna Wiśniewska została zapisana na 7 maja 2026 r. o 09:15 w Gdańsku.",
            [
                ("PERSON", "Katarzyna Wiśniewska"),
                ("DATE_TIME", "7 maja 2026"),
                ("DATE_TIME", "09:15"),
                ("LOCATION", "Gdańsku"),
            ],
        ),
        _build_record(
            "Adres korespondencyjny klienta to Poznań, ul. Słowackiego 8/12, a numer karty zapisano jako 5500-0000-0000-0004.",
            [
                ("LOCATION", "Poznań"),
                ("LOCATION", "ul. Słowackiego 8/12"),
                ("CREDIT_CARD", "5500-0000-0000-0004"),
            ],
        ),
        _build_record(
            "Wniosek złożono 01.06.2026, identyfikator NRP ZXCV123456, a lokalizacja oddziału to Wrocław Rynek 1.",
            [
                ("DATE_TIME", "01.06.2026"),
                ("NRP", "ZXCV123456"),
                ("LOCATION", "Wrocław Rynek 1"),
            ],
        ),
        _build_record(
            "Doktor Piotr Zieliński potwierdził numer PWZ 7654321 i odesłał pacjenta na stronę https://szpital.example.org/rejestracja.",
            [
                ("PERSON", "Piotr Zieliński"),
                ("MEDICAL_LICENSE", "7654321"),
                ("URL", "https://szpital.example.org/rejestracja"),
            ],
        ),
        _build_record(
            "Osoba kontaktowa Maria Kowalska podała numer telefonu 601 234 567 i termin rozmowy 2026/07/11 16:45.",
            [
                ("PERSON", "Maria Kowalska"),
                ("PL_PHONE", "601 234 567"),
                ("DATE_TIME", "2026/07/11"),
                ("DATE_TIME", "16:45"),
            ],
        ),
        _build_record(
            "W raporcie wpisano PESEL 02211312384, NIP 525-24-52-353 oraz konto PL61109010140000071219812874 dnia 18.08.2026.",
            [
                ("PL_PESEL", "02211312384"),
                ("PL_NIP", "525-24-52-353"),
                ("PL_IBAN", "PL61109010140000071219812874"),
                ("DATE_TIME", "18.08.2026"),
            ],
        ),
    ]


def generate_dataset(n_samples: int = 300, seed: int = 42) -> List[Dict]:
    """Generate synthetic Polish PII dataset with ground truth."""
    random.seed(seed)
    dataset = []

    for i in range(n_samples):
        template = random.choice(TEMPLATES)

        # Check if template has PII placeholders
        has_pii = any(ph in template for ph in ["{name}", "{pesel}", "{iban}", "{nip}", "{phone}", "{email}"])

        if not has_pii:
            # Negative example — no PII
            dataset.append({"id": i, "text": template, "entities": []})
            continue

        # Generate PII values
        is_female = random.random() < 0.5
        first = random.choice(FIRST_NAMES_F if is_female else FIRST_NAMES_M)
        last = random.choice(LAST_NAMES)
        name = f"{first} {last}"

        pesel = _generate_valid_pesel(female=is_female)
        iban_raw = _generate_valid_iban_pl()
        # Format IBAN with spaces for readability (randomly)
        if random.random() < 0.5:
            iban = f"{iban_raw[:2]} {iban_raw[2:4]} {iban_raw[4:8]} {iban_raw[8:12]} {iban_raw[12:16]} {iban_raw[16:20]} {iban_raw[20:24]} {iban_raw[24:28]}"
        else:
            iban = iban_raw

        nip_raw = _generate_valid_nip()
        if random.random() < 0.6:
            nip = f"{nip_raw[:3]}-{nip_raw[3:6]}-{nip_raw[6:8]}-{nip_raw[8:10]}"
        else:
            nip = nip_raw

        phone = _generate_phone()
        email = _generate_email(first, last)
        city = random.choice(CITIES)
        street = random.choice(STREETS)
        street_num = str(random.randint(1, 150))

        # Fill template
        text = template.format(
            name=name, pesel=pesel, iban=iban, nip=nip,
            phone=phone, email=email, city=city,
            street=street, street_num=street_num,
        )

        # Find entity positions in filled text
        entities = []

        def find_and_add(value: str, entity_type: str):
            start = text.find(value)
            if start >= 0:
                entities.append({
                    "type": entity_type,
                    "start": start,
                    "end": start + len(value),
                    "value": value,
                })

        if "{name}" in template:
            find_and_add(name, "PERSON")
        if "{pesel}" in template:
            find_and_add(pesel, "PL_PESEL")
        if "{iban}" in template:
            find_and_add(iban, "PL_IBAN")
        if "{nip}" in template:
            find_and_add(nip, "PL_NIP")
        if "{phone}" in template:
            find_and_add(phone, "PL_PHONE")
        if "{email}" in template:
            find_and_add(email, "EMAIL_ADDRESS")

        dataset.append({"id": i, "text": text, "entities": entities})

    curated_records = _curated_examples()
    dataset.extend(curated_records)

    for i, record in enumerate(dataset):
        record["id"] = i

    return dataset


def main():
    dataset = generate_dataset(n_samples=300)

    # Stats
    entity_counts = {}
    for record in dataset:
        for ent in record["entities"]:
            entity_counts[ent["type"]] = entity_counts.get(ent["type"], 0) + 1

    print(f"Generated {len(dataset)} samples")
    print(f"Entity distribution:")
    for etype, count in sorted(entity_counts.items()):
        print(f"  {etype}: {count}")
    print(f"  (negative samples: {sum(1 for r in dataset if not r['entities'])})")

    output_path = "data/pl_pii_dataset.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)
    print(f"\nSaved to {output_path}")


if __name__ == "__main__":
    main()
