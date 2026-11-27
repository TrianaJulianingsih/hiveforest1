"""Customer suggestions for outlets without a customer (name + type + address similarity)."""

import re
from functools import reduce
from operator import and_, or_

from django.db.models import Q

from apps.sales.models.customer_models import Customer

SUGGESTION_LIMIT = 5
SUGGESTION_MIN_CONFIDENCE = 75
CANDIDATE_CAP = 2000
NAME_WEIGHT = 0.85
ADDRESS_WEIGHT = 0.15
TYPE_WEIGHT = 0.15

ADDRESS_NOISE = {
    "JL", "JLN", "JALAN", "NO", "NOMOR", "RT", "RW", "KEL", "KELURAHAN", "KEC", "KECAMATAN", "KAB",
    "KABUPATEN", "KOTA", "DESA", "DS", "DUSUN", "BLOK", "BLK", "GG", "GANG", "KM", "RAYA", "KOMP",
    "KOMPLEK", "KOMPLEKS", "PERUM", "PERUMAHAN", "LT", "LANTAI", "KODE", "POS", "PROV", "PROVINSI",
}

SYNONYMS = {"AP": "APOTEK", "APT": "APOTEK", "APOTIK": "APOTEK", "KL": "KLINIK", "TK": "TINGKAT"}
TYPE_WORDS = {
    "APOTEK", "RS", "RSU", "RSUD", "RSUP", "RSIA", "RSB", "RSAU", "RSAD", "RSAL", "RSK", "RUMAH", "SAKIT",
    "KLINIK", "PUSKESMAS", "YAYASAN", "INSTALASI", "FARMASI", "PT", "CV", "TBK", "TOKO", "UD", "DR", "DRS",
    "DRG", "DAN", "THE", "NO", "DINKES", "BARU",
}
TYPE_CATEGORIES = {
    "APOTEK": "pharmacy",
    "RS": "hospital", "RSU": "hospital", "RSUD": "hospital", "RSUP": "hospital", "RSIA": "hospital",
    "RSB": "hospital", "RSAU": "hospital", "RSAD": "hospital", "RSAL": "hospital", "RSK": "hospital",
    "RUMAH": "hospital",
    "KLINIK": "clinic",
    "PUSKESMAS": "puskesmas",
    "PT": "company", "CV": "company", "UD": "company", "TBK": "company",
}


def _split(text):
    words = re.sub(r"[^A-Z0-9]+", " ", (text or "").upper()).split()
    return [SYNONYMS.get(word, word) for word in words]


def _name_words(text):
    words = _split(text)
    core = [word for word in words if word not in TYPE_WORDS]
    return core or words


def _address_words(text):
    return [w for w in re.sub(r"[^A-Z0-9]+", " ", (text or "").upper()).split()
            if w not in ADDRESS_NOISE and len(w) >= 3 and not w.isdigit()]


def _name_type(text):
    return next((TYPE_CATEGORIES[w] for w in _split(text) if w in TYPE_CATEGORIES), None)


def _trigrams(words):
    grams = set()
    for word in words:
        padded = f"  {word} "
        grams.update(padded[i:i + 3] for i in range(len(padded) - 2))
    return grams


def _dice(left, right):
    return 2 * len(left & right) / (len(left) + len(right)) if left and right else 0.0


def _type_factor(outlet_type, customer_type):
    if not outlet_type or not customer_type:
        return 0.5
    return 1.0 if outlet_type == customer_type else 0.0


def confidence_score(name_score, type_factor, address_score=None):
    # No address on either side: score by name and type only.
    if address_score is None:
        value = NAME_WEIGHT * name_score + TYPE_WEIGHT * type_factor
    else:
        value = (NAME_WEIGHT - ADDRESS_WEIGHT) * name_score + TYPE_WEIGHT * type_factor + ADDRESS_WEIGHT * address_score
    return round(100 * value)


def suggest_customers(outlet, base_queryset=None):
    words = _name_words(outlet.name)
    keys = sorted({w for w in words if len(w) >= 3 and not w.isdigit()}, key=len, reverse=True)
    if not keys:
        return []

    base = base_queryset if base_queryset is not None else Customer.objects.filter(status=1, deleted=False)
    fields = ("id", "name", "building", "street", "complex")
    candidates = list(
        base.filter(reduce(and_, (Q(name__icontains=k) for k in keys[:2]))).values_list(*fields)[:CANDIDATE_CAP]
    )
    if len(candidates) < SUGGESTION_LIMIT:
        candidates = list(
            base.filter(reduce(or_, (Q(name__icontains=k) for k in keys[:4]))).values_list(*fields)[:CANDIDATE_CAP]
        )

    outlet_grams = _trigrams(words)
    outlet_type = _name_type(outlet.name)
    outlet_address = _trigrams(_address_words(outlet.address))
    scored = []
    for customer_id, name, *address_parts in candidates:
        name_score = _dice(outlet_grams, _trigrams(_name_words(name)))
        customer_address = _trigrams(_address_words(" ".join(p or "" for p in address_parts)))
        address_score = _dice(outlet_address, customer_address) if outlet_address and customer_address else None
        confidence = confidence_score(name_score, _type_factor(outlet_type, _name_type(name)), address_score)
        if confidence >= SUGGESTION_MIN_CONFIDENCE:
            scored.append((confidence, customer_id))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [(customer_id, confidence) for confidence, customer_id in scored[:SUGGESTION_LIMIT]]


def _self_check():
    assert _name_words("AP. SETIA HUSADA") == ["SETIA", "HUSADA"]
    assert _name_words("Apt Setia Husada") == ["SETIA", "HUSADA"]
    assert _dice(_trigrams(["SETIA", "HUSADA"]), _trigrams(["HUSADA", "SETIA"])) == 1.0
    assert _name_type("AP. SUMBER WARAS") == "pharmacy" and _name_type("RS Sumber Waras") == "hospital"
    assert _name_type("YAYASAN MEKAR ASRI") is None
    assert _address_words("JL. YOS SUDARSO NO. 40 RT 03") == ["YOS", "SUDARSO"]
    assert confidence_score(1.0, 1.0) == 100 and confidence_score(1.0, 1.0, 1.0) == 100
    assert confidence_score(1.0, 1.0, 0.0) == 85 and confidence_score(1.0, 0.5) == 92
    assert _type_factor("pharmacy", "pharmacy") == 1.0 and _type_factor("pharmacy", "hospital") == 0.0
    assert _type_factor(None, "hospital") == 0.5
    print("customer_match_utils self-check OK")
