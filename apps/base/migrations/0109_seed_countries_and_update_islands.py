# Generated for seeding countries and setting Island.country to Indonesia

from django.db import migrations
from django.utils.text import slugify

COUNTRIES = [
    "India",
    "Cina",
    "Amerika Serikat",
    "Indonesia",
    "Pakistan",
    "Nigeria",
    "Brazil",
    "Bangladesh",
    "Rusia",
    "Etiopia",
    "Meksiko",
    "Jepang",
    "Mesir",
    "Filipina",
    "Republik Demokratik Kongo",
    "Vietnam",
    "Iran",
    "Turki",
    "Jerman",
    "Tanzania",
    "Thailand",
    "Britania Raya",
    "Perancis",
    "Afrika Selatan",
    "Italia",
    "Kenya",
    "Myanmar",
    "Kolumbia",
    "Sudan",
    "Uganda",
    "Korea Selatan",
    "Aljazair",
    "Irak",
    "Spanyol",
    "Argentina",
    "Afganistan",
    "Yaman",
    "Kanada",
    "Angola",
    "Ukraina",
    "Maroko",
    "Polandia",
    "Uzbekistan",
    "Mozambik",
    "Malaysia",
    "Ghana",
    "Arab Saudi",
    "Peru",
    "Madagaskar",
    "Pantai Gading",
    "Kamerun",
    "Nepal",
    "Niger",
    "Venezuela",
    "Australia",
    "Korea Utara",
    "Suriah",
    "Mali",
    "Burkina Faso",
    "Sri Lanka",
    "Malawi",
    "Zambia",
    "Chad",
    "Kazakhstan",
    "Somalia",
    "Chili",
    "Senegal",
    "Guatemala",
    "Rumania",
    "Belanda",
    "Ekuador",
    "Kamboja",
    "Zimbabwe",
    "Guinea",
    "Benin",
    "Rwanda",
    "Burundi",
    "Bolivia",
    "Sudan Selatan",
    "Tunisia",
    "Haiti",
    "Belgia",
    "Republik Dominika",
    "Yordania",
    "Uni Emirat Arab",
    "Honduras",
    "Tajikistan",
    "Papua Nugini",
    "Kuba",
    "Swedia",
    "Republik Ceko (Czechia)",
    "Azerbaijan",
    "Portugal",
    "Togo",
    "Yunani",
    "Israel",
    "Hongaria",
    "Austria",
    "Swiss",
    "Sierra Leone",
    "Belarus",
    "Laos",
    "Turkmenistan",
    "Libya",
    "Kirgistan",
    "Nikaragua",
    "Paraguay",
    "Bulgaria",
    "Serbia",
    "Kongo",
    "El Salvador",
    "Denmark",
    "Singapura",
    "Libanon",
    "Liberia",
    "Republik Afrika Tengah",
    "Negara Palestina",
    "Oman",
    "Norwegia",
    "Finlandia",
    "Mauritania",
    "Slovakia",
    "Irlandia",
    "Selandia Baru",
    "Kosta Rika",
    "Kuwait",
    "Panama",
    "Kroasia",
    "Georgia",
    "Eritrea",
    "Mongolia",
    "Uruguay",
    "Qatar",
    "Namibia",
    "Bosnia dan Herzegovina",
    "Moldova",
    "Armenia",
    "Gambia",
    "Jamaika",
    "Lithuania",
    "Albania",
    "Gabon",
    "Botswana",
    "Lesotho",
    "Guinea-Bissau",
    "Slovenia",
    "Guinea Ekuatorial",
    "Latvia",
    "Makedonia Utara",
    "Bahrain",
    "Trinidad dan Tobago",
    "Timor-Leste",
    "Siprus",
    "Estonia",
    "Eswatini",
    "Mauritius",
    "Djibouti",
    "Fiji",
    "Komoro",
    "Kepulauan Solomon",
    "Guyana",
    "Bhutan",
    "Luksemburg",
    "Suriname",
    "Montenegro",
    "Malta",
    "Maladewa",
    "Cabo Verde",
    "Brunei",
    "Belize",
    "Bahama",
    "Islandia",
    "Vanuatu",
    "Barbados",
    "Sao Tome & Principe",
    "Samoa",
    "Saint Lucia",
    "Kiribati",
    "Seychelles",
    "Granada",
    "Mikronesia",
    "Tonga",
    "Saint Vincent dan Grenadines",
    "Antigua dan Barbuda",
    "Andorra",
    "Dominika",
    "Saint Kitts & Nevis",
    "Liechtenstein",
    "Monako",
    "Kepulauan Marshall",
    "San Marino",
    "Palau",
    "Nauru",
    "Tuvalu",
    "Takhta Suci",
]


def seed_countries_and_update_islands(apps, schema_editor):
    Country = apps.get_model("base", "Country")
    Island = apps.get_model("base", "Island")

    country_map = {}
    for country_name in COUNTRIES:
        base_slug = slugify(country_name)
        slug = base_slug
        counter = 1
        while Country.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        country, _ = Country.objects.get_or_create(
            name=country_name,
            defaults={
                "slug": slug,
                "status": 1,
                "deleted": False,
            },
        )
        country_map[country_name] = country

    indonesia = country_map.get("Indonesia") or Country.objects.filter(name="Indonesia").first()
    if indonesia:
        if not indonesia.code:
            indonesia.code = "ID"
        if not indonesia.iso:
            indonesia.iso = "ID"
        indonesia.save()
        Island.objects.all().update(country=indonesia)


def reverse_seed(apps, schema_editor):
    Country = apps.get_model("base", "Country")
    Island = apps.get_model("base", "Island")
    Island.objects.all().update(country=None)
    Country.objects.filter(name__in=COUNTRIES).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("base", "0108_country_island_country"),
    ]

    operations = [
        migrations.RunPython(seed_countries_and_update_islands, reverse_code=reverse_seed),
    ]
